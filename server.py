import asyncio
import json
import os
import websockets

HISTORY_FILE = "history.jsonl"

clients = set()
presence = {}   # websocket -> that user's latest presence message (not saved)

def load_history():
    if not os.path.exists(HISTORY_FILE):
        return []
    ops = []
    with open(HISTORY_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ops.append(json.loads(line))
            except json.JSONDecodeError:
                print("skipping unreadable line in history file")
    return ops

history = load_history()
history_file = open(HISTORY_FILE, "a", encoding="utf-8")
print(f"loaded {len(history)} operations from {HISTORY_FILE}")

async def broadcast(message, sender=None):
    for client in list(clients):
        if client is not sender:
            try:
                await client.send(message)
            except websockets.ConnectionClosed:
                pass

async def handler(websocket):
    clients.add(websocket)
    print(f"client connected ({len(clients)} total)")

    await websocket.send(json.dumps({"type": "history", "ops": history}))
    for p in list(presence.values()):
        await websocket.send(json.dumps(p))

    try:
        async for message in websocket:
            msg = json.loads(message)
            if msg["type"] == "presence":
                presence[websocket] = msg
            else:
                history.append(msg)
                history_file.write(json.dumps(msg) + "\n")
                history_file.flush()   # push it to disk right away
                print("op:", msg["type"], msg["id"])
            await broadcast(message, sender=websocket)
    except websockets.ConnectionClosed:
        pass
    finally:
        clients.discard(websocket)
        gone = presence.pop(websocket, None)
        if gone:
            await broadcast(json.dumps({"type": "leave", "user": gone["user"]}))
        print(f"client disconnected ({len(clients)} total)")

async def main():
    async with websockets.serve(handler, "localhost", 8765):
        print("listening on ws://localhost:8765")
        await asyncio.Future()

asyncio.run(main())