import time
import streamlit as st
from web_lobby import fetch_rooms, render_staging_panel, render_match_browser

st.set_page_config(
    page_title="Heroes of the Nexus — WAN Lobby Server",
    page_icon="⚔️",
    layout="wide",
)

rooms = fetch_rooms()
total_heroes = sum(len(r.get("ready", {})) + r.get("spectators", 0) for r in rooms.values())

st.title("⚔️ HEROES OF THE NEXUS — WAN LOBBY SERVER")
st.caption("Cloud Matchmaking & Staging Dashboard • `https://streamlit.app`")

m1, m2, m3, m4 = st.columns([1, 1, 1, 1.2])
m1.metric("Server Status", "🟢 ONLINE")
m2.metric("Active WAN Rooms", len(rooms))
m3.metric("Connected Heroes", total_heroes)
auto_refresh = m4.toggle("🔄 Auto-Refresh (3s)", value=True)

st.divider()

active_rid = st.session_state.get("active_room_id")
my_team = st.session_state.get("my_team", "blue")

if active_rid:
    render_staging_panel(rooms, active_rid, my_team)

render_match_browser(rooms, active_rid)

if auto_refresh:
    time.sleep(3.0)
    st.rerun()
