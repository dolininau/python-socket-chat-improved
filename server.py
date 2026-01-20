import socket
import threading
from dataclasses import dataclass
from collections import defaultdict, deque
from typing import Dict, Set, Deque, Any

from protocol import encode_message, decode_message, validate_message, make_system, make_error, now_ts

HOST = "127.0.0.1"
PORT = 5050
HISTORY_SIZE = 20

@dataclass
class Client:
    sock: socket.socket
    file_r: Any
    file_w: Any
    user: str
    room: str

clients_by_user: Dict[str, Client] = {}
rooms: Dict[str, Set[str]] = defaultdict(set)
history_by_room: Dict[str, Deque[dict]] = defaultdict(lambda: deque(maxlen=HISTORY_SIZE))
lock = threading.Lock()

def safe_send(client: Client, msg: dict) -> None:
    try:
        client.file_w.write(encode_message(msg))
        client.file_w.flush()
    except OSError:
        pass

def broadcast(room: str, msg: dict, exclude_user: str | None = None) -> None:
    with lock:
        users = list(rooms.get(room, set()))
        targets = [clients_by_user[u] for u in users if u in clients_by_user and u != exclude_user]

    for c in targets:
        safe_send(c, msg)

def remove_client(user: str) -> None:
    with lock:
        client = clients_by_user.pop(user, None)
        if not client:
            return
        room = client.room
        if user in rooms.get(room, set()):
            rooms[room].remove(user)

    try:
        client.file_r.close()
    except Exception:
        pass
    try:
        client.file_w.close()
    except Exception:
        pass
    try:
        client.sock.close()
    except Exception:
        pass

    broadcast(room, make_system(f"👋 {user} вышел(ла) из чата.", room=room))

def handle_client(conn: socket.socket, addr) -> None:
    file_r = conn.makefile("rb")
    file_w = conn.makefile("wb")

    user = None
    room = "lobby"

    try:
        line = file_r.readline()
        if not line:
            return
        msg = decode_message(line)
        validate_message(msg)
        if msg["type"] != "join":
            file_w.write(encode_message(make_error("First message must be 'join'")))
            file_w.flush()
            return

        user = msg["user"].strip()
        room = msg.get("room", "lobby").strip()

        with lock:
            if user in clients_by_user:
                file_w.write(encode_message(make_error("Username already taken")))
                file_w.flush()
                return

            client = Client(sock=conn, file_r=file_r, file_w=file_w, user=user, room=room)
            clients_by_user[user] = client
            rooms[room].add(user)

        safe_send(client, make_system(f"✅ Добро пожаловать, {user}! Команды: /help", room=room))

        with lock:
            hist = list(history_by_room[room])
        safe_send(client, {"type": "history", "room": room, "items": hist, "ts": now_ts()})

        broadcast(room, make_system(f"🟢 {user} подключился(лась).", room=room), exclude_user=user)

        while True:
            line = file_r.readline()
            if not line:
                break

            try:
                msg = decode_message(line)
                validate_message(msg)
            except Exception as e:
                safe_send(client, make_error(f"Bad message: {e}"))
                continue

            mtype = msg["type"]

            if mtype == "chat":
                text = msg["text"].strip()
                room = msg["room"].strip()

                with lock:
                    current_room = clients_by_user.get(user).room if user in clients_by_user else room
                if room != current_room:
                    safe_send(client, make_error("You can only send messages to your current room."))
                    continue

                out = {"type": "chat", "user": user, "text": text, "room": room, "ts": now_ts()}
                with lock:
                    history_by_room[room].append(out)

                broadcast(room, out)

            elif mtype == "command":
                name = msg["name"].strip().lower()

                if name == "users":
                    with lock:
                        current_room = clients_by_user[user].room
                        user_list = sorted(list(rooms.get(current_room, set())))
                    safe_send(client, {"type": "users", "room": current_room, "items": user_list, "ts": now_ts()})

                elif name == "room":
                    new_room = str(msg.get("room", "")).strip()
                    if not new_room:
                        safe_send(client, make_error("Usage: /room <name>"))
                        continue

                    with lock:
                        old_room = clients_by_user[user].room
                        if user in rooms.get(old_room, set()):
                            rooms[old_room].remove(user)
                        rooms[new_room].add(user)
                        clients_by_user[user].room = new_room

                        hist = list(history_by_room[new_room])

                    broadcast(old_room, make_system(f"🔵 {user} перешел(ла) в комнату '{new_room}'.", room=old_room))
                    safe_send(client, {"type": "room_changed", "from": old_room, "to": new_room, "ts": now_ts()})
                    safe_send(client, {"type": "history", "room": new_room, "items": hist, "ts": now_ts()})
                    broadcast(new_room, make_system(f"🟢 {user} вошел(ла) в комнату '{new_room}'.", room=new_room), exclude_user=user)

                elif name == "help":
                    safe_send(client, make_system(
                        "Команды:\n"
                        "  /help  - помощь\n"
                        "  /users - кто в текущей комнате\n"
                        "  /room <name> - перейти/создать комнату\n"
                        "  /quit  - выйти\n",
                        room=clients_by_user[user].room
                    ))
                else:
                    safe_send(client, make_error(f"Неизвестная команда: {name}"))

            elif mtype == "leave":
                break

            else:
                safe_send(client, make_error(f"Unsupported message type on server: {mtype}"))

    except Exception:
        pass
    finally:
        if user:
            remove_client(user)
        else:
            try:
                file_r.close()
            except Exception:
                pass
            try:
                file_w.close()
            except Exception:
                pass
            try:
                conn.close()
            except Exception:
                pass

def start_server() -> None:
    print(f"Запускаю сервер {HOST}:{PORT}")
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, PORT))
        s.listen()
        print("Сервер запущен...")

        while True:
            conn, addr = s.accept()
            t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            t.start()

if __name__ == "__main__":
    start_server()
