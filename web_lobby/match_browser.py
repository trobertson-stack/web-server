import streamlit as st
from web_lobby.cloud_store import MAPS_META, create_wan_room, join_wan_room


def render_match_browser(rooms, active_rid):
    """Render the Create WAN Room form and live Public Match Browser."""
    with st.expander("➕ CREATE NEW WAN MATCH ROOM", expanded=not bool(active_rid)):
        with st.form("create_room_form"):
            c1, c2 = st.columns([2, 2])
            room_name = c1.text_input("Room Name", value="Nexus WAN Skirmish")
            map_key = c2.selectbox(
                "Battleground Map",
                options=list(MAPS_META.keys()),
                index=1,
                format_func=lambda k: MAPS_META[k][0],
            )
            if st.form_submit_button("🚀 Create WAN Room", type="primary"):
                rid = create_wan_room(rooms, room_name, map_key)
                st.session_state["active_room_id"] = rid
                st.session_state["my_team"] = "blue"
                st.rerun()

    st.subheader("🌐 Public WAN Match Browser")
    if not rooms:
        st.info("No active WAN rooms right now. Create one here or click **WAN ONLINE LOBBY → + CREATE** in-game!")
        return

    for rid, r in list(rooms.items()):
        map_label, _ = MAPS_META.get(r.get("map_key", "crossroads"), ("Battleground", 2))
        started = r.get("started", False)
        full = len(r.get("ready", {})) >= r.get("max_players", 2) or started
        already_in = (active_rid == rid)

        with st.container(border=True):
            left, col_join, col_spec = st.columns([3.5, 1, 1])
            left.markdown(f"### `[{rid}]` {r.get('name', 'Nexus Room')} {'🔥 LIVE' if started else ''}")
            left.caption(
                f"Map: **{map_label}**  •  Players: **{len(r.get('ready', {}))}/{r.get('max_players', 2)}**  •  "
                f"Spectators: **{r.get('spectators', 0)}**"
            )

            if col_join.button(
                "IN LOBBY" if already_in else ("LIVE" if started else ("FULL" if full else "⚔️ JOIN")),
                key=f"join_{rid}",
                disabled=already_in or full,
                use_container_width=True,
            ):
                slot = join_wan_room(rooms, rid, role="player")
                if slot:
                    st.session_state["active_room_id"] = rid
                    st.session_state["my_team"] = slot
                    st.rerun()

            if col_spec.button(
                "👁️ SPECTATE",
                key=f"spec_{rid}",
                disabled=already_in,
                use_container_width=True,
            ):
                if join_wan_room(rooms, rid, role="spectator"):
                    st.session_state["active_room_id"] = rid
                    st.session_state["my_team"] = "spectator"
                    st.rerun()
