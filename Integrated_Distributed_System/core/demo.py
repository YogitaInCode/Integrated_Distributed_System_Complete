"""Guided, real-operation demonstration of replication failure and recovery."""

from __future__ import annotations

import uuid
from typing import Any

from core.node_manager import restart_node, start_all, start_node, stop_node
from core.protocol import request


def _require_ok(result: dict[str, Any], action: str) -> dict[str, Any]:
    if not result.get("ok"):
        raise RuntimeError(result.get("error", f"{action} failed."))
    return result


def _state(node_id: int) -> dict[str, Any]:
    return _require_ok(request(node_id, {"action": "GET_STATE"}), f"Read Node {node_id}")


def _signature(records: list[dict[str, Any]]) -> dict[str, tuple[Any, ...]]:
    return {
        row["student_id"]: (
            int(row["version_clock"]),
            int(row["version_node"]),
            int(row.get("deleted", 0)),
            row.get("name", ""),
            row.get("department", ""),
        )
        for row in records
    }


def _write(operation: str, student_id: str, name: str) -> dict[str, Any]:
    return _require_ok(
        request(
            1,
            {
                "action": "CLIENT_WRITE",
                "operation": operation,
                "student_id": student_id,
                "name": name,
                "department": "CSE",
            },
            timeout=10,
            retries=1,
        ),
        f"{operation} student {student_id}",
    )


def run_demo() -> list[dict[str, str]]:
    steps: list[dict[str, str]] = []
    node2_stopped = False

    def record(label: str, details: str) -> None:
        steps.append({"step": label, "status": "Complete", "details": details})

    try:
        startup = start_all()
        failures = [message for ok, message in startup if not ok]
        if failures:
            raise RuntimeError("Could not start all nodes: " + "; ".join(failures))
        record("Start nodes", "All three independent node processes are online.")

        student_id = f"DEMO-{uuid.uuid4().hex[:10].upper()}"
        initial = _write("ADD", student_id, "Distributed Demo Student")
        if not initial.get("replication_complete"):
            raise RuntimeError("Initial record was not acknowledged by every replica.")
        initial_states = [_state(node_id) for node_id in (1, 2, 3)]
        if not all(
            _signature(state["records"]) == _signature(initial_states[0]["records"])
            for state in initial_states[1:]
        ):
            raise RuntimeError("Initial write did not converge across all node databases.")
        record(
            "Write and replicate",
            f"{student_id} committed at Node 1 at Lamport clock {initial['clock']} and acknowledged by Nodes 2 and 3.",
        )

        stopped, stop_message = stop_node(2)
        if not stopped:
            raise RuntimeError(stop_message)
        node2_stopped = True
        record("Simulate replica failure", "Node 2 stopped; Node 1 remains the write coordinator.")

        updated = _write("UPDATE", student_id, "Updated Demo Student")
        statuses = {item["node_id"]: item for item in updated.get("replicas", [])}
        if updated.get("replication_complete"):
            raise RuntimeError("The offline replica was incorrectly reported as replicated.")
        if not statuses.get(3, {}).get("ok") or statuses.get(2, {}).get("ok"):
            raise RuntimeError("Expected Node 3 acknowledgement and Node 2 pending status.")
        record(
            "Write through replica failure",
            f"Node 1 committed update at clock {updated['clock']}; Node 3 acknowledged and Node 2 remains pending.",
        )

        started, start_message = start_node(2)
        if not started:
            raise RuntimeError(start_message)
        node2_stopped = False
        record("Restart replica", "Node 2 restarted with its persistent SQLite state.")

        source = _state(1)
        for record_value in source["records"]:
            _require_ok(
                request(
                    2,
                    {
                        "action": "SYNC_APPLY",
                        "sender_id": 1,
                        "sender_clock": source["clock"],
                        "record": record_value,
                    },
                    retries=1,
                ),
                f"Synchronize {record_value['student_id']} to Node 2",
            )
        target = _state(2)
        _require_ok(
            request(
                1,
                {
                    "action": "MARK_SYNCED",
                    "target_node_id": 2,
                    "records": target["records"],
                },
            ),
            "Confirm Node 2 recovery",
        )
        record("Synchronize missed versions", "Node 2 applied the latest record versions and tombstones.")

        final_states = [_state(node_id) for node_id in (1, 2, 3)]
        signatures = [_signature(state["records"]) for state in final_states]
        if not signatures[0] == signatures[1] == signatures[2]:
            raise RuntimeError("Replica convergence verification failed.")
        record("Verify convergence", "All three full record/version/deletion maps match.")
    except Exception as exc:
        steps.append({"step": "Demonstration stopped", "status": "Failed", "details": str(exc)})
        if node2_stopped:
            restarted, message = restart_node(2)
            steps.append(
                {
                    "step": "Restore Node 2",
                    "status": "Complete" if restarted else "Failed",
                    "details": message,
                }
            )
    return steps
