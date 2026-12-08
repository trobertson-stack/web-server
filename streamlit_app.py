import json
import ssl
import time
import urllib.request
import streamlit as st

st.set_page_config(
    page_title="Heroes of the Nexus — Live WAN Match List",
    page_icon="⚔️",
    layout="wide",
)

MAPS_META = {
    "tutorial": "Proving Grounds (Solo Tutorial)",
    "crossroads": "Nexus Crossroads (2P)",
    "ashfall": "Ashfall Caldera (2P)",
    "titans_reach": "Titan's Reach (2P Grand)",
    "triforce": "Triforce Citadel (3P Triangle)",
    "spiderweb": "Arachnid Nexus (6P Web)",
    "gauntlet": "The Gauntlet (3P Two-Front)",
}

TEAM_BADGES = {
    "blue": "🔵 BLUE",
    "red": "🔴 RED",
    "gold": "🟡 GOLD",
    "emerald": "🟢 EMERALD",
    "violet": "🟣 VIOLET",
    "silver": "⚪ SILVER",
}

st.title("⚔️ HEROES OF THE NEXUS — LIVE WAN MATCHES")
st.caption("Connected to Cloudflare Relay Tunnel • `https://hotnv1.streamlit.app/`")

default_relay = st.secrets.get("RELAY_URL", "http://127.0.0.1:8080")
relay_url = st.text_input(
    "Cloudflare / Relay Server URL",
    value=st.session_state.get("relay_url", default_relay),
    placeholder="https://trycloudflare.com",
).strip().rstrip("/")
st.session_state["relay_url"] = relay_url


def fetch_cloudflare_rooms(base_url):
    if not base_url:
        return False, [], 0, "Enter a Cloudflare or Relay Server URL above."
    try:
        ctx = ssl._create_unverified_context()
        req = urllib.request.Request(
            f"{base_url}/?api=rooms",
            headers={"User-Agent": "HOTN-Streamlit-Monitor/1.0", "Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5.0, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict) and data.get("ok"):
                rooms = data.get("rooms", [])
                connected = data.get("connected", sum(r.get("players", 0) + r.get("spectators", 0) for r in rooms))
                return True, rooms, connected, ""
    except Exception as exc:
        return False, [], 0, f"Could not reach relay ({type(exc).__name__}): {exc}"
    return False, [], 0, "Invalid response from relay server."


online, rooms, connected_heroes, err_msg = fetch_cloudflare_rooms(relay_url)

m1, m2, m3, m4 = st.columns([1, 1, 1, 1.2])
m1.metric("Relay Status", "🟢 ONLINE" if online else "🔴 OFFLINE")
m2.metric("Active Matches", len(rooms))
m3.metric("Connected Heroes", connected_heroes)
auto_refresh = m4.toggle("🔄 Auto-Refresh (3s)", value=True)

st.divider()

if not online:
    st.warning(err_msg)
    st.info(
        "1. Run **`python lobby_server.py`** on your host PC.\n"
        "2. Run **`cloudflared tunnel --url http://localhost:8080`**.\n"
        "3. Paste the **`https://trycloudflare.com`** link above (or set `RELAY_URL` in Streamlit Secrets)."
    )
elif not rooms:
    st.info("No active matches on this Cloudflare relay right now. Create one in-game via **WAN ONLINE LOBBY → + CREATE**!")
else:
    for r in rooms:
        rid = r.get("id", "?????")
        map_label = MAPS_META.get(r.get("map_key", "crossroads"), r.get("map_key", "Battleground"))
        started = r.get("started", False)
        status_txt = "🔥 IN BATTLE" if started else "⏳ STAGING LOBBY"

        with st.container(border=True):
            st.markdown(f"### `[{rid}]` {r.get('name', 'Nexus Match')}  •  {status_txt}")
            st.caption(
                f"Map: **{map_label}**  •  "
                f"Players: **{r.get('players', 1)}/{r.get('max_players', 2)}**  •  "
                f"Spectators: **{r.get('spectators', 0)}**"
            )
            ready_map = r.get("ready", {})
            if ready_map:
                factions = "   |   ".join(
                    f"{TEAM_BADGES.get(t, t.upper())}: {'✅ READY' if ok else '⌛ WAITING'}"
                    for t, ok in ready_map.items()
                )
                st.markdown(factions)

if auto_refresh and online:
    time.sleep(3.0)
    st.rerun()
