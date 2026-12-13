"""Validated newline-delimited JSON TCP protocol shared by the dashboard and nodes."""

from __future__ import annotations

import json
import socket
import uuid
from collections.abc import Mapping
from typing import Any

NODE_HOST = "127.0.0.1"
NODE_PORTS = {1: 8101, 2: 8102, 3: 8103}
MAX_FRAME_BYTES = 1024 * 1024
MAX_RETRIES = 2
SUPPORTED_ACTIONS = {
    "PING",
    "GET_STATE",
    "GET_EVENTS",
    "CLIENT_WRITE",
    "REPLICATE",
    "SYNC_APPLY",
    "GET_REPLICATION_STATUS",
    "RETRY_PENDING",
    "MARK_SYNCED",
    "SHUTDOWN",
}


class ProtocolError(ValueError):
    """Raised when a TCP message violates the JSON line protocol."""


def build_message(
    payload: Mapping[str, Any],
    *,
    sender_id: int | str = "dashboard",
    sender_clock: int | None = None,
    message_id: str | None = None,
) -> dict[str, Any]:
    if not isinstance(payload, Mapping):
        raise ProtocolError("Message payload must be a JSON object.")

    action = payload.get("action")
    if not isinstance(action, str) or action not in SUPPORTED_ACTIONS:
        raise ProtocolError(f"Unsupported message action: {action!r}")

    message = dict(payload)
    message["message_id"] = message_id or message.get("message_id") or str(uuid.uuid4())
    message["sender_id"] = message.get("sender_id", sender_id)
    if sender_clock is not None:
        message["sender_clock"] = sender_clock

    validate_message(message)
    return message


def validate_message(message: Mapping[str, Any]) -> None:
    if not isinstance(message, Mapping):
        raise ProtocolError("Message must be a JSON object.")

    action = message.get("action")
    if not isinstance(action, str) or action not in SUPPORTED_ACTIONS:
        raise ProtocolError(f"Unsupported message action: {action!r}")
    message_id = message.get("message_id")
    if not isinstance(message_id, str) or not message_id.strip():
        raise ProtocolError("message_id must be a non-empty string.")
    sender_id = message.get("sender_id")
    if not isinstance(sender_id, (int, str)) or isinstance(sender_id, bool):
        raise ProtocolError("sender_id must be a node number or a descriptive string.")
    sender_clock = message.get("sender_clock")
    if sender_clock is not None and (
        not isinstance(sender_clock, int)
        or isinstance(sender_clock, bool)
        or sender_clock < 0
    ):
        raise ProtocolError("sender_clock must be a non-negative integer.")


def encode_frame(message: Mapping[str, Any]) -> bytes:
    try:
        frame = json.dumps(message, ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"
    except (TypeError, ValueError) as exc:
        raise ProtocolError(f"Message cannot be encoded as JSON: {exc}") from exc
    if len(frame) > MAX_FRAME_BYTES:
        raise ProtocolError(f"Message exceeds the {MAX_FRAME_BYTES}-byte frame limit.")
    return frame


def decode_frame(frame: bytes) -> dict[str, Any]:
    if not frame:
        raise ProtocolError("Node closed the connection without a response.")
    if len(frame) > MAX_FRAME_BYTES:
        raise ProtocolError(f"Response exceeds the {MAX_FRAME_BYTES}-byte frame limit.")
    if not frame.endswith(b"\n"):
        raise ProtocolError("Response is not terminated by a newline.")
    try:
        message = json.loads(frame[:-1].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError(f"Response is not valid UTF-8 JSON: {exc}") from exc
    if not isinstance(message, dict):
        raise ProtocolError("Response JSON must be an object.")
    if not isinstance(message.get("ok"), bool):
        raise ProtocolError("Response must contain a boolean 'ok' field.")
    return message


def request(
    node_id: int,
    payload: Mapping[str, Any],
    timeout: float = 2.5,
    retries: int = 0,
    *,
    sender_id: int | str = "dashboard",
    sender_clock: int | None = None,
    host: str = NODE_HOST,
    ports: Mapping[int, int] = NODE_PORTS,
) -> dict[str, Any]:
    if node_id not in ports:
        raise ValueError(f"Unknown node: {node_id}")
    if timeout <= 0:
        raise ValueError("timeout must be greater than zero.")
    if retries < 0 or retries > MAX_RETRIES:
        raise ValueError(f"retries must be between 0 and {MAX_RETRIES}.")

    message = build_message(
        payload,
        sender_id=sender_id,
        sender_clock=sender_clock,
    )
    frame = encode_frame(message)
    last_error: OSError | ProtocolError | None = None

    for attempt in range(retries + 1):
        try:
            with socket.create_connection((host, ports[node_id]), timeout=timeout) as sock:
                sock.settimeout(timeout)
                sock.sendall(frame)
                sock.shutdown(socket.SHUT_WR)
                with sock.makefile("rb") as stream:
                    response = decode_frame(stream.readline(MAX_FRAME_BYTES + 1))
            if response.get("reply_to") != message["message_id"]:
                raise ProtocolError("Response message ID does not match the request.")
            if response.get("sender_id") != node_id:
                raise ProtocolError(f"Response came from an unexpected node: {response.get('sender_id')!r}")
            return response
        except (OSError, ProtocolError) as exc:
            last_error = exc
            if attempt == retries:
                break

    assert last_error is not None
    raise last_error
