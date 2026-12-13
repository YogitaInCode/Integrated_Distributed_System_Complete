from __future__ import annotations

import socket
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from core.protocol import ProtocolError, build_message, decode_frame, encode_frame, request
from nodes.node_server import NodeState, make_server


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class ProtocolTests(unittest.TestCase):
    def test_newline_json_round_trip_and_validation(self) -> None:
        message = build_message({"action": "PING"})
        response = {
            "ok": True,
            "reply_to": message["message_id"],
            "sender_id": 1,
        }
        frame = encode_frame(response)
        self.assertTrue(frame.endswith(b"\n"))
        self.assertEqual(decode_frame(frame), response)
        with self.assertRaises(ProtocolError):
            build_message({"action": "NOT_A_REAL_ACTION"})
        with self.assertRaises(ProtocolError):
            decode_frame(b'{"ok": true, "reply_to": "x", "sender_id": 1}')


class NodePersistenceTests(unittest.TestCase):
    def test_clock_persists_and_never_regresses(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "node1.db"
            first = NodeState(1, db_path=path)
            self.assertEqual(first.local_tick(), 1)
            self.assertEqual(first.receive_tick(7), 8)
            restarted = NodeState(1, db_path=path)
            self.assertEqual(restarted.get_status()["clock"], 8)
            self.assertEqual(restarted.receive_tick(2), 9)

    def test_concurrent_local_ticks_are_serialized(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            state = NodeState(1, db_path=Path(temp_dir) / "node1.db")
            with ThreadPoolExecutor(max_workers=5) as executor:
                values = list(executor.map(lambda _: state.local_tick(), range(30)))
            self.assertEqual(sorted(values), list(range(1, 31)))
            self.assertEqual(state.get_status()["clock"], 30)


class ClusterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.ports = {node_id: free_port() for node_id in (1, 2, 3)}
        self.states = {
            node_id: NodeState(
                node_id,
                db_path=self.root / f"node{node_id}.db",
                ports=self.ports,
            )
            for node_id in (1, 2, 3)
        }
        self.servers: dict[int, Any] = {}
        self.threads: dict[int, threading.Thread] = {}
        for node_id in (1, 2, 3):
            self.start_test_server(node_id)

    def tearDown(self) -> None:
        for node_id in tuple(self.servers):
            self.stop_test_server(node_id)
        self.temp_dir.cleanup()

    def start_test_server(self, node_id: int) -> None:
        server = make_server(self.states[node_id], port=self.ports[node_id])
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        self.servers[node_id] = server
        self.threads[node_id] = thread
        thread.start()

    def stop_test_server(self, node_id: int) -> None:
        server = self.servers.pop(node_id, None)
        thread = self.threads.pop(node_id, None)
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=3)

    def call(self, node_id: int, payload: dict[str, Any], **options: Any) -> dict[str, Any]:
        return request(
            node_id,
            payload,
            timeout=4,
            host="127.0.0.1",
            ports=self.ports,
            **options,
        )

    def add_record(self, student_id: str) -> dict[str, Any]:
        return self.call(
            1,
            {
                "action": "CLIENT_WRITE",
                "operation": "ADD",
                "student_id": student_id,
                "name": f"Student {student_id}",
                "department": "CSE",
            },
        )

    def test_primary_write_replicates_and_monitoring_is_passive(self) -> None:
        result = self.add_record("S-1")
        self.assertTrue(result["primary_committed"])
        self.assertTrue(result["replication_complete"])
        self.assertEqual([item["status"] for item in result["replicas"]], [
            "ACKNOWLEDGED",
            "ACKNOWLEDGED",
        ])
        self.assertTrue(all(len(self.states[node_id].rows()) == 1 for node_id in (1, 2, 3)))
        clock_before = self.states[1].get_status()["clock"]
        self.call(1, {"action": "PING"})
        self.call(1, {"action": "GET_STATE"})
        self.call(1, {"action": "GET_EVENTS", "limit": 10})
        self.assertEqual(self.states[1].get_status()["clock"], clock_before)

    def test_duplicate_write_request_is_idempotent(self) -> None:
        payload = {
            "action": "CLIENT_WRITE",
            "operation": "ADD",
            "student_id": "S-2",
            "name": "Student S-2",
            "department": "ISE",
            "message_id": "stable-client-request",
        }
        first = self.call(1, payload)
        second = self.call(1, payload)
        self.assertEqual(first["event_id"], second["event_id"])
        self.assertEqual(len(self.states[1].rows()), 1)
        self.assertEqual(len(self.states[2].rows()), 1)

    def test_duplicate_replication_and_stale_version_are_suppressed(self) -> None:
        result = self.add_record("S-3")
        current = self.states[2].rows()[0]
        clock_before = self.states[2].get_status()["clock"]
        duplicate = self.call(
            2,
            {
                "action": "REPLICATE",
                "message_id": "duplicate-replication-message",
                "sender_id": 1,
                "sender_clock": result["clock"],
                "event_id": result["event_id"],
                "record": result["record"],
            },
        )
        self.assertTrue(duplicate["duplicate"])
        self.assertEqual(self.states[2].get_status()["clock"], clock_before)

        stale = dict(current)
        stale.update(version_clock=0, version_node=1, name="Stale copy", event_id="stale-event")
        rejected = self.call(
            2,
            {
                "action": "REPLICATE",
                "sender_id": 1,
                "sender_clock": result["clock"],
                "event_id": "stale-event",
                "record": stale,
            },
        )
        self.assertFalse(rejected["changed"])
        self.assertEqual(self.states[2].rows()[0]["name"], current["name"])

    def test_offline_replica_is_pending_then_recovers_tombstone(self) -> None:
        self.add_record("S-4")
        self.stop_test_server(2)
        delete = self.call(
            1,
            {"action": "CLIENT_WRITE", "operation": "DELETE", "student_id": "S-4"},
        )
        self.assertFalse(delete["replication_complete"])
        self.assertEqual(len(self.states[3].rows(include_deleted=False)), 0)
        pending = self.call(1, {"action": "GET_REPLICATION_STATUS"})["replications"]
        self.assertIn("FAILED", [row["status"] for row in pending if row["target_node_id"] == 2])

        self.states[2] = NodeState(
            2,
            db_path=self.root / "node2.db",
            ports=self.ports,
        )
        self.start_test_server(2)
        source = self.call(1, {"action": "GET_STATE"})
        for record in source["records"]:
            self.call(
                2,
                {
                    "action": "SYNC_APPLY",
                    "sender_id": 1,
                    "sender_clock": source["clock"],
                    "record": record,
                },
            )
        target = self.call(2, {"action": "GET_STATE"})
        tombstone = next(row for row in target["records"] if row["student_id"] == "S-4")
        self.assertEqual(tombstone["deleted"], 1)
        self.assertEqual(self.states[2].rows(include_deleted=False), [])
        self.call(
            1,
            {
                "action": "MARK_SYNCED",
                "target_node_id": 2,
                "records": target["records"],
            },
        )
        pending_after = self.call(1, {"action": "GET_REPLICATION_STATUS"})["replications"]
        self.assertTrue(
            all(
                row["status"] == "ACKNOWLEDGED"
                for row in pending_after
                if row["target_node_id"] == 2
            )
        )

    def test_persistent_outbox_retries_when_replica_returns(self) -> None:
        self.stop_test_server(2)
        write = self.add_record("S-5")
        self.assertFalse(write["replication_complete"])
        self.start_test_server(2)

        retry = self.call(1, {"action": "RETRY_PENDING", "target_node_id": 2})

        self.assertTrue(retry["ok"])
        self.assertEqual(retry["retried"], 1)
        self.assertTrue(retry["results"][0]["ok"])
        self.assertEqual(self.states[2].rows()[0]["student_id"], "S-5")
        pending = self.call(1, {"action": "GET_REPLICATION_STATUS"})["replications"]
        node2_rows = [row for row in pending if row["target_node_id"] == 2]
        self.assertEqual([row["status"] for row in node2_rows], ["ACKNOWLEDGED"])

    def test_parallel_primary_writes_converge(self) -> None:
        requests = [
            {
                "action": "CLIENT_WRITE",
                "operation": "ADD",
                "student_id": f"PAR-{index}",
                "name": f"Parallel {index}",
                "department": "AIML",
            }
            for index in range(4)
        ]
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(lambda payload: self.call(1, payload), requests))
        self.assertTrue(all(result["replication_complete"] for result in results))
        record_sets = [
            {
                row["student_id"]: (
                    row["version_clock"],
                    row["version_node"],
                    row["deleted"],
                )
                for row in self.states[node_id].rows()
            }
            for node_id in (1, 2, 3)
        ]
        self.assertEqual(record_sets[0], record_sets[1])
        self.assertEqual(record_sets[0], record_sets[2])


if __name__ == "__main__":
    unittest.main()
