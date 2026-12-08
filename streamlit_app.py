import json
import ssl
import time
import urllib.request
import streamlit as st
from web_lobby.bin_store import MAPS_META, TEAM_BADGES

st.set_page_config(
    page_title="Heroes of the Nexus — WAN Lobby Server",
    page_icon="⚔️",
    layout="wide",
)

# Point both streamlit_app.py and network/https_probe.py to your cloud REST endpoint
CLOUD_STORE_URL = st.secrets.get("CLOUD_STORE_URL", "https://npoint.io")


def _http_json(method="GET", payload=None):
    ctx = ssl._create_unverified_context()
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"User-Agent": "HOTN-Streamlit/1.0", "Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(CLOUD_STORE_URL, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=5.0, context=ctx) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def fetch_rooms():
    try:
        db = _http_json("GET")
        rooms = db.get("rooms", {}) if isinstance(db, dict) else {}
        now = time.time()
        return {
            rid: r for rid, r in rooms.items()
            if now - r.get("updated_at", 0) <= (600 if r.get("started") else 60)
        }
    except Exception:
        return {}


def push_rooms(rooms):
    try:
        _http_json("POST", {"rooms": rooms})
    except Exception as exc:
        st.error(f"Cloud sync error: {exc}")


rooms = fetch_rooms()
total_players = sum(len(r.get("ready", {})) + r.get("spectators", 0) for r in rooms.values())

st.title("⚔️ HEROES OF THE NEXUS — WAN LOBBY SERVER")
st.caption("Cloud Matchmaking Dashboard • `https://streamlit.app`")

m1, m2, m3, m4 = st.columns([1, 1, 1, 1.2])
m1.metric("Server Status", "🟢 ONLINE")
m2.metric("Active WAN Rooms", len(rooms))
m3.metric("Connected Heroes", total_players)
auto_refresh = m4.toggle("🔄 Auto-Refresh (3s)", value=True)

st.divider()

if not rooms:
    st.info("No active WAN rooms right now. Open the game and click **WAN ONLINE LOBBY → + CREATE**!")
else:
    for rid, r in rooms.items():
        map_label, _ = MAPS_META.get(r.get("map_key", "crossroads"), ("Battleground", 2))
        status = "🔥 IN BATTLE" if r.get("started") else "⏳ STAGING LOBBY"
        with st.container(border=True):
            st.markdown(f"### `[{rid}]` {r.get('name', 'Nexus Match')} — **{map_label}** • {status}")
            factions = "  |  ".join(
                f"{TEAM_BADGES.get(t, t.upper())}: {'✅ READY' if ok else '⌛ WAITING'}"
                for t, ok in r.get("ready", {}).items()
            )
            st.markdown(f"{factions}  •  👁️ Spectators: **{r.get('spectators', 0)}**")

if auto_refresh:
    time.sleep(3.0)
    st.rerun()
