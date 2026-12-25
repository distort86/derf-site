"""Stdio MCP server for the short-clip publish tools. No browser is driven."""

from __future__ import annotations

import json
import sys
from typing import Any

from tools.short_clips.clip_set import ClipSetError
from tools.short_clips.publish import PublishError
from tools.short_clips.tools import call_tool, list_tools
from tools.short_clips.upload import UploadError
from tools.short_clips.verify import VerifyError

SERVER_NAME = "derf-short-clips"
PROTOCOL_VERSION = "2024-11-05"
TOOL_ERRORS = (ClipSetError, PublishError, UploadError, VerifyError, KeyError, ValueError)


def handle_rpc(message: dict[str, Any]) -> dict[str, Any] | None:
    """Handle one JSON-RPC request and return the response, or None for a notice.

    Args:
        message: Decoded JSON-RPC object.

    Returns:
        The JSON-RPC response, or ``None`` when the message is a notification.
    """
    method = message.get("method")
    message_id = message.get("id")
    if method == "notifications/initialized" or message_id is None:
        return None
    if method == "initialize":
        return _result(
            message_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": "1.0.0"},
            },
        )
    if method == "tools/list":
        return _result(message_id, {"tools": list_tools()})
    if method == "tools/call":
        params = message.get("params") or {}
        try:
            payload = call_tool(str(params.get("name") or ""), params.get("arguments") or {})
        except TOOL_ERRORS as exc:
            return _result(
                message_id,
                {"content": [{"type": "text", "text": str(exc)}], "isError": True},
            )
        return _result(
            message_id,
            {"content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]},
        )
    if method == "ping":
        return _result(message_id, {})
    return {
        "jsonrpc": "2.0",
        "id": message_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio() -> None:
    """Read Content-Length framed JSON-RPC from stdin and write responses to stdout."""
    while True:
        message = _read_message(sys.stdin.buffer)
        if message is None:
            return
        response = handle_rpc(message)
        if response is not None:
            _write_message(sys.stdout.buffer, response)


def _result(message_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": message_id, "result": result}


def _read_message(buffer) -> dict[str, Any] | None:
    headers: dict[str, str] = {}
    while True:
        line = buffer.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        decoded = line.decode("utf-8")
        if ":" not in decoded:
            continue
        key, value = decoded.split(":", 1)
        headers[key.strip().lower()] = value.strip()
    length = int(headers.get("content-length") or "0")
    body = buffer.read(length)
    if not body:
        return None
    return json.loads(body.decode("utf-8"))


def _write_message(buffer, message: dict[str, Any]) -> None:
    body = json.dumps(message, ensure_ascii=False).encode("utf-8")
    buffer.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
    buffer.flush()


if __name__ == "__main__":
    serve_stdio()
