import random
import string
import time
import streamlit as st

st.set_page_config(
    page_title="Heroes of the Nexus — Online Lobby",
    page_icon="⚔️",
    layout="wide",
)

TEAM_SLOTS = ["blue", "red", "gold", "emerald", "violet", "silver"]
MAPS_LIST = {
    "crossroads": ("Nexus Crossroads (2P)", 2),
    "ashfall": ("Ashfall Caldera (2P)", 2),
    "titans_reach": ("Titan's Reach (2P Grand)", 2),
    "triforce": ("Triforce Citadel (3P Triangle)", 3),
    "spiderweb": ("Arachnid Nexus (6P Web)", 6),
    "gauntlet": ("The Gauntlet (3P Two-Front)", 3),
}
ROOM_TTL_SECONDS = 900


@st.cache_resource
def get_server_store():
    return {"rooms": {}}


def _prune_stale_rooms(rooms):
    now = time.time()
    for rid in [k for k, v in rooms.items() if now - v["updated_at"] > ROOM_TTL_SECONDS]:
        del rooms[rid]


def _generate_room_id(rooms):
    while True:
        rid = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
        if rid not in rooms:
            return rid


store = get_server_store()
rooms = store["rooms"]
_prune_stale_rooms(rooms)

st.title("⚔️ HEROES OF THE NEXUS — ONLINE LOBBY")
st.caption("Live Multiplayer Matchmaking & Staging Server • `https://hotnv1.streamlit.app/`")

# --- Create a New Match Room ---
with st.expander("➕ CREATE NEW MATCH ROOM", expanded=True):
    c1, c2, c3 = st.columns([2, 2, 1])
    room_title = c1.text_input("Room Name", value="Nexus Skirmish")
    map_choice = c2.selectbox(
        "Battleground Map",
        options=list(MAPS_LIST.keys()),
        format_func=lambda k: MAPS_LIST[k][0],
    )
    host_ip = c3.text_input("Host IP / Relay", value="hotnv1.streamlit.app")

    if st.button("🚀 Create Room", type="primary"):
        rid = _generate_room_id(rooms)
        _, max_p = MAPS_LIST[map_choice]
        rooms[rid] = {
            "id": rid,
            "name": (room_title or f"Room {rid}")[:36],
            "map_key": map_choice,
            "host_ip": host_ip.strip(),
            "max_players": max_p,
            "ready": {"blue": False},
            "chat": [{"team": "blue", "text": f"Room {rid} created!"}],
            "started": False,
            "updated_at": time.time(),
        }
        st.session_state["active_room"] = rid
        st.session_state["my_team"] = "blue"
        st.rerun()

st.divider()

# --- Active Rooms Browser ---
col_hdr, col_ref = st.columns([4, 1])
col_hdr.subheader(f"🌐 Active Match Rooms ({len(rooms)})")
if col_ref.button("🔄 Refresh"):
    st.rerun()

if not rooms:
    st.info("No active match rooms yet. Click **🚀 Create Room** above to host one!")
else:
    for rid, r in list(rooms.items()):
        r["updated_at"] = time.time()
        map_label, _ = MAPS_LIST.get(r["map_key"], (r["map_key"], 2))
        status_txt = "🔥 IN BATTLE" if r["started"] else "⏳ WAITING FOR PLAYERS"

        with st.container(border=True):
            top_l, top_r = st.columns([3, 1])
            top_l.markdown(f"### `[{rid}]` {r['name']} — **{map_label}**")
            top_l.caption(f"Players: **{len(r['ready'])}/{r['max_players']}** • Host: `{r['host_ip']}` • {status_txt}")

            in_this_room = st.session_state.get("active_room") == rid
            if not in_this_room and len(r["ready"]) < r["max_players"] and not r["started"]:
                if top_r.button(f"⚔️ Join [{rid}]", key=f"join_{rid}"):
                    slot = next((t for t in TEAM_SLOTS if t not in r["ready"]), None)
                    if slot:
                        r["ready"][slot] = False
                        r["chat"].append({"team": slot, "text": f"{slot.upper()} joined the lobby."})
                        st.session_state["active_room"] = rid
                        st.session_state["my_team"] = slot
                        st.rerun()

            # Faction Slots & Ready Check
            slot_cols = st.columns(max(1, len(r["ready"])))
            for idx, (t_name, is_ready) in enumerate(r["ready"].items()):
                slot_cols[idx].markdown(f"**{t_name.upper()}**: {'✅ READY' if is_ready else '⌛ NOT READY'}")

            # Staging Controls if joined
            if in_this_room:
                my_t = st.session_state.get("my_team", "blue")
                b1, b2, b3 = st.columns(3)
                if b1.button("✅ Toggle Ready", key=f"rdy_{rid}"):
                    r["ready"][my_t] = not r["ready"].get(my_t, False)
                    st.rerun()
                if my_t == "blue" and b2.button("🔥 Start Battle", key=f"start_{rid}"):
                    r["started"] = True
                    st.rerun()
                if b3.button("🚪 Leave Room", key=f"leave_{rid}"):
                    r["ready"].pop(my_t, None)
                    if not r["ready"]:
                        del rooms[rid]
                    st.session_state.pop("active_room", None)
                    st.rerun()

                chat_msg = st.text_input("Lobby Chat", key=f"chat_in_{rid}", placeholder="Say hello to your lobby...")
                if st.button("Send", key=f"send_{rid}") and chat_msg.strip():
                    r["chat"].append({"team": my_t, "text": chat_msg.strip()[:60]})
                    r["chat"] = r["chat"][-14:]
                    st.rerun()

            if r["chat"]:
                for c in r["chat"][-5:]:
                    st.text(f"[{c['team'].upper()}]: {c['text']}")
