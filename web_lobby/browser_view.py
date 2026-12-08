import streamlit as st
from web_lobby.bin_store import MAPS_META, create_match_room, join_match_room


def render_create_and_browse(active_rid, rooms):
    with st.expander("➕ CREATE NEW MATCH ROOM", expanded=not bool(active_rid)):
        with st.form("create_room_form"):
            c1, c2, c3 = st.columns([2, 2, 1.5])
            room_name = c1.text_input("Room Name", value="Nexus Skirmish")
            map_key = c2.selectbox(
                "Battleground Map",
                options=list(MAPS_META.keys()),
                format_func=lambda k: MAPS_META[k][0],
            )
            host_addr = c3.text_input("Host LAN / WAN IP", placeholder="e.g. 192.168.1.42")
            if st.form_submit_button("🚀 Create Match Room", type="primary"):
                rid = create_match_room(room_name, map_key, host_addr)
                st.session_state["active_room_id"] = rid
                st.session_state["my_team"] = "blue"
                st.rerun()

    st.subheader("🌐 Public Match Browser")
    if not rooms:
        st.info("No active lobbies right now. Create one here or click **ONLINE LOBBY -> + CREATE** in-game!")
        return

    for rid, r in rooms.items():
        map_label, _ = MAPS_META.get(r["map_key"], (r["map_key"], 2))
        host_ip = r.get("host_ip", "Direct WAN/LAN")
        specs = r.get("spectators", 0)
        started = r.get("started", False)

        with st.container(border=True):
            left, col_join, col_spec = st.columns([3.5, 1, 1])
            left.markdown(f"### `[{rid}]` {r['name']} {'🔥 LIVE' if started else ''}")
            left.caption(
                f"Map: **{map_label}**  •  Players: **{len(r['ready'])}/{r['max_players']}**  •  "
                f"Spectators: **{specs}**  •  Host IP: `{host_ip}`"
            )
            already_in = active_rid == rid
            full = len(r["ready"]) >= r["max_players"] or started

            if col_join.button(
                "IN LOBBY" if already_in else ("IN GAME" if started else ("FULL" if full else f"⚔️ JOIN")),
                key=f"join_btn_{rid}",
                disabled=already_in or full,
                use_container_width=True,
            ):
                slot = join_match_room(rid, role="player")
                if slot:
                    st.session_state["active_room_id"] = rid
                    st.session_state["my_team"] = slot
                    st.rerun()

            if col_spec.button(
                "👁️ SPECTATE",
                key=f"spec_btn_{rid}",
                disabled=already_in,
                use_container_width=True,
            ):
                slot = join_match_room(rid, role="spectator")
                if slot:
                    st.session_state["active_room_id"] = rid
                    st.session_state["my_team"] = "spectator"
                    st.rerun()
