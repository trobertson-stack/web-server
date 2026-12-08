import json
import random
import ssl
import string
import time
import urllib.request
import streamlit as st

CLOUD_STORE_URL = st.secrets.get("CLOUD_STORE_URL", "https://npoint.io")
TEAM_SLOTS = ["blue", "red", "gold", "emerald", "violet", "silver"]

MAPS_META = {
    "tutorial": ("Proving Grounds (Solo Tutorial)", 2),
    "crossroads": ("Nexus Crossroads (2P)", 2),
    "ashfall": ("Ashfall Caldera (2P)", 2),
    "titans_reach": ("Titan's Reach (2P Grand)", 2),
    "triforce": ("Triforce Citadel (3P Triangle)", 3),
    "spiderweb": ("Arachnid Nexus (6P Web)", 6),
    "gauntlet": ("The Gauntlet (3P Two-Front)", 3),
}

TEAM_BADGES = {
    "blue": "🔵 BLUE",
    "red": "🔴 RED",
    "gold": "🟡 GOLD",
    "emerald": "🟢 EMERALD",
    "violet": "🟣 VIOLET",
    "silver": "⚪ SILVER",
    "spectator": "👁️ SPECTATOR",
}


def _http_json(method="GET", payload=None):
    ctx = ssl._create_unverified_context()
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"User-Agent": "Mozilla/5.0 HOTN-Streamlit/1.0", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(CLOUD_STORE_URL, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=6.0, context=ctx) as resp:
        raw = resp.read().decode("utf-8", errors="ignore").strip()
        return json.loads(raw) if raw else {}


def fetch_rooms():
    """Fetch and prune active WAN rooms from npoint.io."""
    try:
        db = _http_json("GET")
        rooms = db.get("rooms", {}) if isinstance(db, dict) else {}
        now = time.time()
        clean = {
            rid: r for rid, r in rooms.items()
            if now - r.get("updated_at", 0) <= (600 if r.get("started") else 60) and r.get("ready")
        }
        if len(clean) != len(rooms):
            save_rooms(clean)
        return clean
    except Exception:
        return {}


def save_rooms(rooms):
    try:
        _http_json("POST", {"rooms": rooms})
    except Exception as exc:
        st.error(f"Cloud sync error: {exc}")


def create_wan_room(rooms, room_name, map_key):
    while True:
        rid = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
        if rid not in rooms:
            break
    _, max_p = MAPS_META[map_key]
    rooms[rid] = {
        "id": rid,
        "name": (room_name or f"Nexus Room {rid}")[:36],
        "map_key": map_key,
        "max_players": max_p,
        "spectators": 0,
        "ready": {"blue": False},
        "chat": [{"team": "blue", "text": f"Room {rid} created!"}],
        "started": False,
        "snapshot": None,
        "cmds": [],
        "updated_at": time.time(),
    }
    save_rooms(rooms)
    return rid


def join_wan_room(rooms, rid, role="player"):
    r = rooms.get(rid)
    if not r:
        return None
    if role == "spectator":
        r["spectators"] = r.get("spectators", 0) + 1
        r.setdefault("chat", []).append({"team": "spectator", "text": "A Spectator joined the match."})
        r["updated_at"] = time.time()
        save_rooms(rooms)
        return "spectator"

    slot = next((t for t in TEAM_SLOTS if t not in r.get("ready", {})), None)
    if not slot:
        return None
    r["ready"][slot] = False
    r.setdefault("chat", []).append({"team": slot, "text": f"{slot.upper()} joined the lobby."})
    r["updated_at"] = time.time()
    save_rooms(rooms)
    return slot
