import socket
import threading
from typing import Any

from protocol import encode_message, decode_message, make_error

HOST = "127.0.0.1"
PORT = 5050

def print_history(items: list[dict], room: str) -> None:
    print(f"\n--- История комнаты '{room}' (последние {len(items)}) ---")
    for m in items:
        if m.get("type") == "chat":
            print(f"[{m.get('room')}] {m.get('user')}: {m.get('text')}")
    print("--- конец истории ---\n")

def receiver_loop(file_r: Any) -> None:
    while True:
        line = file_r.readline()
        if not line:
            print("\n[!] Соединение закрыто сервером.")
            break
        try:
            msg = decode_message(line)
        except Exception as e:
            print(f"[!] Ошибка чтения сообщения: {e}")
            continue

        t = msg.get("type")
        if t == "chat":
            print(f"[{msg.get('room')}] {msg.get('user')}: {msg.get('text')}")
        elif t == "system":
            room = msg.get("room", "")
            prefix = f"[{room}] " if room else ""
            print(f"{prefix}{msg.get('text')}")
        elif t == "error":
            print(f"[ERROR] {msg.get('text')}")
        elif t == "history":
            print_history(msg.get("items", []), msg.get("room", ""))
        elif t == "users":
            room = msg.get("room", "")
            users = msg.get("items", [])
            print(f"[{room}] Сейчас в комнате: {', '.join(users) if users else '(пусто)'}")
        elif t == "room_changed":
            print(f"Перешли из '{msg.get('from')}' в '{msg.get('to')}'.")
        else:
            print(f"[?] {msg}")

def start_client() -> None:
    user = input("Введите ник: ").strip()
    if not user:
        print("Ник не может быть пустым.")
        return

    room = input("Комната (Enter = lobby): ").strip() or "lobby"

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))

        file_r = s.makefile("rb")
        file_w = s.makefile("wb")

        file_w.write(encode_message({"type": "join", "user": user, "room": room}))
        file_w.flush()

        t = threading.Thread(target=receiver_loop, args=(file_r,), daemon=True)
        t.start()

        try:
            while True:
                text = input()
                if not text:
                    continue

                if text.startswith("/"):
                    parts = text.strip().split()
                    cmd = parts[0].lower()

                    if cmd == "/quit":
                        file_w.write(encode_message({"type": "leave"}))
                        file_w.flush()
                        break

                    if cmd == "/help":
                        file_w.write(encode_message({"type": "command", "name": "help"}))
                        file_w.flush()
                        continue

                    if cmd == "/users":
                        file_w.write(encode_message({"type": "command", "name": "users"}))
                        file_w.flush()
                        continue

                    if cmd == "/room":
                        if len(parts) < 2:
                            print("[ERROR] Usage: /room <name>")
                            continue
                        new_room = parts[1]
                        file_w.write(encode_message({"type": "command", "name": "room", "room": new_room}))
                        file_w.flush()
                        continue

                    print("[ERROR] Неизвестная команда. /help")
                    continue

                file_w.write(encode_message({"type": "chat", "user": user, "text": text, "room": room}))
                file_w.flush()

        except (KeyboardInterrupt, EOFError):
            try:
                file_w.write(encode_message({"type": "leave"}))
                file_w.flush()
            except Exception:
                pass
        finally:
            try:
                file_r.close()
            except Exception:
                pass
            try:
                file_w.close()
            except Exception:
                pass

if __name__ == "__main__":
    start_client()
