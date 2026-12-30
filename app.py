"""GB Tourism Chatbot — approved interface (30 Dec 2026 draft).

Streamlit-achievable version of Syed's approved draft: dark navy sidebar
(GB Tourism AI Assistant + nav), light main area, hero banner, live
weather card (Open-Meteo), popular destinations, smart tools, trip
planner, and chat with microphone STT / listen TTS.

Functionality preserved from the previous app: GROQ_API_KEY from
Streamlit Secrets, cached RAG pipeline (58 docs / 586 chunks), live
weather + air quality, live road-news headlines, Groq Whisper voice
input and gTTS voice output. Only presentation + navigation changed;
every card/button queues a real question through the same ask flow.
"""

import os
from datetime import datetime

import streamlit as st

# ---------------------------------------------------------------- page setup
st.set_page_config(
    page_title="GB Tourism Chatbot",
    page_icon=":material/landscape:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ------------------------------------------------------------- custom styling
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    :root {
        --navy: #06264d; --navy-2: #041a38; --blue: #0b6fe0;
        --blue-dark: #0757b8; --gold: #f2b705; --ink: #102a43;
        --muted: #5b7186; --line: #d9e4f0; --card: #ffffff;
    }
    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, 'Segoe UI', sans-serif;
    }
    .stApp, div[data-testid="stAppViewContainer"],
    div[data-testid="stMain"], section[data-testid="stMain"] {
        background: #edf2f8 !important; color: var(--ink) !important;
    }
    .block-container {
        max-width: 1480px; padding: 1rem 1.4rem 6.5rem;
    }
    #MainMenu, footer, header[data-testid="stHeader"] { visibility: hidden; }
    div[data-testid="stToolbar"] { display: none; }
    div[data-testid="stMarkdownContainer"] p { color: var(--ink); }

    /* ---------------- sidebar: dark navy ---------------- */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #07305f 0%, #041a38 100%) !important;
        border-right: none !important; color: #eaf2fb !important;
        min-width: 292px !important; max-width: 292px !important;
    }
    section[data-testid="stSidebar"] > div {
        background: transparent !important; width: 292px !important;
    }
    section[data-testid="stSidebar"] .block-container { padding-top: 1.2rem; }
    section[data-testid="stSidebar"] h2 {
        font-size: .78rem; font-weight: 700; letter-spacing: .14em;
        text-transform: uppercase; color: var(--gold) !important;
        margin: 0 0 .6rem;
    }
    section[data-testid="stSidebar"] :is(p, li, span, label) {
        color: #d7e5f4 !important;
    }
    section[data-testid="stSidebar"] strong { color: #ffffff !important; }
    section[data-testid="stSidebar"] a { color: #8fc3ff !important; }
    section[data-testid="stSidebar"] hr {
        border-color: rgba(255,255,255,.18) !important; margin: 1.2rem 0;
    }
    section[data-testid="stSidebar"] small { color: #9db8d4 !important; }
    .side-brand { text-align: center; padding: .2rem 0 .8rem; }
    .side-brand .mountains { font-size: 2.5rem; line-height: 1; }
    .side-brand .name {
        font-size: 1.55rem; font-weight: 800; color: #fff; line-height: 1.15;
        margin-top: .35rem;
    }
    .side-brand .name .gold { color: var(--gold); }
    .side-brand .tag {
        font-style: italic; color: #c9dcf0; font-size: .92rem;
        margin-top: .3rem;
    }
    .side-place {
        text-align: center; padding: .9rem .4rem .2rem;
        border-top: 1px solid rgba(255,255,255,.16); margin-top: .8rem;
    }
    .side-place .big {
        font-family: Georgia, serif; font-style: italic;
        font-size: 1.35rem; color: #fff;
    }
    .side-place .small {
        font-family: Georgia, serif; font-style: italic;
        color: var(--gold); font-size: .95rem;
    }
    .online-box {
        border: 1px solid rgba(255,255,255,.25); border-radius: 12px;
        padding: .65rem .85rem; margin-top: .9rem; background: rgba(255,255,255,.05);
    }
    .online-box .on { color: #fff; font-weight: 700; }
    .online-box .dot {
        display: inline-block; width: 9px; height: 9px; border-radius: 50%;
        background: #22c55e; margin-right: .45rem;
        box-shadow: 0 0 8px rgba(34,197,94,.9);
    }
    .online-box .sub { color: #c9dcf0; font-size: .85rem; margin-top: .15rem; }

    /* sidebar nav buttons */
    section[data-testid="stSidebar"] div[data-testid="stButton"] > button {
        width: 100%; text-align: left; justify-content: flex-start;
        background: transparent !important; border: none !important;
        border-radius: 10px !important; color: #eaf2fb !important;
        font-size: .98rem !important; font-weight: 500 !important;
        padding: .55rem .8rem !important; box-shadow: none !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stButton"] > button:hover {
        background: rgba(11,111,224,.35) !important; color: #fff !important;
    }
    section[data-testid="stSidebar"] .st-key-nav_home button {
        background: linear-gradient(90deg, #0b6fe0, #0a5cc0) !important;
        color: #fff !important; font-weight: 700 !important;
    }
    section[data-testid="stSidebar"] .st-key-clear_chat button {
        border: 1px solid rgba(255,255,255,.35) !important;
        text-align: center; justify-content: center;
    }
    button[data-testid="stSidebarCollapseButton"],
    button[data-testid="stSidebarCollapsedControl"],
    div[data-testid="stSidebarCollapsedControl"] button {
        color: #fff !important; background: var(--navy) !important;
    }

    /* ---------------- hero ---------------- */
    .hero {
        position: relative; overflow: hidden; border-radius: 20px;
        background:
            linear-gradient(180deg, rgba(4,32,66,.05), rgba(4,32,66,.45)),
            linear-gradient(120deg, #7ec3f2 0%, #3d8fd6 38%, #14548f 72%, #0a3565 100%);
        padding: 1.6rem 2rem 1.7rem; margin-bottom: 1.1rem;
        box-shadow: 0 14px 34px rgba(6,38,77,.25);
        display: flex; align-items: center; gap: 1.4rem;
    }
    .hero .bot {
        flex: none; width: 92px; height: 92px; border-radius: 50%;
        background: rgba(255,255,255,.94); display: flex;
        align-items: center; justify-content: center; font-size: 3.4rem;
        box-shadow: 0 10px 26px rgba(0,0,0,.3);
    }
    .hero h1 {
        margin: 0; color: #fff !important; font-size: 2.6rem;
        font-weight: 800; letter-spacing: -.01em; line-height: 1.1;
        text-shadow: 0 2px 14px rgba(0,0,0,.35);
    }
    .hero h1 .gold { color: var(--gold); }
    .hero p {
        margin: .35rem 0 0; color: #eaf4ff !important; font-size: 1.08rem;
        font-weight: 500; text-shadow: 0 1px 8px rgba(0,0,0,.4);
    }
    .hero .peaks {
        position: absolute; right: 0; bottom: 0; width: 46%;
        opacity: .9; pointer-events: none;
    }
    .hero .lang {
        position: absolute; top: 1rem; right: 1.1rem;
        background: rgba(4,26,56,.72); color: #fff; font-size: .82rem;
        font-weight: 600; border-radius: 999px; padding: .32rem .8rem;
    }

    /* ---------------- cards ---------------- */
    .card {
        background: var(--card); border: 1px solid var(--line);
        border-radius: 18px; padding: 1.05rem 1.15rem;
        box-shadow: 0 8px 24px rgba(16,42,67,.08); margin-bottom: 1rem;
    }
    .card h3 {
        margin: 0 0 .7rem; font-size: 1.02rem; font-weight: 800;
        color: var(--ink) !important;
    }
    .weather-now { display: flex; align-items: center; gap: .9rem; }
    .weather-now .icon { font-size: 2.6rem; line-height: 1; }
    .weather-now .temp { font-size: 2.3rem; font-weight: 800; color: var(--ink); }
    .weather-now .cond { color: var(--muted); font-weight: 600;
        text-transform: capitalize; }
    .weather-meta { color: var(--muted); font-size: .86rem; margin-top: .45rem; }
    .forecast { display: flex; gap: .4rem; margin-top: .85rem;
        border-top: 1px solid var(--line); padding-top: .75rem; }
    .forecast .day { flex: 1; text-align: center; }
    .forecast .dow { font-size: .78rem; font-weight: 700; color: var(--muted); }
    .forecast .dic { font-size: 1.25rem; margin: .15rem 0; }
    .forecast .dt { font-size: .88rem; font-weight: 700; color: var(--ink); }
    .forecast .dn { font-size: .78rem; color: var(--muted); }

    /* destination + tool buttons (container-key targeting) */
    div[data-testid="stButton"] > button {
        border-radius: 12px !important; font-weight: 600 !important;
    }
    [class*="st-key-dest_"] button {
        width: 100%; height: 96px; border: none !important;
        color: #fff !important; font-size: 1rem !important;
        font-weight: 800 !important; text-align: left;
        align-items: flex-end; justify-content: flex-start;
        padding: .7rem .85rem !important;
        text-shadow: 0 1px 8px rgba(0,0,0,.55);
        box-shadow: 0 8px 20px rgba(16,42,67,.22) !important;
    }
    [class*="st-key-dest_"] button:hover { filter: brightness(1.12); color:#fff !important; }
    .st-key-dest_deosai button {
        background: linear-gradient(180deg, rgba(0,0,0,0) 30%, rgba(10,60,30,.72)),
                    linear-gradient(140deg, #8fd0f2, #57a773 55%, #2e6b3e) !important;
    }
    .st-key-dest_shangrila button {
        background: linear-gradient(180deg, rgba(0,0,0,0) 30%, rgba(4,40,70,.75)),
                    linear-gradient(140deg, #a8d8f0, #2e86ab 55%, #144e6b) !important;
    }
    .st-key-dest_kachura button {
        background: linear-gradient(180deg, rgba(0,0,0,0) 30%, rgba(6,50,60,.75)),
                    linear-gradient(140deg, #bfe3f5, #3fa7a0 55%, #1c5f5a) !important;
    }
    .st-key-dest_satpara button {
        background: linear-gradient(180deg, rgba(0,0,0,0) 30%, rgba(10,35,80,.78)),
                    linear-gradient(140deg, #cfe8fa, #5b8fd6 55%, #274b8f) !important;
    }
    [class*="st-key-tool_"] button {
        width: 100%; height: 88px; border: none !important;
        color: #fff !important; font-size: .98rem !important;
        font-weight: 700 !important; border-radius: 16px !important;
        box-shadow: 0 8px 20px rgba(16,42,67,.20) !important;
    }
    [class*="st-key-tool_"] button:hover { filter: brightness(1.1); color:#fff !important; }
    .st-key-tool_weather button { background: linear-gradient(150deg,#2b8def,#0b5fc4) !important; }
    .st-key-tool_hotels button  { background: linear-gradient(150deg,#8b5cf6,#6d28d9) !important; }
    .st-key-tool_budget button  { background: linear-gradient(150deg,#f59e0b,#ea580c) !important; }
    .st-key-tool_guide button   { background: linear-gradient(150deg,#7c3aed,#4c1d95) !important; }
    .st-key-plan_btn button {
        width: 100%; height: 52px; border: none !important;
        background: linear-gradient(90deg, #0b6fe0, #12a5c4) !important;
        color: #fff !important; font-size: 1.05rem !important;
        font-weight: 800 !important; border-radius: 12px !important;
    }
    .st-key-plan_btn button:hover { filter: brightness(1.08); color:#fff !important; }
    /* button labels render inside <p>: force white on coloured buttons */
    [class*="st-key-dest_"] button :is(p, span, div),
    [class*="st-key-tool_"] button :is(p, span, div),
    .st-key-plan_btn button :is(p, span, div),
    section[data-testid="stSidebar"] .st-key-nav_home button :is(p, span, div) {
        color: #ffffff !important;
    }
    .st-key-plan_btn, .st-key-plan_btn div[data-testid="stButton"] { width: 100%; }
    section[data-testid="stSidebar"] div[data-testid="stButton"] { margin: 0 !important; }
    section[data-testid="stSidebar"] div[data-testid="stElementContainer"] { margin-bottom: .15rem; }
    .st-key-tools_card, .st-key-planner_card {
        background: var(--card); border: 1px solid var(--line);
        border-radius: 18px; padding: 1.05rem 1.15rem;
        box-shadow: 0 8px 24px rgba(16,42,67,.08);
    }
    .section-title { font-size: 1.05rem; font-weight: 800; color: var(--ink);
        margin-bottom: .8rem; }

    /* suggestion chips + listen buttons */
    [class*="st-key-suggestion_"] button,
    [class*="st-key-listen_"] button {
        background: #ffffff !important; color: var(--blue-dark) !important;
        border: 1px solid #bcd6f2 !important; border-radius: 999px !important;
        font-size: .88rem !important; padding: .45rem .95rem !important;
    }
    [class*="st-key-suggestion_"] button:hover,
    [class*="st-key-listen_"] button:hover {
        background: var(--blue) !important; color: #fff !important;
    }

    /* ---------------- chat ---------------- */
    .welcome {
        background: #ffffff; border: 1px solid var(--line);
        border-radius: 18px; padding: 1.1rem 1.25rem; margin-bottom: 1rem;
        box-shadow: 0 8px 24px rgba(16,42,67,.08);
    }
    .welcome .hi { font-size: 1.15rem; font-weight: 800; color: var(--ink); }
    .welcome p { margin: .35rem 0 0; color: #33506e !important; line-height: 1.6; }
    div[data-testid="stChatMessage"] {
        border-radius: 18px; padding: .95rem 1.15rem; margin-bottom: .85rem;
        background: #ffffff !important; border: 1px solid var(--line) !important;
        color: var(--ink) !important; line-height: 1.65;
        box-shadow: 0 8px 24px rgba(16,42,67,.07);
    }
    div[data-testid="stChatMessage"]
        :is(p, span, li, strong, em, code, div[data-testid="stMarkdownContainer"]) {
        color: var(--ink) !important;
    }
    div[data-testid="stChatMessage"] a { color: var(--blue-dark) !important; }
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"]),
    div[data-testid="stChatMessage"]:has([data-testid*="AvatarUser"]),
    div[data-testid="stChatMessage"]:has(img[alt="user avatar"]) {
        background: linear-gradient(120deg, #0b6fe0, #0757b8) !important;
        border: none !important; color: #ffffff !important;
    }
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"])
        :is(p, span, li, strong, em, a, code, div[data-testid="stMarkdownContainer"]),
    div[data-testid="stChatMessage"]:has([data-testid*="AvatarUser"])
        :is(p, span, li, strong, em, a, code, div[data-testid="stMarkdownContainer"]),
    div[data-testid="stChatMessage"]:has(img[alt="user avatar"])
        :is(p, span, li, strong, em, a, code, div[data-testid="stMarkdownContainer"]) {
        color: #ffffff !important;
    }
    div[data-testid="stChatMessageAvatarAssistant"] {
        background: #e3eefb !important; color: var(--blue-dark) !important;
    }
    div[data-testid="stChatMessageAvatarUser"] {
        background: rgba(255,255,255,.25) !important; color: #fff !important;
    }
    div[data-testid="stSpinner"] :is(p, span, div) { color: var(--blue-dark) !important; }

    /* chat input: white pill, blue send */
    div[data-testid="stBottom"], div[data-testid="stBottom"] > div,
    div[data-testid="stBottomBlockContainer"],
    div[data-testid="stBottomBlockContainer"] > div {
        background: #edf2f8 !important;
    }
    div[data-testid="stChatInput"] {
        border: 1.5px solid #bcd6f2 !important; border-radius: 999px !important;
        background: #ffffff !important; color: var(--ink) !important;
        box-shadow: 0 12px 32px rgba(16,42,67,.16) !important;
        padding: .35rem .6rem;
    }
    div[data-testid="stChatInput"] > div,
    div[data-testid="stChatInput"] div[data-baseweb="textarea"],
    div[data-testid="stChatInput"] div[data-baseweb="base-input"] {
        background: #ffffff !important; color: var(--ink) !important;
    }
    div[data-testid="stChatInput"] textarea {
        background: #ffffff !important; color: var(--ink) !important;
        font-size: .98rem !important; caret-color: var(--blue) !important;
    }
    div[data-testid="stChatInput"] textarea::placeholder {
        color: #7d93ab !important; opacity: 1 !important;
    }
    div[data-testid="stChatInput"] button,
    button[data-testid="stChatInputSubmitButton"] {
        background: var(--blue) !important; color: #fff !important;
        border: none !important; border-radius: 999px !important; opacity: 1 !important;
    }
    div[data-testid="stChatInput"] button :is(svg, span) {
        color: #fff !important; fill: #fff !important;
    }
    div[data-testid="stExpander"] {
        background: #ffffff; border: 1px solid var(--line);
        border-radius: 14px; margin-top: .6rem;
    }
    div[data-testid="stExpander"] summary { color: var(--blue-dark); font-weight: 700; }

    /* ---------------- footer ---------------- */
    .app-footer {
        margin-top: 1.6rem; border-radius: 14px;
        background: linear-gradient(90deg, #041a38, #07305f);
        color: #d7e5f4; padding: .95rem 1.3rem;
        display: flex; justify-content: space-between; gap: 1rem;
        flex-wrap: wrap; font-size: .9rem;
    }
    .app-footer .gold {
        font-family: Georgia, serif; font-style: italic; color: var(--gold);
        font-size: 1rem;
    }
    .app-footer .credit { color: #ffffff; font-weight: 600; }

    @media (max-width: 900px) {
        .hero h1 { font-size: 1.8rem; }
        .hero .bot { width: 64px; height: 64px; font-size: 2.3rem; }
        .hero .peaks { display: none; }
        .block-container { padding-left: .8rem; padding-right: .8rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ------------------------------------------------- secrets (unchanged logic)
if "GROQ_API_KEY" in st.secrets:
    os.environ["GROQ_API_KEY"] = st.secrets["GROQ_API_KEY"]

from rag_pipeline import RAGPipeline  # noqa: E402
import live_data  # noqa: E402
import voice  # noqa: E402


@st.cache_data(ttl=900, show_spinner=False)
def cached_weather(place):
    return live_data.fetch_weather(place)


@st.cache_data(ttl=900, show_spinner=False)
def cached_air(place):
    return live_data.fetch_air_quality(place)


@st.cache_data(ttl=1800, show_spinner=False)
def cached_road_news(place):
    return live_data.fetch_road_news(place or None, limit=5)


@st.cache_resource
def load_pipeline():
    return RAGPipeline()


if "messages" not in st.session_state:
    st.session_state.messages = []


def queue(question):
    """Queue a question from any card/nav/tool, then rerun into ask flow."""
    st.session_state.pending_question = question
    st.rerun()


def weather_icon(condition):
    c = (condition or "").lower()
    if "thunder" in c:
        return "⛈️"
    if "snow" in c:
        return "🌨️"
    if "rain" in c or "drizzle" in c:
        return "🌧️"
    if "fog" in c:
        return "🌫️"
    if "overcast" in c:
        return "☁️"
    if "cloud" in c:
        return "⛅"
    if "clear" in c:
        return "☀️"
    return "🌤️"


# ------------------------------------------------------------------- sidebar
NAV = [
    ("nav_home", "🏠  Home", None),
    ("nav_dest", "📍  Destinations",
     "Which are the most famous destinations to visit in Gilgit-Baltistan?"),
    ("nav_hotels", "🏨  Hotels",
     "What hotels and budget should I plan for a trip to Skardu?"),
    ("nav_weather", "🌦️  Weather",
     "What is the live weather in Skardu today?"),
    ("nav_planner", "🗓️  Trip Planner",
     "Plan a 5-day Skardu itinerary with places, hotels and budget"),
    ("nav_info", "ℹ️  Tourist Info",
     "What tourist information, permits, altitude and safety tips "
     "should I know before travelling to Gilgit-Baltistan?"),
    ("nav_about", "⛰️  About GB",
     "Tell me about Gilgit-Baltistan — its valleys, lakes, mountains "
     "and culture"),
]

with st.sidebar:
    st.markdown(
        """
        <div class="side-brand">
            <div class="mountains">🏔️</div>
            <div class="name">GB Tourism<br><span class="gold">AI Assistant</span></div>
            <div class="tag">Explore · Plan · Travel</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    for key, label, nav_question in NAV:
        with st.container(key=key):
            if st.button(label, key=f"btn_{key}"):
                if nav_question:
                    queue(nav_question)
                else:
                    st.rerun()
    st.markdown(
        """
        <div class="side-place">
            <div class="big">Gilgit-Baltistan</div>
            <div class="small">The Land of Majestic Beauty</div>
        </div>
        <div class="online-box">
            <div class="on"><span class="dot"></span>Online</div>
            <div class="sub">Always here to help!</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown("---")
    st.markdown("## Latest Road Updates")
    _news = cached_road_news("")
    if _news:
        for _item in _news["items"][:3]:
            st.markdown(
                f"- [{_item['title']}]({_item['link']})  \n"
                f"<small>{_item['source']}"
                + (f" · {_item['published']}" if _item.get("published") else "")
                + "</small>",
                unsafe_allow_html=True)
        st.markdown(
            "<small>News headlines only — confirm road status with "
            "official sources before travelling.</small>",
            unsafe_allow_html=True)
    else:
        st.markdown("Road news is unavailable right now.")
    st.markdown("---")
    st.markdown("## Voice")
    voice_answers = st.toggle("Speak answers aloud", value=False)
    st.markdown("Use the microphone below the chat to ask by voice.")
    st.markdown("---")
    st.markdown("## About")
    st.markdown(
        "The **GB Tourism AI Guide** helps you plan travel in "
        "Gilgit-Baltistan — Skardu, Hunza, Deosai, Fairy Meadows and "
        "more — grounded in official tourism information and trusted "
        "destination guides."
    )
    st.markdown(
        "**Technology:** Python · RAG + FAISS · BGE-M3 embeddings · "
        "Groq LLM · Streamlit · Open-Meteo live weather"
    )
    st.markdown(
        "[Official GB Tourism website](https://visitgilgitbaltistan.gov.pk/)  \n"
        "[GitHub repository](https://github.com/syadabrar985-ship-it/gb-tourism-ai-guide)  \n"
        "[Developer on LinkedIn](https://www.linkedin.com/in/syed-abrar-hussain-shah-335345417/)"
    )
    st.markdown("---")
    with st.container(key="clear_chat"):
        if st.button("Clear conversation", key="btn_clear"):
            st.session_state.messages = []
            st.rerun()

# ---------------------------------------------------------------------- hero
st.markdown(
    """
    <div class="hero">
        <div class="lang">🌐 English · Roman Urdu</div>
        <div class="bot">🤖</div>
        <div>
            <h1>GB Tourism <span class="gold">Chatbot</span></h1>
            <p>Your Smart Travel Guide to Gilgit-Baltistan</p>
        </div>
        <svg class="peaks" viewBox="0 0 600 180" preserveAspectRatio="none"
             xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
            <path d="M0 180 L120 60 L190 120 L300 25 L390 110 L470 45 L600 180 Z"
                  fill="rgba(255,255,255,.28)"/>
            <path d="M0 180 L90 95 L180 150 L290 70 L400 145 L500 85 L600 180 Z"
                  fill="rgba(4,32,66,.45)"/>
            <path d="M300 25 L330 55 L300 68 L272 52 Z" fill="#ffffff"/>
            <path d="M470 45 L494 68 L470 79 L448 66 Z" fill="#ffffff"/>
        </svg>
    </div>
    """,
    unsafe_allow_html=True,
)

# ------------------------------------------------------------- load pipeline
try:
    pipeline = load_pipeline()
except Exception as error:
    st.error("The RAG pipeline could not be loaded.")
    st.exception(error)
    st.stop()


def listen_button(text, key):
    """Free TTS playback for one answer; fails quietly."""
    with st.container(key=key):
        if st.button("🔊 Listen to this answer", key=f"btn_{key}"):
            try:
                with st.spinner("Preparing audio..."):
                    st.audio(voice.synthesize(text), format="audio/mp3")
            except Exception:
                st.info("Voice playback is unavailable right now.")


# ------------------------------------------------------- chat + right rail
chat_col, rail_col = st.columns([2.25, 1], gap="large")

with chat_col:
    if not st.session_state.messages:
        st.markdown(
            """
            <div class="welcome">
                <div class="hi">Hello! 👋 I'm your GB Tourism Assistant.</div>
                <p>Ask me anything about Skardu, weather, hotels, travel
                budget or famous places — by typing below, or tap the
                microphone to ask by voice.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    for _i, message in enumerate(st.session_state.messages):
        avatar = "user" if message["role"] == "user" else "assistant"
        with st.chat_message(message["role"], avatar=avatar):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                listen_button(message["content"], key=f"listen_{_i}")
    if st.session_state.get("autoplay_audio"):
        st.audio(st.session_state.pop("autoplay_audio"),
                 format="audio/mp3", autoplay=True)

    if not st.session_state.messages:
        suggestions = [
            "What is the best time to visit Skardu?",
            "Which places should I visit in Hunza?",
            "Tell me about Deosai National Park",
            "Plan a 5-day Skardu itinerary",
            "What is the live weather in Skardu today?",
            "How are the road conditions to Gilgit-Baltistan?",
        ]
        chip_cols = st.columns(2)
        for index, suggestion in enumerate(suggestions):
            with chip_cols[index % 2]:
                with st.container(key=f"suggestion_{index}"):
                    if st.button(suggestion, key=f"btn_suggestion_{index}"):
                        queue(suggestion)

with rail_col:
    # ---- live weather card (Open-Meteo, no key)
    weather_place = st.selectbox(
        "Weather place",
        ["Skardu", "Gilgit", "Hunza", "Khaplu", "Shigar",
         "Deosai", "Fairy Meadows", "Chilas", "Astore"],
        label_visibility="collapsed")
    _w = cached_weather(weather_place)
    if _w:
        _days = ""
        for _d in _w["days"][:5]:
            try:
                _dow = datetime.fromisoformat(_d["date"]).strftime("%a")
            except Exception:
                _dow = _d["date"]
            _days += (
                f'<div class="day"><div class="dow">{_dow}</div>'
                f'<div class="dic">{weather_icon(_d["condition"])}</div>'
                f'<div class="dt">{round(_d["max_c"])}°</div>'
                f'<div class="dn">{round(_d["min_c"])}°</div></div>')
        _air = cached_air(weather_place)
        _air_text = (f" · Air quality US AQI {_air['us_aqi']}"
                     if _air and _air.get("us_aqi") is not None else "")
        st.markdown(
            f"""
            <div class="card">
                <h3>{_w['place']} Weather</h3>
                <div class="weather-now">
                    <div class="icon">{weather_icon(_w['condition'])}</div>
                    <div>
                        <div class="temp">{round(_w['temperature_c'])}°C</div>
                        <div class="cond">{_w['condition']}</div>
                    </div>
                </div>
                <div class="weather-meta">
                    Feels like {round(_w['feels_like_c'])}°C ·
                    Humidity {_w['humidity_pct']}% ·
                    Wind {_w['wind_kmh']} km/h{_air_text}<br>
                    Live · Open-Meteo · {_w['observed_at']} PKT
                </div>
                <div class="forecast">{_days}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="card"><h3>Live Weather</h3>'
            "<p>Live weather is unavailable right now.</p></div>",
            unsafe_allow_html=True,
        )

    # ---- popular destinations
    st.markdown(
        '<div class="card" style="margin-bottom:.6rem">'
        "<h3>Popular Destinations</h3></div>",
        unsafe_allow_html=True,
    )
    destinations = [
        ("dest_deosai", "Deosai\nNational Park",
         "Tell me about Deosai National Park — best time, how to reach "
         "and what to see"),
        ("dest_shangrila", "Shangrila\nLake",
         "Tell me about Shangrila Lake in Skardu — how to reach, "
         "hotels and best time to visit"),
        ("dest_kachura", "Kachura\nLakes",
         "Tell me about Kachura Lakes near Skardu — Upper and Lower "
         "Kachura, activities and best time"),
        ("dest_satpara", "Satpara\nLake",
         "Tell me about Satpara Lake near Skardu — how to reach and "
         "what to do there"),
    ]
    dest_cols = st.columns(2)
    for index, (key, label, dest_question) in enumerate(destinations):
        with dest_cols[index % 2]:
            with st.container(key=key):
                if st.button(label, key=f"btn_{key}"):
                    queue(dest_question)

# ------------------------------------------- smart tools + trip planner row
st.write("")
tools_col, planner_col = st.columns([1.15, 1], gap="large")

with tools_col:
    with st.container(key="tools_card"):
        st.markdown('<div class="section-title">⭐ Our Smart Tools</div>',
                    unsafe_allow_html=True)
        tools = [
            ("tool_weather", "☁️\nCheck Weather",
             f"What is the live weather in {weather_place} today?"),
            ("tool_hotels", "🏨\nFind Hotels",
             "What hotels and budget should I plan for a trip to Skardu?"),
            ("tool_budget", "🧮\nCalculate Budget",
             "Estimate a travel budget for a 5-day trip to Skardu, "
             "including hotels, food and transport"),
            ("tool_guide", "📖\nTourist Guide",
             "Which places should I visit in Gilgit-Baltistan and in "
             "what order?"),
        ]
        tool_cols = st.columns(4)
        for index, (key, label, tool_question) in enumerate(tools):
            with tool_cols[index]:
                with st.container(key=key):
                    if st.button(label, key=f"btn_{key}"):
                        queue(tool_question)

with planner_col:
    with st.container(key="planner_card"):
        st.markdown('<div class="section-title">🗓️ Trip Planner</div>',
                    unsafe_allow_html=True)
        plan_cols = st.columns(3)
        with plan_cols[0]:
            plan_days = st.selectbox(
                "Duration", ["3 Days", "5 Days", "7 Days", "10 Days"])
        with plan_cols[1]:
            plan_budget = st.selectbox(
                "Budget (PKR)",
                ["15,000", "30,000", "50,000", "100,000", "200,000"])
        with plan_cols[2]:
            plan_place = st.selectbox(
                "Destination",
                ["Skardu", "Hunza", "Gilgit", "Khaplu", "Fairy Meadows"])
        with st.container(key="plan_btn"):
            if st.button("Get My Plan →", key="btn_plan"):
                queue(
                    f"Plan a {plan_days.lower()} trip to {plan_place} "
                    f"with a budget of Rs. {plan_budget}. Suggest places, "
                    f"hotels, estimated budget and show the live weather "
                    f"in {plan_place}.")

# ------------------------------------------------------------- voice input
with st.expander("🎤 Ask by voice (microphone)"):
    audio = st.audio_input("Record your question", label_visibility="collapsed")
    if audio is not None:
        audio_bytes = audio.getvalue()
        audio_id = hash(audio_bytes)
        if st.session_state.get("last_audio_id") != audio_id:
            st.session_state.last_audio_id = audio_id
            try:
                with st.spinner("Transcribing your voice..."):
                    voice_question = voice.transcribe(audio_bytes)
                if voice_question:
                    queue(voice_question)
                else:
                    st.info("Could not hear that clearly — please try again.")
            except Exception:
                st.info("Voice transcription is unavailable right now. "
                        "Please type your question instead.")

# ------------------------------------------------------------------- ask flow
typed_question = st.chat_input(
    "Ask anything... (e.g. best hotels in Skardu, weather this week, "
    "or travel tips)")
question = typed_question or st.session_state.pop("pending_question", None)

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.spinner("Searching travel information..."):
        try:
            answer = pipeline.ask(question)
            live_blocks = []
            # Live road-news block for road/news questions
            if live_data.is_road_question(question):
                news = cached_road_news(
                    live_data.detect_place(question) or "")
                if news:
                    live_blocks.append(live_data.road_news_markdown(news))
                else:
                    answer += ("\n\n_Live road news is unavailable "
                               "right now; please check official "
                               "sources before travelling._")
            # Live weather block when the question is about weather
            if live_data.is_weather_question(question):
                place = live_data.detect_place(question) or "Skardu"
                w = cached_weather(place)
                if w:
                    live_blocks.append(live_data.weather_markdown(
                        w, cached_air(place)))
                else:
                    answer += ("\n\n_Live weather is unavailable right "
                               "now; please check again shortly._")
            if live_blocks:
                answer = "\n\n---\n\n".join(live_blocks + [answer])
            st.session_state.messages.append(
                {"role": "assistant", "content": answer})
            if voice_answers:
                try:
                    st.session_state.autoplay_audio = voice.synthesize(answer)
                except Exception:
                    pass
            st.rerun()
        except Exception as error:
            st.error("An error occurred while generating the answer.")
            st.exception(error)

# --------------------------------------------------------------------- footer
st.markdown(
    """
    <div class="app-footer">
        <span>🏔️ Gilgit-Baltistan Tourism &nbsp;·&nbsp; ❤️ Explore the
        Beauty &nbsp;·&nbsp; 🧭 Discover More</span>
        <span class="credit">Built by Syed Abrar Hussain Shah —
        Aspiring AI Engineer</span>
        <span class="gold">Your Journey, Our Priority</span>
    </div>
    """,
    unsafe_allow_html=True,
)
