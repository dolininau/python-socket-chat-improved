import pytest
from protocol import encode_message, decode_message, validate_message

def test_encode_decode_roundtrip():
    msg = {"type": "join", "user": "alice", "room": "lobby"}
    b = encode_message(msg)
    assert b.endswith(b"\n")
    decoded = decode_message(b)
    assert decoded["type"] == "join"
    assert decoded["user"] == "alice"

def test_validate_join_ok():
    validate_message({"type": "join", "user": "bob", "room": "x"})

def test_validate_join_bad_user():
    with pytest.raises(ValueError):
        validate_message({"type": "join", "user": "", "room": "lobby"})

def test_validate_chat_ok():
    validate_message({"type": "chat", "user": "u", "text": "hi", "room": "lobby"})

def test_validate_command_requires_name():
    with pytest.raises(ValueError):
        validate_message({"type": "command"})
