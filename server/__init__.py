import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from server.room_manager import RoomManager
from server.udp_relay import UDPRelayServer


def _render_dashboard_html(rooms):
    cards = []
    for r in rooms:
        status = "IN BATTLE" if r["started"] else "WAITING FOR PLAYERS"
        factions = " | ".join(
            f"{t.upper()}: {'READY' if ok else 'WAITING'}"
            for t, ok in r["ready"].items()
        )
        cards.append(
            f"<div style='background:#182232;border:1px solid #3c5474;border-radius:10px;padding:14px;margin-bottom:12px'>"
            f"<div style='font-size:18px;font-weight:bold;color:#ffd23c'>[{r['id']}] {r['name']}</div>"
            f"<div style='color:#46d7ff;margin:4px 0'>Map: {r['map_key'].upper()} &bull; "
            f"Players: {r['players']}/{r['max_players']} &bull; {status}</div>"
            f"<div style='color:#d8e2f0;font-size:14px'>{factions}</div>"
            f"</div>"
        )
    body_html = "".join(cards) or "<p style='color:#9fb0c8'>No active match rooms right now. Create one in-game via <b>ONLINE LOBBY</b>!</p>"

    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta http-equiv='refresh' content='3'>"
        "<title>Heroes of the Nexus — Central Lobby Server</title></head>"
        "<body style='background:#0c111b;color:#f5f8ff;font-family:Arial,sans-serif;max-width:820px;margin:32px auto;padding:0 16px'>"
        "<h1 style='color:#46d7ff;margin-bottom:4px'>HEROES OF THE NEXUS — CENTRAL SERVER</h1>"
        "<p style='color:#ffd23c;margin-top:0'>Live Matchmaking Registry &amp; UDP Relay Status</p>"
        f"{body_html}</body></html>"
    )


def create_http_handler(room_manager):
    class NexusLobbyHandler(BaseHTTPRequestHandler):
        def _send_json(self, obj, code=200):
            raw = json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_html(self, html):
            raw = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            parsed = urlparse(self.path)
            qp = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            action = qp.get("api", "").strip().lower()

            if not action:
                self._send_html(_render_dashboard_html(room_manager.get_all_rooms_snapshot()))
                return

            if action == "rooms":
                self._send_json({"ok": True, "rooms": room_manager.list_rooms()})
            elif action == "create":
                res = room_manager.create_room(qp.get("name"), qp.get("map", "crossroads"), qp.get("max", 2))
                self._send_json(res)
            elif action == "join":
                res = room_manager.join_room(qp.get("room"))
                self._send_json(res, 200 if res.get("ok") else 400)
            elif action == "ready":
                res = room_manager.set_ready(qp.get("room"), qp.get("team"), qp.get("val", "0"))
                self._send_json(res, 200 if res.get("ok") else 404)
            elif action == "chat":
                res = room_manager.add_chat(qp.get("room"), qp.get("team"), qp.get("text"))
                self._send_json(res, 200 if res.get("ok") else 404)
            elif action == "start":
                res = room_manager.start_match(qp.get("room"), qp.get("map"))
                self._send_json(res, 200 if res.get("ok") else 404)
            elif action == "poll":
                res = room_manager.poll_room(qp.get("room"))
                self._send_json(res, 200 if res.get("ok") else 404)
            else:
                self._send_json({"ok": False, "error": f"Unknown api action: {action}"}, 400)

        def log_message(self, format, *args):
            pass

    return NexusLobbyHandler


def run_central_server(http_port=8080, udp_port=5555):
    rooms = RoomManager()
    udp = UDPRelayServer(rooms, port=udp_port)
    udp.start()

    httpd = ThreadingHTTPServer(("0.0.0.0", http_port), create_http_handler(rooms))
    print(f"[HOTN Server] HTTP Lobby & API listening on 0.0.0.0:{http_port}")
    print(f"[HOTN Server] UDP Match Relay listening on 0.0.0.0:{udp_port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[HOTN Server] Shutting down...")
    finally:
        udp.stop()
        httpd.server_close()


__all__ = ["RoomManager", "UDPRelayServer", "run_central_server"]
