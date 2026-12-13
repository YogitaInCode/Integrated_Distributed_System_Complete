"""Start and stop the three local node server processes."""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from core.protocol import NODE_PORTS, request

ROOT = Path(__file__).resolve().parents[1]
NODE_SCRIPT = ROOT / "nodes" / "node_server.py"
LOG_DIR = ROOT / "logs"
PROCESSES: dict[int, subprocess.Popen[bytes]] = {}
START_TIMEOUT_SECONDS = 5.0
SHUTDOWN_TIMEOUT_SECONDS = 3.0


def _validate_node_id(node_id: int) -> None:
    if node_id not in NODE_PORTS:
        raise ValueError("Node ID must be 1, 2, or 3.")


def _is_online(node_id: int, timeout: float = 0.3) -> bool:
    try:
        return bool(request(node_id, {"action": "PING"}, timeout=timeout).get("ok"))
    except (OSError, ValueError):
        return False


def start_node(node_id: int) -> tuple[bool, str]:
    _validate_node_id(node_id)
    existing = PROCESSES.get(node_id)
    if existing is not None and existing.poll() is None:
        if _is_online(node_id):
            return True, f"Node {node_id} is already running."
        return False, f"Node {node_id} process is running but its TCP endpoint is not responding."
    PROCESSES.pop(node_id, None)

    if _is_online(node_id):
        return True, f"Node {node_id} is already online."

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    with (LOG_DIR / f"node{node_id}.log").open("a", encoding="utf-8") as log_file:
        process = subprocess.Popen(
            [sys.executable, str(NODE_SCRIPT), str(node_id)],
            cwd=str(ROOT),
            stdout=log_file,
            stderr=subprocess.STDOUT,
            env=env,
            creationflags=creationflags,
        )
    PROCESSES[node_id] = process

    deadline = time.monotonic() + START_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if process.poll() is not None:
            PROCESSES.pop(node_id, None)
            return False, f"Node {node_id} exited during startup. Check logs/node{node_id}.log."
        if _is_online(node_id, timeout=0.25):
            return True, f"Node {node_id} is online."
        time.sleep(0.1)

    process.terminate()
    try:
        process.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
    PROCESSES.pop(node_id, None)
    return False, f"Node {node_id} did not become ready within {START_TIMEOUT_SECONDS:g} seconds."


def start_all() -> list[tuple[bool, str]]:
    return [start_node(node_id) for node_id in (1, 2, 3)]


def stop_node(node_id: int) -> tuple[bool, str]:
    _validate_node_id(node_id)
    process = PROCESSES.get(node_id)
    if process is not None and process.poll() is not None:
        PROCESSES.pop(node_id, None)
        process = None

    if not _is_online(node_id):
        return False, f"Node {node_id} is already offline."
    try:
        response = request(node_id, {"action": "SHUTDOWN"}, timeout=1.0, retries=1)
        if not response.get("ok"):
            return False, f"Node {node_id} rejected shutdown: {response.get('error', 'unknown error')}"
    except (OSError, ValueError) as exc:
        return False, f"Could not request graceful shutdown for Node {node_id}: {exc}"

    if process is None:
        deadline = time.monotonic() + SHUTDOWN_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if not _is_online(node_id):
                return True, f"Node {node_id} stopped."
            time.sleep(0.1)
        return False, f"Node {node_id} did not stop within {SHUTDOWN_TIMEOUT_SECONDS:g} seconds."
    try:
        process.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
    except subprocess.TimeoutExpired:
        process.terminate()
        try:
            process.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
    PROCESSES.pop(node_id, None)
    return True, f"Node {node_id} stopped."


def stop_all() -> list[tuple[bool, str]]:
    return [stop_node(node_id) for node_id in (1, 2, 3)]


def restart_node(node_id: int) -> tuple[bool, str]:
    _validate_node_id(node_id)
    if _is_online(node_id):
        stopped, message = stop_node(node_id)
        if not stopped:
            return False, message
    return start_node(node_id)
