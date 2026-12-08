import random
import string
import threading
import time

TEAM_SLOTS = ["blue", "red", "gold", "emerald", "violet", "silver"]
STAGING_TTL_SECONDS = 45    # Remove unstarted rooms if no poll heartbeat for 45s
MATCH_TTL_SECONDS = 600     # Remove started matches if inactive for 10m
CLIENT_TTL_SECONDS = 12.0   # Remove inactive client heartbeats after 12s


class RoomManager:
    def __init__(self):
        self._lock = threading.Lock()
        self.rooms = {}
        self.active_clients = {}

    def record_heartbeat(self, client_id):
        if not client_id:
            return
        with self._lock:
            self.active_clients[str(client_id)] = time.time()

    def get_connected_heroes_count(self):
        """Return exact count of live players, spectators, and active lobby clients."""
        self.prune_stale()
        now = time.time()
        with self._lock:
            stale_clients = [
                cid for cid, ts in self.active_clients.items()
                if now - ts > CLIENT_TTL_SECONDS
            ]
            for cid in stale_clients:
                del self.active_clients[cid]

            in_rooms = sum(len(r["ready"]) + r.get("spectators", 0) for r in self.rooms.values())
            return max(in_rooms, len(self.active_clients))

    def prune_stale(self):
        """Remove inactive staging lobbies and finished/abandoned matches."""
        now = time.time()
        with self._lock:
            expired = []
            for rid, r in self.rooms.items():
                ttl = MATCH_TTL_SECONDS if r.get("started") else STAGING_TTL_SECONDS
                if now - r["updated_at"] > ttl or not r.get("ready"):
                    expired.append(rid)
            for rid in expired:
                del self.rooms[rid]

    def _generate_id(self):
        while True:
            rid = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
            if rid not in self.rooms:
                return rid

    def list_rooms(self):
        self.prune_stale()
        with self._lock:
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "map_key": r["map_key"],
                    "players": len(r["ready"]),
                    "max_players": r["max_players"],
                    "spectators": r.get("spectators", 0),
                    "started": r["started"],
                }
                for r in self.rooms.values()
            ]

    def get_all_rooms_snapshot(self):
        self.prune_stale()
        with self._lock:
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "map_key": r["map_key"],
                    "players": len(r["ready"]),
                    "max_players": r["max_players"],
                    "spectators": r.get("spectators", 0),
                    "started": r["started"],
                    "ready": dict(r["ready"]),
                    "chat": list(r["chat"]),
                }
                for r in self.rooms.values()
            ]

    def create_room(self, name, map_key="crossroads", max_players=2):
        self.prune_stale()
        with self._lock:
            rid = self._generate_id()
            try:
                max_p = max(2, min(6, int(max_players)))
            except (TypeError, ValueError):
                max_p = 2

            self.rooms[rid] = {
                "id": rid,
                "name": (name or f"Nexus Room {rid}")[:36],
                "map_key": map_key or "crossroads",
                "max_players": max_p,
                "spectators": 0,
                "ready": {"blue": False},
                "chat": [{"team": "blue", "text": f"Room {rid} created!"}],
                "started": False,
                "updated_at": time.time(),
            }
            return {"ok": True, "room_id": rid, "team": "blue"}

    def join_room(self, room_id, role="player"):
        self.prune_stale()
        rid = (room_id or "").strip().upper()
        with self._lock:
            room = self.rooms.get(rid)
            if not room:
                return {"ok": False, "error": "Room not found"}

            room["updated_at"] = time.time()

            if role == "spectator":
                room["spectators"] = room.get("spectators", 0) + 1
                room["chat"].append({"team": "spectator", "text": "A Spectator joined the match."})
                room["chat"] = room["chat"][-14:]
                return {
                    "ok": True,
                    "room_id": rid,
                    "team": "spectator",
                    "map_key": room["map_key"],
                    "ready": dict(room["ready"]),
                    "chat": list(room["chat"]),
                    "spectators": room["spectators"],
                    "started": room["started"],
                }

            if room["started"]:
                return {"ok": False, "error": "Match already in progress"}
            if len(room["ready"]) >= room["max_players"]:
                return {"ok": False, "error": "Room is full"}

            slot = next((t for t in TEAM_SLOTS if t not in room["ready"]), None)
            if not slot:
                return {"ok": False, "error": "No slots available"}

            room["ready"][slot] = False
            room["chat"].append({"team": slot, "text": f"{slot.upper()} joined the lobby."})
            room["chat"] = room["chat"][-14:]
            return {
                "ok": True,
                "room_id": rid,
                "team": slot,
                "map_key": room["map_key"],
                "ready": dict(room["ready"]),
                "chat": list(room["chat"]),
                "spectators": room.get("spectators", 0),
                "started": room["started"],
            }

    def leave_room(self, room_id, team):
        rid = (room_id or "").strip().upper()
        t = (team or "").strip().lower()
        with self._lock:
            room = self.rooms.get(rid)
            if not room:
                return {"ok": True}
            if t == "spectator":
                room["spectators"] = max(0, room.get("spectators", 1) - 1)
            elif t == "blue" or t not in room["ready"]:
                del self.rooms[rid]
                return {"ok": True, "closed": True}
            else:
                room["ready"].pop(t, None)
                room["chat"].append({"team": t, "text": f"{t.upper()} left the lobby."})
                if not room["ready"]:
                    del self.rooms[rid]
                    return {"ok": True, "closed": True}
            room["updated_at"] = time.time()
            return {"ok": True}

    def set_ready(self, room_id, team, val):
        rid = (room_id or "").strip().upper()
        t = (team or "").strip().lower()
        with self._lock:
            room = self.rooms.get(rid)
            if not room:
                return {"ok": False, "error": "Room not found"}
            if t in room["ready"]:
                room["ready"][t] = str(val) in ("1", "true", "True")
            room["updated_at"] = time.time()
            return {"ok": True, "ready": dict(room["ready"])}

    def add_chat(self, room_id, team, text):
        rid = (room_id or "").strip().upper()
        t = (team or "blue").strip().lower()
        clean = (text or "").strip()[:60]
        with self._lock:
            room = self.rooms.get(rid)
            if not room:
                return {"ok": False, "error": "Room not found"}
            if clean:
                room["chat"].append({"team": t, "text": clean})
                room["chat"] = room["chat"][-14:]
            room["updated_at"] = time.time()
            return {"ok": True, "chat": list(room["chat"])}

    def start_match(self, room_id, map_key=None):
        rid = (room_id or "").strip().upper()
        with self._lock:
            room = self.rooms.get(rid)
            if not room:
                return {"ok": False, "error": "Room not found"}
            if map_key:
                room["map_key"] = map_key
            room["started"] = True
            room["updated_at"] = time.time()
            return {"ok": True, "started": True, "map_key": room["map_key"]}

    def poll_room(self, room_id):
        self.prune_stale()
        rid = (room_id or "").strip().upper()
        with self._lock:
            room = self.rooms.get(rid)
            if not room:
                return {"ok": False, "error": "Room not found"}
            room["updated_at"] = time.time()
            return {
                "ok": True,
                "room_id": rid,
                "map_key": room["map_key"],
                "ready": dict(room["ready"]),
                "chat": list(room["chat"]),
                "spectators": room.get("spectators", 0),
                "started": room["started"],
            }
