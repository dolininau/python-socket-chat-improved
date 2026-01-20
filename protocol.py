import json
import time
from typing import Any, Dict

ALLOWED_TYPES = {
    "join", "leave", "chat", "system", "error", "history", "command", "users", "room_changed"
}

def now_ts() -> float:
    return time.time()

def encode_message(msg: Dict[str, Any]) -> bytes:
    data = json.dumps(msg, ensure_ascii=False, separators=(",", ":"))
    return (data + "\n").encode("utf-8")

def decode_message(line: bytes) -> Dict[str, Any]:
    text = line.decode("utf-8").strip()
    if not text:
        raise ValueError("empty message")
    msg = json.loads(text)
    if not isinstance(msg, dict):
        raise ValueError("message must be a JSON object")
    return msg

def validate_message(msg: Dict[str, Any]) -> None:
    mtype = msg.get("type")
    if mtype not in ALLOWED_TYPES:
        raise ValueError(f"invalid type: {mtype}")

    if "ts" in msg and not isinstance(msg["ts"], (int, float)):
        raise ValueError("ts must be number")

    if mtype in {"join"}:
        if not isinstance(msg.get("user"), str) or not msg["user"].strip():
            raise ValueError("join.user must be non-empty string")
        room = msg.get("room", "lobby")
        if not isinstance(room, str) or not room.strip():
            raise ValueError("join.room must be non-empty string")

    if mtype in {"chat"}:
        if not isinstance(msg.get("user"), str) or not msg["user"].strip():
            raise ValueError("chat.user must be non-empty string")
        if not isinstance(msg.get("text"), str) or not msg["text"].strip():
            raise ValueError("chat.text must be non-empty string")
        if not isinstance(msg.get("room"), str) or not msg["room"].strip():
            raise ValueError("chat.room must be non-empty string")

    if mtype in {"command"}:
        if not isinstance(msg.get("name"), str) or not msg["name"].strip():
            raise ValueError("command.name must be non-empty string")

def make_system(text: str, room: str | None = None) -> Dict[str, Any]:
    msg: Dict[str, Any] = {"type": "system", "text": text, "ts": now_ts()}
    if room:
        msg["room"] = room
    return msg

def make_error(text: str) -> Dict[str, Any]:
    return {"type": "error", "text": text, "ts": now_ts()}
