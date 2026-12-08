import streamlit as st
from web_lobby.bin_store import MAPS_META, TEAM_BADGES, update_room_action


def render_staging_room(active_rid, my_team, rooms):
    """Render the active Staging Room panel if the user is currently inside a lobby."""
    room = rooms.get(active_rid)
    if not room:
        st.warning(f"Room `{active_rid}` expired or was closed.")
        st.session_state.pop("active_room_id", None)
        st.session_state.pop("my_team", None)
        return

    map_label, _ = MAPS_META.get(room["map_key"], (room["map_key"], 2))
    host_ip = room.get("host_ip", "Direct WAN/LAN")

    with st.container(border=True):
        h_left, h_right = st.columns([3, 1])
        h_left.subheader(f"🛡️ STAGING ROOM `[{active_rid}]` — {map_label}")
        h_left.markdown(
            f"Your Faction: **{TEAM_BADGES.get(my_team, my_team.upper())}**  •  "
            f"Host Address: `{host_ip}`  •  "
            f"Status: **{'🔥 MATCH STARTED!' if room.get('started') else '⏳ WAITING FOR READY'}**"
        )
        if h_right.button("🚪 Leave Lobby", use_container_width=True):
            update_room_action(active_rid, my_team, "leave")
            st.session_state.pop("active_room_id", None)
            st.session_state.pop("my_team", None)
            st.rerun()

        st.markdown("#### Faction Slots & Ready Check")
        ready_map = room["ready"]
        slot_cols = st.columns(max(2, len(ready_map)))
        for idx, (t_name, is_ready) in enumerate(ready_map.items()):
            badge = TEAM_BADGES.get(t_name, t_name.upper())
            slot_cols[idx].info(f"{badge}\n\n{'✅ **READY**' if is_ready else '⌛ **WAITING**'}")

        c_rdy, c_start = st.columns(2)
        cur_ready = ready_map.get(my_team, False)
        if c_rdy.button(
            "❌ Cancel Ready" if cur_ready else "✅ Ready Up!",
            type="primary" if not cur_ready else "secondary",
            use_container_width=True,
        ):
            update_room_action(active_rid, my_team, "ready")
            st.rerun()

        all_ready = bool(ready_map) and all(ready_map.values())
        if my_team == "blue":
            if c_start.button(
                "🔥 START BATTLE!" if all_ready else "⏳ Waiting for All Ready...",
                disabled=not all_ready,
                type="primary",
                use_container_width=True,
            ):
                update_room_action(active_rid, my_team, "start")
                st.rerun()
        elif room.get("started"):
            c_start.success(f"🔥 Host started! Connect in-game to `{host_ip}` as **{my_team.upper()}**.")

        st.markdown("#### 💬 Lobby Chat")
        chat_box = st.container(height=150)
        for msg in room.get("chat", []):
            chat_box.markdown(f"**{TEAM_BADGES.get(msg['team'], msg['team'].upper())}**: {msg['text']}")

        with st.form(key=f"chat_form_{active_rid}", clear_on_submit=True):
            in_col, btn_col = st.columns([4, 1])
            chat_text = in_col.text_input("Message", label_visibility="collapsed", placeholder="Type a message...")
            if btn_col.form_submit_button("Send", use_container_width=True) and chat_text.strip():
                update_room_action(active_rid, my_team, "chat", value=chat_text)
                st.rerun()

    st.divider()
