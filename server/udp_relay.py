import json
import socket
import threading
import time


class UDPRelayServer:
    """Forwards real-time combat snapshots & client commands between room members over UDP."""

    def __init__(self, room_manager, host="0.0.0.0", port=5555):
        self.room_manager = room_manager
        self.host = host
        self.port = port
        self.sock = None
        self.running = False
        # room_id -> {addr: {"team": str, "last_seen": float}}
        self.peers = {}
        self._lock = threading.Lock()

    def start(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((self.host, self.port))
        self.sock.settimeout(0.5)
        self.running = True
        threading.Thread(target=self._serve_loop, daemon=True).start()

    def _prune_peers(self):
        now = time.time()
        with self._lock:
            for rid in list(self.peers.keys()):
                members = self.peers[rid]
                stale = [addr for addr, info in members.items() if now - info["last_seen"] > 30.0]
                for addr in stale:
                    del members[addr]
                if not members:
                    del self.peers[rid]

    def _serve_loop(self):
        last_prune = time.time()
        while self.running and self.sock:
            if time.time() - last_prune > 10.0:
                self._prune_peers()
                last_prune = time.time()

            try:
                raw, addr = self.sock.recvfrom(32768)
                msg = json.loads(raw.decode("utf-8"))
            except socket.timeout:
                continue
            except Exception:
                continue

            rid = (msg.get("room_id") or "").strip().upper()
            if not rid:
                continue

            team = (msg.get("team") or "blue").strip().lower()
            with self._lock:
                members = self.peers.setdefault(rid, {})
                members[addr] = {"team": team, "last_seen": time.time()}
                targets = [peer_addr for peer_addr in members.keys() if peer_addr != addr]

            if msg.get("type") == "register":
                try:
                    ack = json.dumps({"type": "registered", "room_id": rid, "team": team}).encode("utf-8")
                    self.sock.sendto(ack, addr)
                except Exception:
                    pass
                continue

            for target_addr in targets:
                try:
                    self.sock.sendto(raw, target_addr)
                except Exception:
                    pass

    def stop(self):
        self.running = False
        if self.sock:
            try:
                self.sock.close()
            except Exception:
                pass
            self.sock = None
