"""GB Tourism Chatbot — exact approved grey-white interface.

Implements Syed's approved draft (30 Dec 2026) as closely as Streamlit
allows, with nothing extra: grey-white palette, clean header with a
live Skardu weather chip, sidebar with only Live Weather / Road
Updates / Voice / Online, three suggestion chips, clean chat cards
with a Listen button, and a pill chat input with microphone.

Functionality preserved: GROQ_API_KEY from Streamlit Secrets, cached
RAG pipeline (58 docs / 586 chunks), Open-Meteo live weather + air
quality, Google News road headlines, Groq Whisper voice input and
gTTS voice output. Pure weather/road questions are answered from the
live data only, so the LLM never appends a contradictory
"I don't have real-time data" line after live values.
"""

import inspect
import os
import re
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
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');

    :root {
        --ink: #16283f; --muted: #6b7686; --line: #e3e6ea;
        --gold: #c9a227; --bg: #f4f5f7; --card: #ffffff;
    }
    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, 'Segoe UI', sans-serif;
    }
    .stApp, div[data-testid="stAppViewContainer"],
    div[data-testid="stMain"], section[data-testid="stMain"] {
        background: var(--bg) !important; color: var(--ink) !important;
    }
    .block-container {
        max-width: 100%; padding: 0 3rem 7rem;
    }
    #MainMenu, footer, header[data-testid="stHeader"] { visibility: hidden; }
    div[data-testid="stToolbar"] { display: none; }
    div[data-testid="stMarkdownContainer"] p { color: var(--ink); }

    /* ---------------- sidebar: light grey, only 4 sections ---------------- */
    section[data-testid="stSidebar"] {
        background: #f7f8f9 !important;
        border-right: 1px solid var(--line) !important;
        color: var(--ink) !important;
        min-width: 318px !important; max-width: 318px !important;
    }
    section[data-testid="stSidebar"] > div {
        background: transparent !important; width: 318px !important;
    }
    section[data-testid="stSidebar"] .block-container {
        padding: 1.6rem 1.5rem 1.2rem;
    }
    section[data-testid="stSidebar"] :is(p, li, span, label) {
        color: var(--ink) !important;
    }
    section[data-testid="stSidebar"] a {
        color: var(--ink) !important; text-decoration: none;
    }
    section[data-testid="stSidebar"] a:hover { text-decoration: underline; }
    section[data-testid="stSidebar"] hr {
        border-color: var(--line) !important; margin: 1.35rem 0;
    }
    section[data-testid="stSidebar"] small { color: var(--muted) !important; }
    button[data-testid="stSidebarCollapseButton"],
    button[data-testid="stSidebarCollapsedControl"],
    div[data-testid="stSidebarCollapsedControl"] button {
        color: var(--ink) !important; background: #ffffff !important;
        border: 1px solid var(--line) !important;
    }

    .side-brand { display: flex; align-items: flex-start; gap: .8rem; }
    .side-brand svg { flex: none; margin-top: .15rem; }
    .side-brand .name {
        font-size: 1.28rem; font-weight: 700; color: var(--ink);
        line-height: 1.25;
    }
    .side-brand .sub {
        font-size: 1.02rem; font-weight: 500; color: var(--ink);
        line-height: 1.3;
    }
    .side-brand .rule, .side-head .rule {
        width: 30px; height: 2px; background: var(--gold);
        margin-top: .45rem; border-radius: 2px;
    }
    .side-head {
        font-size: 1.08rem; font-weight: 600; color: var(--ink);
        margin-bottom: .95rem;
    }
    .side-weather { display: flex; align-items: center; gap: 1rem; }
    .side-weather svg { flex: none; }
    .side-weather .place {
        font-size: 1.22rem; font-weight: 600; color: var(--ink);
        line-height: 1.3;
    }
    .side-weather .temp {
        font-size: 1.55rem; font-weight: 700; color: var(--ink);
        line-height: 1.25;
    }
    .side-weather .cond {
        font-size: 1rem; font-weight: 400; color: var(--muted);
        text-transform: capitalize; margin-left: .35rem;
    }
    .side-note { color: var(--muted) !important; font-size: .86rem; }
    .road-item { display: flex; gap: .65rem; margin-bottom: 1.05rem; }
    .road-item .dot {
        flex: none; width: 10px; height: 10px; border-radius: 50%;
        background: var(--gold); margin-top: .42rem;
    }
    .road-item .title {
        font-size: .98rem; font-weight: 500; color: var(--ink);
        line-height: 1.45;
    }
    .road-item .meta {
        font-size: .84rem; color: var(--muted); line-height: 1.45;
        margin-top: .1rem;
    }
    .online { display: flex; align-items: center; gap: .55rem;
        font-size: 1rem; font-weight: 500; color: var(--ink); }
    .online .dot {
        width: 11px; height: 11px; border-radius: 50%;
        background: #22a35a; box-shadow: 0 0 0 4px rgba(34,163,90,.16);
    }
    .side-spacer { height: 5vh; }

    /* voice toggle: label left, gold switch right, as in the draft */
    section[data-testid="stSidebar"] div[data-testid="stCheckbox"],
    section[data-testid="stSidebar"] div[data-testid="stToggle"] {
        width: 100% !important;
    }
    section[data-testid="stSidebar"] label[data-baseweb="checkbox"],
    section[data-testid="stSidebar"] div[data-testid="stCheckbox"] label,
    section[data-testid="stSidebar"] div[data-testid="stToggle"] label {
        display: flex !important; flex-direction: row-reverse !important;
        justify-content: space-between !important; align-items: center !important;
        width: 100% !important; font-size: 1rem !important;
        font-weight: 500 !important;
    }
    section[data-testid="stSidebar"] label[data-baseweb="checkbox"]:has(input:checked) > div:first-of-type,
    section[data-testid="stSidebar"] div[data-testid="stCheckbox"] label:has(input:checked) > div:first-of-type,
    section[data-testid="stSidebar"] div[data-testid="stToggle"] label:has(input:checked) > div:first-of-type {
        background-color: var(--gold) !important;
        border-color: var(--gold) !important;
    }

    /* ---------------- header: white band + weather chip ---------------- */
    .topbar {
        background: #ffffff; border-bottom: 1px solid var(--line);
        margin: 0 -3rem 1.6rem; padding: 1.5rem 3rem 1.25rem;
        display: flex; align-items: flex-start;
        justify-content: space-between; gap: 1.5rem;
    }
    .topbar h1 {
        margin: 0; color: var(--ink) !important;
        font-family: 'Playfair Display', Georgia, serif;
        font-size: 2.85rem; font-weight: 700; line-height: 1.12;
        letter-spacing: .005em;
    }
    .topbar .rule {
        width: 42px; height: 2px; background: var(--gold);
        margin: .55rem 0 .6rem; border-radius: 2px;
    }
    .topbar p {
        margin: 0; color: #55606e !important; font-size: 1.12rem;
        font-weight: 400;
    }
    .weather-chip {
        flex: none; display: flex; align-items: center; gap: .7rem;
        background: #ffffff; border: 1px solid var(--line);
        border-radius: 14px; padding: .8rem 1.15rem; margin-top: .35rem;
        box-shadow: 0 4px 14px rgba(22,40,63,.05);
        font-size: 1.12rem; color: var(--ink);
    }
    .weather-chip .place { font-weight: 500; }
    .weather-chip .sep { width: 1px; height: 24px; background: var(--line); }
    .weather-chip .temp { font-weight: 700; }

    /* ---------------- chat ---------------- */
    div[data-testid="stChatMessage"] {
        border-radius: 20px; padding: 1.15rem 1.35rem;
        margin-bottom: 1.1rem; line-height: 1.65;
        background: var(--card) !important;
        border: 1px solid var(--line) !important;
        color: var(--ink) !important;
        box-shadow: 0 6px 20px rgba(22,40,63,.05);
        max-width: 700px;
    }
    div[data-testid="stChatMessage"]
        :is(p, span, li, strong, em, code, div[data-testid="stMarkdownContainer"]) {
        color: var(--ink) !important;
    }
    div[data-testid="stChatMessage"] a { color: #24507e !important; }
    /* hide Streamlit avatars; assistant card carries its own header */
    div[data-testid="stChatMessageAvatarAssistant"],
    div[data-testid="stChatMessageAvatarUser"] { display: none !important; }
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"]),
    div[data-testid="stChatMessage"]:has([data-testid*="AvatarUser"]) {
        background: #1d2f47 !important; border: none !important;
        color: #ffffff !important; max-width: 440px;
        margin-left: auto; border-radius: 18px;
        padding: .95rem 1.3rem;
    }
    div[data-testid="stChatMessage"]:has(div[data-testid="stChatMessageAvatarUser"])
        :is(p, span, li, strong, em, a, code, div[data-testid="stMarkdownContainer"]),
    div[data-testid="stChatMessage"]:has([data-testid*="AvatarUser"])
        :is(p, span, li, strong, em, a, code, div[data-testid="stMarkdownContainer"]) {
        color: #ffffff !important; font-size: 1.05rem;
    }
    .assistant-head {
        display: flex; align-items: center; gap: .85rem;
        margin-bottom: .8rem;
    }
    .assistant-head .avatar {
        flex: none; width: 52px; height: 52px; border-radius: 50%;
        background: #16283f; display: flex; align-items: center;
        justify-content: center;
    }
    .assistant-head .name {
        font-size: 1.08rem; font-weight: 700; color: var(--ink);
        line-height: 1.3;
    }
    .assistant-head .when {
        font-size: .9rem; color: var(--muted); line-height: 1.3;
    }
    div[data-testid="stSpinner"] :is(p, span, div) {
        color: var(--ink) !important;
    }

    /* listen + suggestion chips: white pills */
    [class*="st-key-listen_"] button,
    [class*="st-key-suggestion_"] button {
        background: #ffffff !important; color: var(--ink) !important;
        border: 1px solid #d8dce1 !important; border-radius: 12px !important;
        font-size: .98rem !important; font-weight: 500 !important;
        padding: .55rem 1.05rem !important;
        box-shadow: 0 3px 10px rgba(22,40,63,.04) !important;
    }
    [class*="st-key-listen_"] button { border-radius: 10px !important; }
    [class*="st-key-listen_"] button:hover,
    [class*="st-key-suggestion_"] button:hover {
        border-color: var(--gold) !important; color: var(--ink) !important;
        background: #ffffff !important;
    }
    [class*="st-key-suggestion_"] button {
        width: 100%; height: 52px; border-radius: 14px !important;
    }
    [class*="st-key-listen_"] button :is(p, span, div),
    [class*="st-key-suggestion_"] button :is(p, span, div) {
        color: var(--ink) !important;
    }

    /* chat input: white pill, dark send button */
    div[data-testid="stBottom"], div[data-testid="stBottom"] > div,
    div[data-testid="stBottomBlockContainer"],
    div[data-testid="stBottomBlockContainer"] > div {
        background: var(--bg) !important;
    }
    div[data-testid="stChatInput"] {
        border: 1px solid #d8dce1 !important; border-radius: 999px !important;
        background: #ffffff !important; color: var(--ink) !important;
        box-shadow: 0 10px 28px rgba(22,40,63,.10) !important;
        padding: .4rem .55rem;
    }
    div[data-testid="stChatInput"] > div,
    div[data-testid="stChatInput"] div[data-baseweb="textarea"],
    div[data-testid="stChatInput"] div[data-baseweb="base-input"] {
        background: #ffffff !important; color: var(--ink) !important;
    }
    div[data-testid="stChatInput"] textarea {
        background: #ffffff !important; color: var(--ink) !important;
        font-size: 1.02rem !important; caret-color: var(--ink) !important;
    }
    div[data-testid="stChatInput"] textarea::placeholder {
        color: #8a93a1 !important; opacity: 1 !important;
    }
    div[data-testid="stChatInput"] button,
    button[data-testid="stChatInputSubmitButton"] {
        background: #16283f !important; color: #fff !important;
        border: none !important; border-radius: 999px !important;
        opacity: 1 !important;
    }
    div[data-testid="stChatInput"] button :is(svg, span) {
        color: #fff !important; fill: #fff !important;
    }
    div[data-testid="stExpander"] {
        background: #ffffff; border: 1px solid var(--line);
        border-radius: 14px; margin-top: .8rem;
    }
    div[data-testid="stExpander"] summary {
        color: var(--ink); font-weight: 600;
    }

    @media (max-width: 900px) {
        .block-container { padding-left: 1rem; padding-right: 1rem; }
        .topbar { margin: 0 -1rem 1.2rem; padding: 1.1rem 1rem 1rem; }
        .topbar h1 { font-size: 1.9rem; }
        .topbar p { font-size: .98rem; }
        .weather-chip { padding: .55rem .8rem; font-size: .98rem; }
        div[data-testid="stChatMessage"] { max-width: 100%; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ------------------------------------------------- secrets
# On Streamlit Cloud the key lives in secrets.toml; in Docker it is
# passed as an environment variable, so there may be no secrets file.
try:
    if "GROQ_API_KEY" in st.secrets:
        os.environ["GROQ_API_KEY"] = st.secrets["GROQ_API_KEY"]
except Exception:
    pass  # no secrets.toml (e.g. Docker) - use the env var instead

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
def cached_road_news(place, road_key=""):
    return live_data.fetch_road_news(place or None, limit=3,
                                     road_key=road_key or None)


@st.cache_resource
def load_pipeline():
    return RAGPipeline()


if "messages" not in st.session_state:
    st.session_state.messages = []


def queue(question):
    """Queue a question from a suggestion chip, then rerun into ask flow."""
    st.session_state.pending_question = question
    st.rerun()


MOUNTAINS_SVG = """
<svg width="62" height="42" viewBox="0 0 62 42" fill="none"
     xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <path d="M4 34 L22 10 L30 20 L38 6 L56 34" stroke="#16283f"
        stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M22 10 L26 16 L22 18 L18 15" stroke="#c9a227"
        stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M2 39 C14 33, 26 42, 38 37 C46 34, 54 36, 60 38"
        stroke="#16283f" stroke-width="2" stroke-linecap="round"/>
  <circle cx="47" cy="8" r="2.6" fill="#c9a227"/>
</svg>
"""

MOUNTAINS_SMALL_SVG = """
<svg width="34" height="24" viewBox="0 0 62 42" fill="none"
     xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <path d="M4 34 L22 10 L30 20 L38 6 L56 34" stroke="#ffffff"
        stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M2 39 C14 33, 26 42, 38 37 C46 34, 54 36, 60 38"
        stroke="#c9a227" stroke-width="2.6" stroke-linecap="round"/>
  <circle cx="47" cy="8" r="3" fill="#c9a227"/>
</svg>
"""

CLOUD_SVG = """
<svg width="30" height="24" viewBox="0 0 30 24" fill="none"
     xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <path d="M8 20 h13 a5.5 5.5 0 0 0 .8-10.9 A7.5 7.5 0 0 0 7.4 11
           A4.8 4.8 0 0 0 8 20 Z"
        stroke="#16283f" stroke-width="1.9" stroke-linejoin="round"/>
</svg>
"""

CLOUD_SNOW_SVG = """
<svg width="54" height="52" viewBox="0 0 54 52" fill="none"
     xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
  <path d="M15 34 h24 a9 9 0 0 0 1.2-17.8 A12.5 12.5 0 0 0 16 19
           a8 8 0 0 0 -1 15 Z"
        stroke="#16283f" stroke-width="2.4" stroke-linejoin="round"/>
  <path d="M20 40 v8 M16.5 44 h7 M17.5 41.5 l5 5 M22.5 41.5 l-5 5"
        stroke="#16283f" stroke-width="1.9" stroke-linecap="round"/>
  <path d="M34 40 v8 M30.5 44 h7 M31.5 41.5 l5 5 M36.5 41.5 l-5 5"
        stroke="#16283f" stroke-width="1.9" stroke-linecap="round"/>
</svg>
"""

# Live Skardu weather drives both the header chip and the sidebar.
skardu_weather = cached_weather("Skardu")

# ------------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown(
        f'<div class="side-brand">{MOUNTAINS_SVG}<div>'
        '<div class="name">GB Tourism</div>'
        '<div class="sub">AI Assistant</div>'
        '<div class="rule"></div></div></div>',
        unsafe_allow_html=True,
    )
    st.markdown("---")
    st.markdown(
        '<div class="side-head">Live Weather<div class="rule"></div></div>',
        unsafe_allow_html=True,
    )
    if skardu_weather:
        st.markdown(
            f'<div class="side-weather">{CLOUD_SNOW_SVG}<div>'
            '<div class="place">Skardu</div>'
            f'<div class="temp">{round(skardu_weather["temperature_c"])}°C'
            f'<span class="cond">{skardu_weather["condition"]}</span></div>'
            "</div></div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<p class="side-note">Live weather is unavailable right now.</p>',
            unsafe_allow_html=True,
        )
    st.markdown("---")
    st.markdown(
        '<div class="side-head">Road Updates<div class="rule"></div></div>',
        unsafe_allow_html=True,
    )
    _news = cached_road_news("")
    if _news:
        for _item in _news["items"][:2]:
            _meta = _item["source"] + (
                f" · {_item['published']}" if _item.get("published") else "")
            st.markdown(
                f"""
                <div class="road-item">
                    <div class="dot"></div>
                    <div>
                        <div class="title">{_item['title']}</div>
                        <div class="meta">{_meta}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.markdown(
            '<p class="side-note">Road news is unavailable right now.</p>',
            unsafe_allow_html=True,
        )
    st.markdown("---")
    st.markdown(
        '<div class="side-head">Voice<div class="rule"></div></div>',
        unsafe_allow_html=True,
    )
    voice_answers = st.toggle("Speak answers aloud", value=True)
    st.markdown('<div class="side-spacer"></div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="online"><span class="dot"></span>Online</div>',
        unsafe_allow_html=True,
    )

# -------------------------------------------------------------------- header
if skardu_weather:
    _chip = (
        f'<div class="weather-chip">{CLOUD_SVG}'
        f'<span class="place">Skardu</span><span class="sep"></span>'
        f'<span class="temp">{round(skardu_weather["temperature_c"])}°C'
        f"</span></div>"
    )
else:
    _chip = ""
st.markdown(
    f"""
    <div class="topbar">
        <div>
            <h1>GB Tourism Chatbot</h1>
            <div class="rule"></div>
            <p>Your Smart Travel Guide to Gilgit-Baltistan</p>
        </div>
        {_chip}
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
        if st.button("Listen", key=f"btn_{key}",
                     icon=":material/volume_up:"):
            try:
                with st.spinner("Preparing audio..."):
                    st.audio(voice.synthesize(text), format="audio/mp3")
            except Exception:
                st.info("Voice playback is unavailable right now.")


# ---------------------------------------------------------------------- chat
for _i, message in enumerate(st.session_state.messages):
    with st.chat_message(message["role"]):
        if message["role"] == "assistant":
            st.markdown(
                f"""
                <div class="assistant-head">
                    <div class="avatar">{MOUNTAINS_SMALL_SVG}</div>
                    <div>
                        <div class="name">GB Tourism AI Assistant</div>
                        <div class="when">{message.get('when', 'Just now')}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        st.markdown(message["content"])
        if message["role"] == "assistant":
            listen_button(message["content"], key=f"listen_{_i}")
if st.session_state.get("autoplay_audio"):
    st.audio(st.session_state.pop("autoplay_audio"),
             format="audio/mp3", autoplay=True)

# --------------------------------------------------------- suggestion chips
SUGGESTIONS = [
    (":material/cloud:", "Live weather in Skardu",
     "What is the live weather in Skardu today?"),
    (":material/alt_route:", "Road status today",
     "What is the latest road status and news in "
     "Gilgit-Baltistan today?"),
    (":material/landscape:", "Best places in Hunza",
     "Which places should I visit in Hunza?"),
]
chip_cols = st.columns([1.15, 1.0, 1.15, 1.1])
for _index, (_icon, _label, _chip_question) in enumerate(SUGGESTIONS):
    with chip_cols[_index]:
        with st.container(key=f"suggestion_{_index}"):
            if st.button(_label, key=f"btn_suggestion_{_index}", icon=_icon):
                queue(_chip_question)

# ------------------------------------------------------------- voice input
# Newer Streamlit puts the microphone inside the chat pill itself
# (accept_audio), exactly like the draft. Older versions fall back to
# a small recorder above the input so voice input never disappears.
_chat_params = inspect.signature(st.chat_input).parameters
_supports_chat_audio = "accept_audio" in _chat_params

voice_question = None
if not _supports_chat_audio:
    with st.expander("🎤 Ask by voice (microphone)"):
        _audio = st.audio_input("Record your question",
                                label_visibility="collapsed")
        if _audio is not None:
            _audio_bytes = _audio.getvalue()
            _audio_id = hash(_audio_bytes)
            if st.session_state.get("last_audio_id") != _audio_id:
                st.session_state.last_audio_id = _audio_id
                try:
                    with st.spinner("Transcribing your voice..."):
                        voice_question = voice.transcribe(_audio_bytes)
                    if not voice_question:
                        st.info("Could not hear that clearly — "
                                "please try again.")
                except Exception:
                    st.info("Voice transcription is unavailable right "
                            "now. Please type your question instead.")

# ----------------------------------------------------------------- ask flow
_chat_kwargs = {"accept_audio": True} if _supports_chat_audio else {}
_chat_value = st.chat_input(
    "Ask anything about Gilgit-Baltistan...", **_chat_kwargs)

typed_question = None
if isinstance(_chat_value, str):
    typed_question = _chat_value
elif _chat_value is not None:
    typed_question = getattr(_chat_value, "text", None) or None
    _chat_audio = getattr(_chat_value, "audio", None)
    if _chat_audio is not None and not typed_question:
        try:
            with st.spinner("Transcribing your voice..."):
                voice_question = voice.transcribe(_chat_audio.getvalue())
            if not voice_question:
                st.info("Could not hear that clearly — please try again.")
        except Exception:
            st.info("Voice transcription is unavailable right now. "
                    "Please type your question instead.")

question = (typed_question or voice_question
            or st.session_state.pop("pending_question", None))

# Words that mean the user also wants travel advice, not only live data.
TRAVEL_INTENT_WORDS = (
    "plan", "itinerary", "hotel", "hotels", "visit", "places", "place",
    "budget", "trip", "tour", "stay", "food", "restaurant", "permit",
    "altitude", "culture", "history", "lake", "fort", "valley",
    "best time", "how to reach", "things to do", "sightseeing",
)

# LLM denial sentences that must never follow live data.
_DENIAL_RE = re.compile(
    r"[^.!?\n]*\b(?:don'?t|do not|cannot|can'?t|unable to)\b[^.!?\n]*"
    r"\b(?:real[- ]?time|live|current)\b[^.!?\n]*[.!?]",
    re.IGNORECASE,
)


def strip_live_denials(text):
    """Remove 'I don't have real-time data' sentences from an answer."""
    cleaned = _DENIAL_RE.sub("", text)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned or text


def weather_advice(w):
    """One short, honest tip derived from the live values themselves."""
    temp = w["temperature_c"]
    condition = (w["condition"] or "").lower()
    if "snow" in condition:
        return ("Snow is expected, so dress in warm layers and check "
                "road news before travelling.")
    if "rain" in condition or "drizzle" in condition:
        return ("Carry a waterproof jacket and check road news before "
                "travelling.")
    if temp is not None and temp <= 0:
        return ("It is below freezing, so dress in warm layers, "
                "especially in the morning and evening.")
    if temp is not None and temp <= 10:
        return "It is cold, so carry a warm jacket for mornings and evenings."
    if temp is not None and temp >= 30:
        return "It is hot, so carry water and sun protection."
    return "Conditions look comfortable for sightseeing."


if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.spinner("Searching travel information..."):
        try:
            is_weather = live_data.is_weather_question(question)
            is_road = live_data.is_road_question(question)
            wants_travel = any(
                w in question.lower() for w in TRAVEL_INTENT_WORDS)
            pure_live = (is_weather or is_road) and not wants_travel

            live_blocks = []
            advice = []
            if is_road:
                # Specific road named (KKH, Skardu road, ...) -> news
                # for that road only; otherwise GB-wide.
                road_key = live_data.detect_road(question)
                news = cached_road_news(
                    "" if road_key else
                    (live_data.detect_place(question) or ""),
                    road_key or "")
                if news:
                    live_blocks.append(live_data.road_news_markdown(news))
                else:
                    live_blocks.append(
                        "Live road news is unavailable right now. Please "
                        "confirm road status with official sources "
                        "(GBDMA / district administration / FWO / "
                        "National Highway Authority) before travelling.")
            if is_weather:
                place = live_data.detect_place(question) or "Skardu"
                w = cached_weather(place)
                if w:
                    live_blocks.append(live_data.weather_markdown(
                        w, cached_air(place)))
                    advice.append(weather_advice(w))
                else:
                    live_blocks.append(
                        "Live weather is unavailable right now; please "
                        "check again shortly.")

            if pure_live:
                # Live data only — no LLM answer, so nothing can
                # contradict the live values shown above it.
                answer = "\n\n---\n\n".join(live_blocks)
                if advice:
                    answer += "\n\n" + " ".join(advice)
            else:
                answer = pipeline.ask(question)
                if live_blocks:
                    answer = "\n\n---\n\n".join(
                        live_blocks + [strip_live_denials(answer)])
                    if advice:
                        answer += "\n\n" + " ".join(advice)

            st.session_state.messages.append({
                "role": "assistant",
                "content": answer,
                "when": datetime.now().strftime("%I:%M %p"),
            })
            if voice_answers:
                try:
                    st.session_state.autoplay_audio = voice.synthesize(answer)
                except Exception:
                    pass
            st.rerun()
        except Exception as error:
            st.error("An error occurred while generating the answer.")
            st.exception(error)
