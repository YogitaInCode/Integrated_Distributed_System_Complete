"""TCP server and persistent state for one student-record replica."""

from __future__ import annotations

import json
import os
import socketserver
import sqlite3
import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from collections.abc import Generator, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.protocol import (  # noqa: E402
    MAX_FRAME_BYTES,
    NODE_HOST,
    NODE_PORTS,
    ProtocolError,
    request as send_request,
    validate_message,
)

HOST = NODE_HOST
PORTS = dict(NODE_PORTS)
DATA_DIR = Path(os.environ.get("IDS_DATA_DIR", str(ROOT / "data")))
EVENT_LIMIT = 500
MAX_STUDENT_ID_LENGTH = 64
MAX_FIELD_LENGTH = 200


def wall_time() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class NodeState:
    """Thread-safe state machine backed by one SQLite database per node."""

    def __init__(
        self,
        node_id: int,
        db_path: str | Path | None = None,
        host: str = HOST,
        ports: Mapping[int, int] | None = None,
    ) -> None:
        if node_id not in NODE_PORTS:
            raise ValueError("Node ID must be 1, 2, or 3.")
        self.node_id = node_id
        self.host = host
        self.ports = dict(ports or PORTS)
        if node_id not in self.ports:
            raise ValueError(f"No port configured for Node {node_id}.")
        self.port = self.ports[node_id]
        self.db_path = Path(db_path) if db_path else DATA_DIR / f"node{node_id}.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.clock = 0
        self._initialize()

    @contextmanager
    def connect(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=10000")
        try:
            yield conn
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _initialize(self) -> None:
        with self.lock, self.connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    student_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    department TEXT NOT NULL,
                    version_clock INTEGER NOT NULL,
                    version_node INTEGER NOT NULL,
                    deleted INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT UNIQUE,
                    node_id INTEGER NOT NULL,
                    event_type TEXT NOT NULL,
                    description TEXT NOT NULL,
                    lamport_clock INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS node_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            self._add_column(conn, "students", "event_id", "TEXT")
            event_columns = {
                "message_id": "TEXT",
                "sender_id": "TEXT",
                "receiver_id": "TEXT",
                "message_type": "TEXT",
                "clock_before": "INTEGER",
                "clock_after": "INTEGER",
                "ack_status": "TEXT",
            }
            for name, declaration in event_columns.items():
                self._add_column(conn, "events", name, declaration)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS pending_replications (
                    event_id TEXT NOT NULL,
                    target_node_id INTEGER NOT NULL,
                    student_id TEXT NOT NULL,
                    version_clock INTEGER NOT NULL,
                    version_node INTEGER NOT NULL,
                    record_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    message_id TEXT,
                    last_error TEXT,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (event_id, target_node_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS write_requests (
                    message_id TEXT PRIMARY KEY,
                    response_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

            saved = conn.execute(
                "SELECT value FROM node_metadata WHERE key='lamport_clock'"
            ).fetchone()
            event_max = conn.execute(
                "SELECT COALESCE(MAX(lamport_clock), 0) FROM events"
            ).fetchone()[0]
            record_max = conn.execute(
                "SELECT COALESCE(MAX(version_clock), 0) FROM students"
            ).fetchone()[0]
            self.clock = max(int(saved["value"]) if saved else 0, int(event_max), int(record_max))
            self._persist_clock(conn, self.clock)
            conn.commit()

    @staticmethod
    def _add_column(conn: sqlite3.Connection, table: str, name: str, declaration: str) -> None:
        columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
        if name not in columns:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {declaration}")

    def _persist_clock(self, conn: sqlite3.Connection, clock: int) -> None:
        conn.execute(
            """
            INSERT INTO node_metadata(key, value) VALUES ('lamport_clock', ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
            """,
            (str(clock),),
        )

    def _tick(self, conn: sqlite3.Connection, incoming_clock: int | None = None) -> tuple[int, int]:
        before = self.clock
        self.clock = self.clock + 1 if incoming_clock is None else max(self.clock, incoming_clock) + 1
        self._persist_clock(conn, self.clock)
        return before, self.clock

    def local_tick(self) -> int:
        with self.lock, self.connect() as conn:
            _, clock = self._tick(conn)
            conn.commit()
            return clock

    def receive_tick(self, incoming_clock: int) -> int:
        if not isinstance(incoming_clock, int) or isinstance(incoming_clock, bool) or incoming_clock < 0:
            raise ValueError("incoming_clock must be a non-negative integer.")
        with self.lock, self.connect() as conn:
            _, clock = self._tick(conn, incoming_clock)
            conn.commit()
            return clock

    def _append_event(
        self,
        conn: sqlite3.Connection,
        event_type: str,
        description: str,
        clock_before: int,
        clock_after: int,
        *,
        event_id: str | None = None,
        message_id: str | None = None,
        sender_id: int | str | None = None,
        receiver_id: int | str | None = None,
        message_type: str | None = None,
        ack_status: str | None = None,
    ) -> None:
        conn.execute(
            """
            INSERT OR IGNORE INTO events
            (event_id, node_id, event_type, description, lamport_clock, created_at,
             message_id, sender_id, receiver_id, message_type, clock_before,
             clock_after, ack_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event_id or str(uuid.uuid4()),
                self.node_id,
                event_type,
                description,
                clock_after,
                wall_time(),
                message_id,
                None if sender_id is None else str(sender_id),
                None if receiver_id is None else str(receiver_id),
                message_type,
                clock_before,
                clock_after,
                ack_status,
            ),
        )

    @staticmethod
    def _validate_record(record: Mapping[str, Any]) -> dict[str, Any]:
        if not isinstance(record, Mapping):
            raise ValueError("record must be a JSON object.")
        student_id = str(record.get("student_id", "")).strip()
        name = str(record.get("name", "")).strip()
        department = str(record.get("department", "")).strip()
        try:
            version_clock = int(record["version_clock"])
            version_node = int(record["version_node"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Record version must include integer clock and node values.") from exc
        deleted_value = record.get("deleted", 0)
        if deleted_value not in (0, 1, False, True):
            raise ValueError("deleted must be a boolean value.")
        if not student_id or len(student_id) > MAX_STUDENT_ID_LENGTH:
            raise ValueError(f"Student ID must contain 1 to {MAX_STUDENT_ID_LENGTH} characters.")
        if version_clock < 0 or version_node not in NODE_PORTS:
            raise ValueError("Record version is outside the supported range.")
        deleted = int(bool(deleted_value))
        if not deleted and (not name or not department):
            raise ValueError("Active records require a name and department.")
        if len(name) > MAX_FIELD_LENGTH or len(department) > MAX_FIELD_LENGTH:
            raise ValueError(f"Student fields must be no longer than {MAX_FIELD_LENGTH} characters.")
        return {
            "student_id": student_id,
            "name": name,
            "department": department,
            "version_clock": version_clock,
            "version_node": version_node,
            "deleted": deleted,
            "event_id": record.get("event_id"),
        }

    def _apply_record(self, conn: sqlite3.Connection, record: Mapping[str, Any]) -> bool:
        value = self._validate_record(record)
        current = conn.execute(
            "SELECT version_clock, version_node FROM students WHERE student_id=?",
            (value["student_id"],),
        ).fetchone()
        incoming_version = (value["version_clock"], value["version_node"])
        if current and incoming_version <= (
            int(current["version_clock"]),
            int(current["version_node"]),
        ):
            return False
        conn.execute(
            """
            INSERT INTO students
            (student_id, name, department, version_clock, version_node, deleted, event_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(student_id) DO UPDATE SET
                name=excluded.name,
                department=excluded.department,
                version_clock=excluded.version_clock,
                version_node=excluded.version_node,
                deleted=excluded.deleted,
                event_id=excluded.event_id
            """,
            (
                value["student_id"],
                value["name"],
                value["department"],
                value["version_clock"],
                value["version_node"],
                value["deleted"],
                value.get("event_id"),
            ),
        )
        return True

    def rows(self, include_deleted: bool = True) -> list[dict[str, Any]]:
        query = "SELECT * FROM students"
        if not include_deleted:
            query += " WHERE deleted=0"
        query += " ORDER BY student_id"
        with self.lock, self.connect() as conn:
            return [dict(row) for row in conn.execute(query).fetchall()]

    def get_status(self) -> dict[str, Any]:
        with self.lock, self.connect() as conn:
            active_count = int(
                conn.execute("SELECT COUNT(*) FROM students WHERE deleted=0").fetchone()[0]
            )
            total_count = int(conn.execute("SELECT COUNT(*) FROM students").fetchone()[0])
            pending_count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM pending_replications WHERE status != 'ACKNOWLEDGED'"
                ).fetchone()[0]
            )
            return {
                "ok": True,
                "node_id": self.node_id,
                "clock": self.clock,
                "records": active_count,
                "total_records": total_count,
                "pending_replications": pending_count,
                "port": self.port,
            }

    def get_events(self, limit: int = 100) -> list[dict[str, Any]]:
        try:
            safe_limit = max(1, min(int(limit), EVENT_LIMIT))
        except (TypeError, ValueError) as exc:
            raise ValueError("Event limit must be an integer.") from exc
        with self.lock, self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events ORDER BY lamport_clock DESC, node_id DESC, id DESC LIMIT ?",
                (safe_limit,),
            ).fetchall()
            return [dict(row) for row in reversed(rows)]

    def get_replication_status(self, limit: int = 200) -> list[dict[str, Any]]:
        with self.lock, self.connect() as conn:
            rows = conn.execute(
                """
                SELECT event_id, target_node_id, student_id, version_clock,
                       version_node, status, attempts, message_id, last_error, updated_at
                FROM pending_replications
                ORDER BY updated_at DESC LIMIT ?
                """,
                (max(1, min(int(limit), EVENT_LIMIT)),),
            ).fetchall()
            return [dict(row) for row in rows]

    def _response(self, request: Mapping[str, Any], **fields: Any) -> dict[str, Any]:
        return {
            "ok": True,
            "reply_to": request["message_id"],
            "sender_id": self.node_id,
            "receiver_id": request["sender_id"],
            "clock": self.clock,
            **fields,
        }

    def _error_response(self, request: Mapping[str, Any], error: str) -> dict[str, Any]:
        return {
            "ok": False,
            "reply_to": request.get("message_id"),
            "sender_id": self.node_id,
            "receiver_id": request.get("sender_id"),
            "clock": self.clock,
            "error": error,
        }

    def _handle_client_write(self, request: Mapping[str, Any]) -> dict[str, Any]:
        if self.node_id != 1:
            raise ValueError("Writes are coordinated by primary Node 1.")
        operation = str(request.get("operation", "")).upper()
        if operation not in {"ADD", "UPDATE", "DELETE"}:
            raise ValueError("Unsupported operation.")
        student_id = str(request.get("student_id", "")).strip()
        if not student_id or len(student_id) > MAX_STUDENT_ID_LENGTH:
            raise ValueError(f"Student ID must contain 1 to {MAX_STUDENT_ID_LENGTH} characters.")
        name = str(request.get("name", "")).strip()
        department = str(request.get("department", "")).strip()
        if operation in {"ADD", "UPDATE"}:
            if not name or not department:
                raise ValueError("Name and department are required.")
            if len(name) > MAX_FIELD_LENGTH or len(department) > MAX_FIELD_LENGTH:
                raise ValueError(f"Student fields must be no longer than {MAX_FIELD_LENGTH} characters.")

        message_id = str(request["message_id"])
        with self.lock, self.connect() as conn:
            cached = conn.execute(
                "SELECT response_json FROM write_requests WHERE message_id=?",
                (message_id,),
            ).fetchone()
            if cached:
                conn.commit()
                response = json.loads(cached["response_json"])
                response.update(
                    reply_to=request["message_id"],
                    sender_id=self.node_id,
                    receiver_id=request["sender_id"],
                    clock=self.clock,
                )
                return response

            conn.execute("BEGIN IMMEDIATE")
            current = conn.execute(
                "SELECT * FROM students WHERE student_id=?",
                (student_id,),
            ).fetchone()
            if operation == "ADD" and current:
                raise ValueError(f"Student ID {student_id} already exists.")
            if operation == "UPDATE" and (not current or current["deleted"]):
                raise ValueError(f"Active student {student_id} was not found.")
            if operation == "DELETE" and (not current or current["deleted"]):
                raise ValueError(f"Active student {student_id} was not found.")

            before, clock = self._tick(conn)
            event_id = str(uuid.uuid4())
            description = (
                f"{operation.title()} student {student_id}"
                + (f": {name}" if operation != "DELETE" else "")
            )
            record = {
                "student_id": student_id,
                "name": "" if operation == "DELETE" else name,
                "department": "" if operation == "DELETE" else department,
                "version_clock": clock,
                "version_node": self.node_id,
                "deleted": int(operation == "DELETE"),
                "event_id": event_id,
            }
            self._apply_record(conn, record)
            self._append_event(
                conn,
                "LOCAL_WRITE",
                description,
                before,
                clock,
                event_id=event_id,
                message_id=message_id,
                sender_id=request["sender_id"],
                receiver_id=self.node_id,
                message_type="CLIENT_WRITE",
                ack_status="COMMITTED",
            )
            for target_node_id in (2, 3):
                conn.execute(
                    """
                    INSERT INTO pending_replications
                    (event_id, target_node_id, student_id, version_clock, version_node,
                     record_json, status, attempts, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'PENDING', 0, ?)
                    """,
                    (
                        event_id,
                        target_node_id,
                        student_id,
                        clock,
                        self.node_id,
                        json.dumps(record, ensure_ascii=False),
                        wall_time(),
                    ),
                )
            response = {
                "ok": True,
                "primary_committed": True,
                "replication_complete": False,
                "event_id": event_id,
                "clock": clock,
                "record": record,
                "replicas": [
                    {"node_id": target, "ok": False, "status": "PENDING", "message": "Pending"}
                    for target in (2, 3)
                ],
            }
            conn.execute(
                "INSERT INTO write_requests(message_id, response_json, created_at) VALUES (?, ?, ?)",
                (message_id, json.dumps(response, ensure_ascii=False), wall_time()),
            )
            conn.commit()

        futures = []
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="replicate") as executor:
            for target_node_id in (2, 3):
                futures.append(
                    executor.submit(
                        self._replicate_to_node,
                        event_id,
                        target_node_id,
                        record,
                        description,
                    )
                )
            replica_results = [future.result() for future in futures]

        response.update(
            replicas=replica_results,
            replication_complete=all(item["ok"] for item in replica_results),
        )
        with self.lock, self.connect() as conn:
            conn.execute(
                "UPDATE write_requests SET response_json=? WHERE message_id=?",
                (json.dumps(response, ensure_ascii=False), message_id),
            )
            conn.commit()
        response.update(
            reply_to=request["message_id"],
            sender_id=self.node_id,
            receiver_id=request["sender_id"],
            clock=self.clock,
        )
        return response

    def _replicate_to_node(
        self,
        event_id: str,
        target_node_id: int,
        record: Mapping[str, Any],
        description: str,
    ) -> dict[str, Any]:
        message_id = str(uuid.uuid4())
        with self.lock, self.connect() as conn:
            row = conn.execute(
                """
                SELECT attempts, status, message_id FROM pending_replications
                WHERE event_id=? AND target_node_id=?
                """,
                (event_id, target_node_id),
            ).fetchone()
            if row and row["status"] == "ACKNOWLEDGED":
                return {
                    "node_id": target_node_id,
                    "ok": True,
                    "status": "ACKNOWLEDGED",
                    "message": "Replica already acknowledged",
                }
            attempts = int(row["attempts"]) + 1 if row else 1
            if row and row["message_id"]:
                message_id = row["message_id"]
            before, sender_clock = self._tick(conn)
            self._append_event(
                conn,
                "SEND",
                f"Sending {record['student_id']} to Node {target_node_id}",
                before,
                sender_clock,
                event_id=f"{event_id}:send:{target_node_id}:{attempts}",
                message_id=message_id,
                sender_id=self.node_id,
                receiver_id=target_node_id,
                message_type="REPLICATE",
                ack_status="PENDING",
            )
            conn.execute(
                """
                UPDATE pending_replications SET status='PENDING', attempts=?,
                    message_id=?, last_error=NULL, updated_at=?
                WHERE event_id=? AND target_node_id=?
                """,
                (attempts, message_id, wall_time(), event_id, target_node_id),
            )
            conn.commit()

        try:
            ack = send_request(
                target_node_id,
                {
                    "action": "REPLICATE",
                    "message_id": message_id,
                    "sender_id": self.node_id,
                    "sender_clock": sender_clock,
                    "event_id": event_id,
                    "record": dict(record),
                    "description": description,
                },
                timeout=1.0,
                retries=1,
                sender_id=self.node_id,
                sender_clock=sender_clock,
                host=self.host,
                ports=self.ports,
            )
            if not ack["ok"]:
                raise ProtocolError(str(ack.get("error", "Replica rejected the update.")))
            ack_clock = ack.get("clock", sender_clock)
            if not isinstance(ack_clock, int) or isinstance(ack_clock, bool) or ack_clock < 0:
                raise ProtocolError("Replica acknowledgement has an invalid clock.")
            with self.lock, self.connect() as conn:
                before, after = self._tick(conn, ack_clock)
                self._append_event(
                    conn,
                    "ACK_RECEIVED",
                    f"Node {target_node_id} acknowledged {record['student_id']}",
                    before,
                    after,
                    event_id=f"{event_id}:ack:{target_node_id}:{attempts}",
                    message_id=ack.get("reply_to"),
                    sender_id=target_node_id,
                    receiver_id=self.node_id,
                    message_type="REPLICATION_ACK",
                    ack_status="ACKNOWLEDGED",
                )
                conn.execute(
                    """
                    UPDATE pending_replications SET status='ACKNOWLEDGED',
                        last_error=NULL, updated_at=?
                    WHERE event_id=? AND target_node_id=?
                    """,
                    (wall_time(), event_id, target_node_id),
                )
                conn.execute(
                    """
                    UPDATE events SET ack_status='ACKNOWLEDGED'
                    WHERE message_id=? AND node_id=? AND event_type='SEND'
                    """,
                    (message_id, self.node_id),
                )
                conn.commit()
            return {
                "node_id": target_node_id,
                "ok": True,
                "status": "ACKNOWLEDGED",
                "message": ack.get("message", "Replica acknowledged"),
                "clock": ack_clock,
            }
        except (OSError, ValueError, ProtocolError) as exc:
            with self.lock, self.connect() as conn:
                before, after = self._tick(conn)
                self._append_event(
                    conn,
                    "REPLICATION_FAILED",
                    f"Node {target_node_id} did not acknowledge {record['student_id']}: {exc}",
                    before,
                    after,
                    event_id=f"{event_id}:failed:{target_node_id}:{attempts}",
                    message_id=message_id,
                    sender_id=self.node_id,
                    receiver_id=target_node_id,
                    message_type="REPLICATE",
                    ack_status="FAILED",
                )
                conn.execute(
                    """
                    UPDATE pending_replications SET status='FAILED',
                        last_error=?, updated_at=?
                    WHERE event_id=? AND target_node_id=?
                    """,
                    (str(exc), wall_time(), event_id, target_node_id),
                )
                conn.execute(
                    """
                    UPDATE events SET ack_status='FAILED'
                    WHERE message_id=? AND node_id=? AND event_type='SEND'
                    """,
                    (message_id, self.node_id),
                )
                conn.commit()
            return {
                "node_id": target_node_id,
                "ok": False,
                "status": "FAILED",
                "message": str(exc),
            }

    def _handle_replication(self, request: Mapping[str, Any]) -> dict[str, Any]:
        if request["sender_id"] != 1:
            raise ValueError("Only primary Node 1 may replicate records.")
        event_id = request.get("event_id")
        if not isinstance(event_id, str) or not event_id:
            raise ValueError("REPLICATE requires an event_id.")
        sender_clock = request.get("sender_clock")
        if not isinstance(sender_clock, int) or isinstance(sender_clock, bool) or sender_clock < 0:
            raise ValueError("REPLICATE requires a valid sender_clock.")
        record = self._validate_record(request.get("record", {}))
        with self.lock, self.connect() as conn:
            exists = conn.execute(
                "SELECT 1 FROM events WHERE event_id=?",
                (event_id,),
            ).fetchone()
            if exists:
                conn.commit()
                return self._response(
                    request,
                    event_id=event_id,
                    duplicate=True,
                    changed=False,
                    message="Event already applied",
                )
            conn.execute("BEGIN IMMEDIATE")
            before, clock = self._tick(conn, sender_clock)
            changed = self._apply_record(conn, {**record, "event_id": event_id})
            self._append_event(
                conn,
                "RECEIVE_REPLICATION",
                request.get("description", "Replica update")
                + (" (applied)" if changed else " (stale version ignored)"),
                before,
                clock,
                event_id=event_id,
                message_id=request["message_id"],
                sender_id=request["sender_id"],
                receiver_id=self.node_id,
                message_type="REPLICATE",
                ack_status="ACKNOWLEDGED",
            )
            conn.commit()
        return self._response(
            request,
            event_id=event_id,
            duplicate=False,
            changed=changed,
            message="Replica updated" if changed else "Stale version ignored",
        )

    def _handle_sync(self, request: Mapping[str, Any]) -> dict[str, Any]:
        record = self._validate_record(request.get("record", {}))
        sender_clock = request.get("sender_clock")
        if not isinstance(sender_clock, int) or isinstance(sender_clock, bool) or sender_clock < 0:
            raise ValueError("SYNC_APPLY requires a valid sender_clock.")
        event_id = record.get("event_id") or str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                json.dumps(record, sort_keys=True, ensure_ascii=False),
            )
        )
        with self.lock, self.connect() as conn:
            exists = conn.execute(
                "SELECT 1 FROM events WHERE event_id=?",
                (event_id,),
            ).fetchone()
            if exists:
                conn.commit()
                return self._response(
                    request,
                    event_id=event_id,
                    duplicate=True,
                    changed=False,
                    message="Version already synchronized",
                )
            conn.execute("BEGIN IMMEDIATE")
            before, clock = self._tick(conn, sender_clock)
            changed = self._apply_record(conn, {**record, "event_id": event_id})
            self._append_event(
                conn,
                "RECOVERY_APPLY",
                f"Recovery synchronization for {record['student_id']}",
                before,
                clock,
                event_id=event_id,
                message_id=request["message_id"],
                sender_id=request["sender_id"],
                receiver_id=self.node_id,
                message_type="SYNC_APPLY",
                ack_status="APPLIED" if changed else "STALE",
            )
            conn.commit()
        return self._response(
            request,
            event_id=event_id,
            duplicate=False,
            changed=changed,
            message="Version synchronized" if changed else "Newer version already present",
        )

    def _handle_mark_synced(self, request: Mapping[str, Any]) -> dict[str, Any]:
        if self.node_id != 1:
            raise ValueError("Replication status is coordinated by Node 1.")
        target_node_id = request.get("target_node_id")
        if target_node_id not in (2, 3):
            raise ValueError("target_node_id must be Node 2 or Node 3.")
        records = request.get("records")
        if not isinstance(records, list):
            raise ValueError("records must be a list.")
        versions: dict[str, tuple[int, int]] = {}
        for item in records:
            record = self._validate_record(item)
            versions[record["student_id"]] = (record["version_clock"], record["version_node"])

        with self.lock, self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            before, clock = self._tick(conn)
            pending = conn.execute(
                """
                SELECT event_id, student_id, version_clock, version_node
                FROM pending_replications WHERE target_node_id=? AND status != 'ACKNOWLEDGED'
                """,
                (target_node_id,),
            ).fetchall()
            acknowledged = 0
            for row in pending:
                version = versions.get(row["student_id"])
                if version and version >= (int(row["version_clock"]), int(row["version_node"])):
                    conn.execute(
                        """
                        UPDATE pending_replications SET status='ACKNOWLEDGED',
                            last_error=NULL, updated_at=?
                        WHERE event_id=? AND target_node_id=?
                        """,
                        (wall_time(), row["event_id"], target_node_id),
                    )
                    acknowledged += 1
            self._append_event(
                conn,
                "RECOVERY_CONFIRMED",
                f"Node {target_node_id} recovery state verified",
                before,
                clock,
                event_id=f"{request['message_id']}:recovery-confirmed",
                message_id=request["message_id"],
                sender_id=request["sender_id"],
                receiver_id=self.node_id,
                message_type="MARK_SYNCED",
                ack_status="ACKNOWLEDGED",
            )
            conn.commit()
        return self._response(request, acknowledged=acknowledged)

    def _handle_retry_pending(self, request: Mapping[str, Any]) -> dict[str, Any]:
        if self.node_id != 1:
            raise ValueError("Pending replication retries are coordinated by primary Node 1.")
        target_node_id = request.get("target_node_id")
        if target_node_id is not None and target_node_id not in (2, 3):
            raise ValueError("target_node_id must be Node 2 or Node 3.")
        limit = request.get("limit", 50)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 200:
            raise ValueError("limit must be an integer between 1 and 200.")
        with self.lock, self.connect() as conn:
            query = """
                SELECT event_id, target_node_id, record_json
                FROM pending_replications WHERE status != 'ACKNOWLEDGED'
            """
            parameters: tuple[Any, ...] = ()
            if target_node_id is not None:
                query += " AND target_node_id=?"
                parameters = (target_node_id,)
            query += " ORDER BY updated_at, event_id LIMIT ?"
            rows = [
                dict(row)
                for row in conn.execute(query, parameters + (limit,)).fetchall()
            ]

        results = []
        for row in rows:
            record = json.loads(row["record_json"])
            result = self._replicate_to_node(
                row["event_id"],
                int(row["target_node_id"]),
                record,
                f"Retry replication for {record['student_id']}",
            )
            results.append(result)
        with self.lock, self.connect() as conn:
            remaining_query = (
                "SELECT COUNT(*) FROM pending_replications "
                "WHERE status != 'ACKNOWLEDGED'"
            )
            remaining_parameters: tuple[Any, ...] = ()
            if target_node_id is not None:
                remaining_query += " AND target_node_id=?"
                remaining_parameters = (target_node_id,)
            remaining = int(conn.execute(remaining_query, remaining_parameters).fetchone()[0])
        return self._response(request, retried=len(results), remaining=remaining, results=results)

    def handle_request(self, request: Mapping[str, Any]) -> dict[str, Any]:
        validate_message(request)
        action = request["action"]
        try:
            if action == "PING":
                return self._response(request, **self.get_status())
            if action == "GET_STATE":
                return self._response(
                    request,
                    records=self.rows(include_deleted=True),
                )
            if action == "GET_EVENTS":
                return self._response(request, events=self.get_events(request.get("limit", 100)))
            if action == "GET_REPLICATION_STATUS":
                return self._response(request, replications=self.get_replication_status())
            if action == "RETRY_PENDING":
                return self._handle_retry_pending(request)
            if action == "CLIENT_WRITE":
                return self._handle_client_write(request)
            if action == "REPLICATE":
                return self._handle_replication(request)
            if action == "SYNC_APPLY":
                return self._handle_sync(request)
            if action == "MARK_SYNCED":
                return self._handle_mark_synced(request)
            if action == "SHUTDOWN":
                return self._response(request, message="Shutdown accepted")
            raise ValueError(f"Unknown action: {action}")
        except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
            return self._error_response(request, str(exc))


class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


class Handler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        request_message: dict[str, Any] | None = None
        should_shutdown = False
        try:
            frame = self.rfile.readline(MAX_FRAME_BYTES + 1)
            if not frame:
                return
            if len(frame) > MAX_FRAME_BYTES or not frame.endswith(b"\n"):
                raise ProtocolError("Request frame is oversized or missing its newline terminator.")
            parsed = json.loads(frame[:-1].decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ProtocolError("Request JSON must be an object.")
            validate_message(parsed)
            request_message = parsed
            response = self.server.state.handle_request(parsed)
            should_shutdown = parsed.get("action") == "SHUTDOWN" and response.get("ok", False)
        except (UnicodeDecodeError, json.JSONDecodeError, ProtocolError, OSError) as exc:
            response = {
                "ok": False,
                "reply_to": request_message.get("message_id") if request_message else None,
                "sender_id": self.server.state.node_id,
                "receiver_id": request_message.get("sender_id") if request_message else None,
                "clock": self.server.state.clock,
                "error": str(exc),
            }
        try:
            self.wfile.write(
                (json.dumps(response, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
            )
            self.wfile.flush()
        except OSError:
            return
        if should_shutdown:
            threading.Thread(target=self.server.shutdown, daemon=True).start()


def make_server(
    state: NodeState,
    host: str | None = None,
    port: int | None = None,
) -> ThreadedTCPServer:
    server = ThreadedTCPServer(
        (host or state.host, state.port if port is None else port),
        Handler,
    )
    server.state = state
    return server


def send_to_node(
    node_id: int,
    payload: Mapping[str, Any],
    timeout: float = 2.5,
    retries: int = 1,
    *,
    sender_id: int | str = "dashboard",
    sender_clock: int | None = None,
    host: str = HOST,
    ports: Mapping[int, int] = PORTS,
) -> dict[str, Any]:
    return send_request(
        node_id,
        payload,
        timeout=timeout,
        retries=retries,
        sender_id=sender_id,
        sender_clock=sender_clock,
        host=host,
        ports=ports,
    )


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python nodes/node_server.py <1|2|3>")
    try:
        node_id = int(sys.argv[1])
    except ValueError as exc:
        raise SystemExit("Node ID must be 1, 2, or 3.") from exc
    if node_id not in PORTS:
        raise SystemExit("Node ID must be 1, 2, or 3.")

    state = NodeState(node_id)
    server = make_server(state)
    print(f"Node {node_id} listening on {HOST}:{state.port}", flush=True)
    try:
        server.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        print(f"Node {node_id} shutting down.", flush=True)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
