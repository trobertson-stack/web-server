import streamlit as st
from server.room_manager import RoomManager

MAPS_META = {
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


@st.cache_resource
def get_room_manager():
    return RoomManager()


def load_rooms():
    rm = get_room_manager()
    return {r["id"]: r for r in rm.get_all_rooms_snapshot()}


def create_match_room(name, map_key, host_ip):
    rm = get_room_manager()
    _, max_p = MAPS_META.get(map_key, ("Nexus Crossroads (2P)", 2))
    res = rm.create_room(name, map_key=map_key, max_players=max_p)
    rid = res.get("room_id")
    if rid and host_ip:
        with rm._lock:
            if rid in rm.rooms:
                rm.rooms[rid]["host_ip"] = host_ip.strip()
    return rid


def join_match_room(rid, role="player"):
    rm = get_room_manager()
    res = rm.join_room(rid, role=role)
    return res.get("team") if res.get("ok") else None


def update_room_action(rid, team, action, value=None):
    rm = get_room_manager()
    if action == "ready" and team != "spectator":
        poll = rm.poll_room(rid)
        cur = poll.get("ready", {}).get(team, False)
        rm.set_ready(rid, team, not cur)
    elif action == "start":
        rm.start_match(rid)
    elif action == "chat" and value:
        rm.add_chat(rid, team, value)
    elif action == "leave":
        with rm._lock:
            room = rm.rooms.get(rid)
            if room:
                if team == "spectator":
                    room["spectators"] = max(0, room.get("spectators", 1) - 1)
                else:
                    room["ready"].pop(team, None)
                if not room["ready"]:
                    del rm.rooms[rid]
