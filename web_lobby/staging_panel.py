import time
import streamlit as st
from web_lobby.cloud_store import MAPS_META, TEAM_BADGES, save_rooms


def render_staging_panel(rooms, active_rid, my_team):
    """Render the active Staging Room card for players and spectators."""
    room = rooms.get(active_rid)
    if not room:
        st.warning(f"Room `{active_rid}` expired or closed.")
        st.session_state.pop("active_room_id", None)
        st.session_state.pop("my_team", None)
        return

    map_label, _ = MAPS_META.get(room.get("map_key", "crossroads"), ("Battleground", 2))
    is_spec = (my_team == "spectator")

    with st.container(border=True):
        h_left, h_right = st.columns([3.5, 1])
        h_left.subheader(f"🛡️ STAGING ROOM `[{active_rid}]` — {map_label}")
        h_left.markdown(
            f"Your Role: **{TEAM_BADGES.get(my_team, my_team.upper())}**  •  "
            f"Spectators: **{room.get('spectators', 0)}**  •  "
            f"Status: **{'🔥 IN BATTLE' if room.get('started') else '⏳ WAITING FOR READY'}**"
        )
        if h_right.button("🚪 Leave Room", use_container_width=True):
            if is_spec:
                room["spectators"] = max(0, room.get("spectators", 1) - 1)
            elif my_team == "blue":
                rooms.pop(active_rid, None)
            else:
                room["ready"].pop(my_team, None)
                if not room["ready"]:
                    rooms.pop(active_rid, None)
            save_rooms(rooms)
            st.session_state.pop("active_room_id", None)
            st.session_state.pop("my_team", None)
            st.rerun()

        st.markdown("#### Faction Slots & Ready Check")
        ready_map = room.get("ready", {})
        slot_cols = st.columns(max(2, len(ready_map)))
        for idx, (t_name, is_ready) in enumerate(ready_map.items()):
            badge = TEAM_BADGES.get(t_name, t_name.upper())
            slot_cols[idx].info(f"{badge}\n\n{'✅ **READY**' if is_ready else '⌛ **WAITING**'}")

        if is_spec:
            st.info("👁️ **SPECTATING MATCH** (Waiting for Host start — join this room code in-game to watch live!)")
        else:
            c_rdy, c_start = st.columns(2)
            cur_ready = ready_map.get(my_team, False)
            if c_rdy.button(
                "❌ Cancel Ready" if cur_ready else "✅ Ready Up!",
                type="primary" if not cur_ready else "secondary",
                use_container_width=True,
            ):
                room["ready"][my_team] = not cur_ready
                room["updated_at"] = time.time()
                save_rooms(rooms)
                st.rerun()

            all_ready = bool(ready_map) and all(ready_map.values())
            if my_team == "blue":
                if c_start.button(
                    "🔥 START BATTLE!" if all_ready else "⏳ Waiting for All Ready...",
                    disabled=not all_ready,
                    type="primary",
                    use_container_width=True,
                ):
                    room["started"] = True
                    room["updated_at"] = time.time()
                    save_rooms(rooms)
                    st.rerun()
            elif room.get("started"):
                c_start.success(f"🔥 Host started! Join room `{active_rid}` in-game as **{my_team.upper()}**.")

        st.markdown("#### 💬 Lobby Chat")
        chat_box = st.container(height=150)
        for msg in room.get("chat", []):
            badge = TEAM_BADGES.get(msg.get("team", "blue"), msg.get("team", "blue").upper())
            chat_box.markdown(f"**{badge}**: {msg.get('text', '')}")

        with st.form(key=f"chat_form_{active_rid}", clear_on_submit=True):
            in_col, btn_col = st.columns([4, 1])
            chat_text = in_col.text_input("Message", label_visibility="collapsed", placeholder="Type a message...")
            if btn_col.form_submit_button("Send", use_container_width=True) and chat_text.strip():
                room.setdefault("chat", []).append({"team": my_team, "text": chat_text.strip()[:60]})
                room["chat"] = room["chat"][-14:]
                room["updated_at"] = time.time()
                save_rooms(rooms)
                st.rerun()

    st.divider()
