import asyncio
import json
import os
import re
import socket
from urllib.parse import parse_qs, urlparse

import websockets
from websockets.datastructures import Headers
from websockets.http11 import Response

HOST = "0.0.0.0"   # listen on all network interfaces so a phone can connect
PORT = 8765
BASE = os.path.dirname(os.path.abspath(__file__))
ROOMS_DIR = os.path.join(BASE, "rooms")
os.makedirs(ROOMS_DIR, exist_ok=True)


def op_key(op):
    return f'{op["type"]}:{op["id"]["c"]}@{op["id"]["u"]}'


class Room:
    def __init__(self, name):
        self.name = name
        self.clients = set()
        self.presence = {}      # websocket -> latest presence message (not saved)
        self.history = []       # every document operation, in order
        self.seen = set()       # op keys, so duplicates are ignored
        path = os.path.join(ROOMS_DIR, name + ".jsonl")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        op = json.loads(line)
                        self.seen.add(op_key(op))
                        self.history.append(op)
                    except (ValueError, KeyError, TypeError):
                        print(f"[{name}] skipping unreadable line")
        self.file = open(path, "a", encoding="utf-8")
        print(f"[{name}] loaded {len(self.history)} operations")

    def record(self, op):
        """Store an operation. Returns False if it was a duplicate or invalid."""
        try:
            key = op_key(op)
        except (KeyError, TypeError):
            return False
        if key in self.seen:
            return False
        self.seen.add(key)
        self.history.append(op)
        self.file.write(json.dumps(op) + "\n")
        self.file.flush()
        print(f"[{self.name}] op: {op['type']} {op['id']}")
        return True


rooms = {}


def clean_room(raw):
    # letters, digits, - and _ only: the name becomes a file name
    return re.sub(r"[^a-zA-Z0-9_-]", "", raw or "")[:32] or "main"


def get_room(name):
    if name not in rooms:
        rooms[name] = Room(name)
    return rooms[name]


async def broadcast(room, message, sender=None):
    for client in list(room.clients):
        if client is not sender:
            try:
                await client.send(message)
            except websockets.ConnectionClosed:
                pass


async def handler(websocket):
    query = parse_qs(urlparse(websocket.request.path).query)
    room = get_room(clean_room(query.get("room", [""])[0]))
    room.clients.add(websocket)
    print(f"[{room.name}] client connected ({len(room.clients)} total)")

    # history first, then everyone's current cursor
    await websocket.send(json.dumps({"type": "history", "ops": room.history}))
    for p in list(room.presence.values()):
        await websocket.send(json.dumps(p))

    try:
        async for message in websocket:
            try:
                msg = json.loads(message)
                kind = msg["type"]
            except (ValueError, KeyError, TypeError):
                continue

            if kind == "ping":                      # heartbeat from the page
                await websocket.send(json.dumps({"type": "pong"}))
                continue

            if kind == "presence":
                room.presence[websocket] = msg
            elif kind in ("insert", "delete"):
                if not room.record(msg):
                    continue        # duplicate or invalid: don't re-broadcast
            else:
                continue
            await broadcast(room, message, sender=websocket)
    except websockets.ConnectionClosed:
        pass
    finally:
        room.clients.discard(websocket)
        gone = room.presence.pop(websocket, None)
        if gone:
            await broadcast(room, json.dumps({"type": "leave", "user": gone["user"]}))
        print(f"[{room.name}] client disconnected ({len(room.clients)} total)")


def http_response(status, reason, body, content_type):
    headers = Headers([
        ("Content-Type", content_type),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),      # always serve the latest index.html
    ])
    return Response(status, reason, headers, body)


async def process_request(connection, request):
    """Plain HTTP requests get index.html; WebSocket upgrades pass through."""
    if request.headers.get("Upgrade", "").lower() == "websocket":
        return None
    if urlparse(request.path).path in ("/", "/index.html"):
        try:
            with open(os.path.join(BASE, "index.html"), "rb") as f:
                return http_response(200, "OK", f.read(), "text/html; charset=utf-8")
        except OSError:
            pass
    return http_response(404, "Not Found", b"Not found\n", "text/plain")


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))   # no packet is actually sent
        return s.getsockname()[0]
    except OSError:
        return "YOUR-PC-IP"
    finally:
        s.close()


async def main():
    async with websockets.serve(handler, HOST, PORT, process_request=process_request):
        print(f"on this PC:    http://localhost:{PORT}/?room=main")
        print(f"on your phone: http://{local_ip()}:{PORT}/?room=main")
        await asyncio.Future()


asyncio.run(main())