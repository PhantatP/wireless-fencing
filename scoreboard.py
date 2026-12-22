# ═══════════════════════════════════════════════════════════════════
#  Sabre Fencing — Serial → WebSocket Bridge
#
#  Install dependencies once:
#    pip install pyserial websockets
#
#  Usage:
#    1. Plug ESP32 DevKit V1 into laptop via USB
#    2. Set SERIAL_PORT below (check Device Manager for COMx on Windows)
#    3. Run:  python scoreboard.py
#    4. Open  scoreboard.html  in browser on laptop
#    5. On phone: open  http://<shown IP>:8080/remote.html
# ═══════════════════════════════════════════════════════════════════

import asyncio
import threading
import socket
import http.server
import socketserver
import serial
import websockets

# ── Config ─────────────────────────────────────────────────────────
SERIAL_PORT = 'COM3'    # Windows: check Device Manager → Ports (COMx)
                        # Linux/Mac: '/dev/ttyUSB0' or '/dev/tty.usbserial-...'
BAUD_RATE   = 115200
WS_PORT     = 8765
HTTP_PORT   = 8080

# Serial messages forwarded to browser — anything else is ignored
SERIAL_MSGS = {'HIT:L', 'HIT:R', 'HIT:BOTH',
               'CONN:L:1', 'CONN:L:0', 'CONN:R:1', 'CONN:R:0'}

# ── Shared state ────────────────────────────────────────────────────
clients: set         = set()
queue:   asyncio.Queue = None   # created inside the event loop


# ── Local IP helper ─────────────────────────────────────────────────
def get_local_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'


# ── HTTP server (serves remote.html and scoreboard.html) ────────────
def http_server_thread() -> None:
    handler = http.server.SimpleHTTPRequestHandler
    handler.log_message = lambda *a: None   # suppress request logs
    with socketserver.TCPServer(('', HTTP_PORT), handler) as httpd:
        httpd.serve_forever()


# ── Serial reader (runs in background thread) ───────────────────────
def serial_thread(loop: asyncio.AbstractEventLoop) -> None:
    while True:
        try:
            print(f"Opening serial port {SERIAL_PORT} ...")
            with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1) as ser:
                print("Serial open — scoring box connected")
                while True:
                    raw = ser.readline()
                    if not raw:
                        continue
                    line = raw.decode('utf-8', errors='ignore').strip()
                    if line in SERIAL_MSGS:
                        print(f"  ← {line}")
                        asyncio.run_coroutine_threadsafe(queue.put(line), loop)
        except serial.SerialException as e:
            print(f"Serial error: {e}  — retrying in 3s")
            import time; time.sleep(3)


# ── WebSocket broadcaster (serial events → all clients) ─────────────
async def broadcaster() -> None:
    while True:
        msg = await queue.get()
        if clients:
            await asyncio.gather(
                *[c.send(msg) for c in clients],
                return_exceptions=True
            )


# ── WebSocket connection handler ─────────────────────────────────────
# Each client (scoreboard or phone remote) can also SEND messages.
# Anything received from one client is rebroadcast to all others.
# This is how phone remote commands reach the scoreboard.
async def ws_handler(ws) -> None:
    clients.add(ws)
    print(f"Client connected  ({len(clients)} total)")
    try:
        async for msg in ws:
            others = clients - {ws}
            if others:
                await asyncio.gather(
                    *[c.send(msg) for c in others],
                    return_exceptions=True
                )
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        clients.discard(ws)
        print(f"Client disconnected  ({len(clients)} total)")


# ── Main ─────────────────────────────────────────────────────────────
async def main() -> None:
    global queue
    queue    = asyncio.Queue()
    local_ip = get_local_ip()

    loop = asyncio.get_running_loop()

    # Serial reader thread
    t_serial = threading.Thread(target=serial_thread, args=(loop,), daemon=True)
    t_serial.start()

    # HTTP server thread (serves remote.html to phone)
    t_http = threading.Thread(target=http_server_thread, daemon=True)
    t_http.start()

    asyncio.create_task(broadcaster())

    async with websockets.serve(ws_handler, '0.0.0.0', WS_PORT):
        print()
        print("════════════════════════════════════════")
        print(f"  Scoreboard : open scoreboard.html in browser")
        print(f"  Phone remote : http://{local_ip}:{HTTP_PORT}/remote.html")
        print(f"  WebSocket    : ws://{local_ip}:{WS_PORT}")
        print("════════════════════════════════════════")
        print()
        await asyncio.Future()   # run forever


if __name__ == '__main__':
    asyncio.run(main())
