import sys
import os


sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st
from src.agent import run_agent

st.set_page_config(
    page_title="MIT Course Planning Assistant",
    page_icon="🎓",
    layout="wide",
)


def inject_css():
    st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,300;0,400;0,600;0,700;1,400;1,600&family=JetBrains+Mono:ital,wght@0,300;0,400;0,500;0,700;1,400&family=DM+Sans:opsz,wght@9..40,300;9..40,400;9..40,500&display=swap');

    /* ── Variables ─────────────────────────────────── */
    :root {
        --bg:          #07070e;
        --bg-surf:     #0d0d1a;
        --bg-elev:     #131325;
        --bg-card:     #191933;
        --gold:        #c9a84c;
        --gold-glow:   rgba(201,168,76,0.14);
        --gold-warm:   #e8c76d;
        --text:        #ede8df;
        --text-dim:    #9d97a0;
        --text-muted:  #4e4a5e;
        --border:      rgba(201,168,76,0.10);
        --border-act:  rgba(201,168,76,0.42);
        --ok:          #5cb87e;
        --warn:        #e8a838;
        --err:         #e05c5c;
        --inf:         #5b9bd5;
        --f-serif:     'Cormorant Garamond', Georgia, serif;
        --f-mono:      'JetBrains Mono', 'Courier New', monospace;
        --f-ui:        'DM Sans', system-ui, sans-serif;
    }

    /* ── Global ────────────────────────────────────── */
    .stApp {
        background-color: var(--bg) !important;
        background-image:
            radial-gradient(ellipse 80% 50% at 15% 60%, rgba(201,168,76,0.04) 0%, transparent 70%),
            radial-gradient(ellipse 60% 40% at 85% 15%, rgba(91,155,213,0.03) 0%, transparent 70%),
            url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='32' height='32'%3E%3Ccircle cx='1' cy='1' r='0.7' fill='%23c9a84c' fill-opacity='0.055'/%3E%3C/svg%3E");
        font-family: var(--f-ui);
        color: var(--text);
    }

    /* hide streamlit chrome */
    #MainMenu, footer { visibility: hidden; }
    .stDeployButton, [data-testid="stToolbar"] { display: none !important; }
    [data-testid="stHeader"] { background: transparent !important; }

    /* ── Sidebar ───────────────────────────────────── */
    [data-testid="stSidebar"] {
        background: var(--bg-surf) !important;
        border-right: 1px solid var(--border) !important;
        position: relative;
    }
    [data-testid="stSidebar"] > div:first-child::before {
        content: '';
        display: block;
        width: 100%;
        height: 2px;
        background: linear-gradient(90deg, transparent 0%, var(--gold) 50%, transparent 100%);
        margin-bottom: 1.5rem;
    }
    [data-testid="stSidebar"] .stMarkdown h3 {
        font-family: var(--f-serif) !important;
        font-size: 1.05rem !important;
        font-weight: 600 !important;
        color: var(--gold) !important;
        letter-spacing: 0.04em !important;
        margin-bottom: 0.2rem !important;
    }
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] .stTextArea label,
    [data-testid="stSidebar"] .stSelectbox label,
    [data-testid="stSidebar"] .stSlider label {
        font-family: var(--f-mono) !important;
        font-size: 0.68rem !important;
        font-weight: 400 !important;
        letter-spacing: 0.14em !important;
        text-transform: uppercase !important;
        color: var(--text-dim) !important;
    }
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] .stMarkdown p {
        color: var(--text-dim) !important;
        font-size: 0.82rem !important;
        line-height: 1.65 !important;
    }
    [data-testid="stSidebar"] hr {
        border: none !important;
        border-top: 1px solid var(--border) !important;
        margin: 1.2rem 0 !important;
    }

    /* sidebar arch block */
    [data-testid="stSidebar"] .stMarkdown ul li {
        font-family: var(--f-mono) !important;
        font-size: 0.72rem !important;
        color: var(--text-dim) !important;
        line-height: 2 !important;
    }
    [data-testid="stSidebar"] .stMarkdown strong {
        color: var(--gold) !important;
        font-weight: 500 !important;
    }

    /* ── Main Container ────────────────────────────── */
    .main .block-container {
        padding-top: 1.8rem !important;
        padding-bottom: 3rem !important;
        max-width: 860px !important;
    }

    /* ── Custom Header ─────────────────────────────── */
    .hdr-wrap {
        margin-bottom: 2rem;
        padding-bottom: 1.4rem;
        border-bottom: 1px solid var(--border);
        position: relative;
    }
    .hdr-wrap::after {
        content: '';
        position: absolute;
        bottom: -1px; left: 0;
        width: 100px; height: 1px;
        background: var(--gold);
    }
    .hdr-title {
        font-family: var(--f-serif);
        font-size: 2.3rem;
        font-weight: 600;
        color: var(--text);
        margin: 0 0 0.2rem 0;
        line-height: 1.15;
        letter-spacing: 0.01em;
    }
    .hdr-title em { color: var(--gold); font-style: normal; }
    .hdr-tag {
        font-family: var(--f-mono);
        font-size: 0.66rem;
        color: var(--text-muted);
        letter-spacing: 0.22em;
        text-transform: uppercase;
    }
    .hdr-tag span { color: var(--gold); opacity: 0.75; }

    /* ── Chat messages ─────────────────────────────── */
    [data-testid="stChatMessage"] {
        background: transparent !important;
        border: none !important;
        animation: fadeUp 0.25s ease-out;
    }

    /* user bubble */
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        background: var(--bg-elev) !important;
        border: 1px solid var(--border) !important;
        border-left: 2px solid var(--gold) !important;
        border-radius: 0 8px 8px 0 !important;
        padding: 0.9rem 1.1rem !important;
        margin-left: 1.5rem !important;
    }

    /* assistant bubble */
    [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
        background: var(--bg-surf) !important;
        border: 1px solid var(--border) !important;
        border-radius: 8px !important;
        padding: 1rem 1.25rem !important;
    }

    [data-testid="stChatMessageContent"] p {
        font-family: var(--f-ui) !important;
        font-size: 0.92rem !important;
        line-height: 1.75 !important;
        color: var(--text) !important;
    }
    [data-testid="stChatMessageContent"] li {
        font-family: var(--f-ui) !important;
        font-size: 0.9rem !important;
        line-height: 1.8 !important;
        color: var(--text) !important;
    }
    [data-testid="stChatMessageContent"] strong {
        color: var(--gold-warm) !important;
        font-weight: 500 !important;
    }
    [data-testid="stChatMessageContent"] h1,
    [data-testid="stChatMessageContent"] h2,
    [data-testid="stChatMessageContent"] h3 {
        font-family: var(--f-serif) !important;
        color: var(--text) !important;
        letter-spacing: 0.02em !important;
    }

    /* avatar icons — user: gold, assistant: blue */
    [data-testid="stChatMessageAvatarUser"] {
        background: rgba(201,168,76,0.18) !important;
        border: 1.5px solid var(--gold) !important;
        border-radius: 6px !important;
        box-shadow: 0 0 10px rgba(201,168,76,0.30) !important;
        color: var(--gold) !important;
    }
    [data-testid="stChatMessageAvatarAssistant"] {
        background: rgba(91,155,213,0.15) !important;
        border: 1.5px solid #5b9bd5 !important;
        border-radius: 6px !important;
        box-shadow: 0 0 10px rgba(91,155,213,0.25) !important;
        color: #5b9bd5 !important;
    }

    /* ── Chat Input ────────────────────────────────── */
    [data-testid="stChatInputContainer"] {
        background: var(--bg-elev) !important;
        border: 1px solid var(--border) !important;
        border-radius: 8px !important;
        transition: border-color 0.2s, box-shadow 0.2s;
    }
    [data-testid="stChatInputContainer"]:focus-within {
        border-color: var(--border-act) !important;
        box-shadow: 0 0 0 3px var(--gold-glow) !important;
    }
    [data-testid="stChatInputContainer"] textarea {
        background: transparent !important;
        color: var(--text) !important;
        font-family: var(--f-ui) !important;
        font-size: 0.88rem !important;
        caret-color: var(--gold) !important;
    }
    [data-testid="stChatInputContainer"] textarea::placeholder {
        color: var(--text-muted) !important;
        font-style: italic;
    }
    [data-testid="stChatInputSubmitButton"] button {
        color: var(--gold) !important;
        background: transparent !important;
        border: none !important;
    }
    [data-testid="stChatInputSubmitButton"] button:hover {
        color: var(--gold-warm) !important;
        background: var(--gold-glow) !important;
        border-radius: 4px !important;
    }

    /* ── Text Areas (sidebar) ──────────────────────── */
    .stTextArea textarea {
        background: var(--bg-elev) !important;
        border: 1px solid var(--border) !important;
        border-radius: 6px !important;
        color: var(--text) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.78rem !important;
        line-height: 1.7 !important;
        transition: border-color 0.18s;
    }
    .stTextArea textarea:focus {
        border-color: var(--border-act) !important;
        box-shadow: 0 0 0 2px var(--gold-glow) !important;
        outline: none !important;
    }
    .stTextArea textarea::placeholder {
        color: var(--text-muted) !important;
    }

    /* ── Selectbox ─────────────────────────────────── */
    .stSelectbox [data-baseweb="select"] > div {
        background: var(--bg-elev) !important;
        border: 1px solid var(--border) !important;
        border-radius: 6px !important;
        color: var(--text) !important;
        font-family: var(--f-ui) !important;
        font-size: 0.85rem !important;
        transition: border-color 0.18s;
    }
    .stSelectbox [data-baseweb="select"] > div:hover {
        border-color: var(--border-act) !important;
    }
    [data-baseweb="popover"] li {
        background: var(--bg-card) !important;
        color: var(--text) !important;
        font-family: var(--f-ui) !important;
        font-size: 0.85rem !important;
    }
    [data-baseweb="popover"] li:hover {
        background: var(--bg-elev) !important;
        color: var(--gold) !important;
    }

    /* ── Slider ────────────────────────────────────── */
    [data-baseweb="slider"] [role="slider"] {
        background: var(--gold) !important;
        border-color: var(--gold) !important;
        box-shadow: 0 0 6px var(--gold-glow) !important;
    }
    [data-baseweb="slider"] [data-testid="stTickBar"] {
        color: var(--text-muted) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.68rem !important;
    }
    [data-baseweb="slider"] > div > div:first-child > div:first-child {
        background: linear-gradient(90deg, var(--gold), var(--gold-warm)) !important;
    }

    /* ── Button ────────────────────────────────────── */
    .stButton > button {
        background: transparent !important;
        border: 1px solid var(--border-act) !important;
        color: var(--gold) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.72rem !important;
        letter-spacing: 0.12em !important;
        text-transform: uppercase !important;
        border-radius: 4px !important;
        padding: 0.5rem 1.2rem !important;
        transition: all 0.18s !important;
    }
    .stButton > button:hover {
        background: var(--gold-glow) !important;
        border-color: var(--gold) !important;
        color: var(--gold-warm) !important;
        box-shadow: 0 0 10px var(--gold-glow) !important;
    }

    /* ── Expanders ─────────────────────────────────── */
    [data-testid="stExpander"] summary {
        background: var(--bg-elev) !important;
        border: 1px solid var(--border) !important;
        border-radius: 4px !important;
        color: var(--text-dim) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.74rem !important;
        letter-spacing: 0.06em !important;
        transition: border-color 0.18s, color 0.18s;
    }
    [data-testid="stExpander"] summary:hover {
        border-color: var(--border-act) !important;
        color: var(--gold) !important;
    }
    [data-testid="stExpander"] > div[data-testid="stExpanderDetails"] {
        background: var(--bg-card) !important;
        border: 1px solid var(--border) !important;
        border-top: none !important;
        border-radius: 0 0 4px 4px !important;
    }

    /* ── Status Alerts ─────────────────────────────── */
    [data-testid="stSuccess"] > div {
        background: rgba(92,184,126,0.08) !important;
        border: 1px solid rgba(92,184,126,0.28) !important;
        border-radius: 5px !important;
        color: var(--ok) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.78rem !important;
    }
    [data-testid="stWarning"] > div {
        background: rgba(232,168,56,0.08) !important;
        border: 1px solid rgba(232,168,56,0.28) !important;
        border-radius: 5px !important;
        color: var(--warn) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.78rem !important;
    }
    [data-testid="stError"] > div {
        background: rgba(224,92,92,0.08) !important;
        border: 1px solid rgba(224,92,92,0.28) !important;
        border-radius: 5px !important;
        color: var(--err) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.78rem !important;
    }
    [data-testid="stInfo"] > div {
        background: rgba(91,155,213,0.08) !important;
        border: 1px solid rgba(91,155,213,0.28) !important;
        border-radius: 5px !important;
        color: var(--inf) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.78rem !important;
    }

    /* ── Spinner ───────────────────────────────────── */
    .stSpinner > div > div {
        border-top-color: var(--gold) !important;
    }

    /* ── Inline code & blockquote ──────────────────── */
    code {
        background: var(--bg-elev) !important;
        border: 1px solid var(--border) !important;
        color: var(--gold-warm) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.78em !important;
        border-radius: 3px !important;
        padding: 0.1em 0.35em !important;
    }
    blockquote {
        border-left: 2px solid var(--gold) !important;
        background: var(--bg-elev) !important;
        padding: 0.5rem 0.9rem !important;
        margin: 0.4rem 0 !important;
        border-radius: 0 4px 4px 0 !important;
    }
    blockquote p {
        color: var(--text-dim) !important;
        font-family: var(--f-mono) !important;
        font-size: 0.76rem !important;
        line-height: 1.6 !important;
        margin: 0 !important;
    }

    /* ── Scrollbar ─────────────────────────────────── */
    ::-webkit-scrollbar { width: 4px; height: 4px; }
    ::-webkit-scrollbar-track { background: var(--bg); }
    ::-webkit-scrollbar-thumb { background: rgba(201,168,76,0.35); border-radius: 2px; }
    ::-webkit-scrollbar-thumb:hover { background: var(--gold); }

    /* ── Animations ────────────────────────────────── */
    @keyframes fadeUp {
        from { opacity: 0; transform: translateY(6px); }
        to   { opacity: 1; transform: translateY(0);   }
    }
    @keyframes shimmer {
        0%   { background-position: -200% center; }
        100% { background-position:  200% center; }
    }

    /* Spinner pulse */
    .stSpinner {
        animation: fadeUp 0.3s ease-out;
    }

    /* ── Divider ───────────────────────────────────── */
    hr {
        border: none !important;
        border-top: 1px solid var(--border) !important;
        margin: 1rem 0 !important;
    }

    /* ── Source card (inside expanders) ────────────── */
    .src-card {
        background: var(--bg-elev);
        border: 1px solid var(--border);
        border-radius: 6px;
        padding: 0.7rem 0.9rem;
        margin-bottom: 0.6rem;
    }
    .src-card .src-title {
        font-family: var(--f-serif);
        font-size: 0.96rem;
        font-weight: 600;
        color: var(--text);
        margin-bottom: 0.15rem;
    }
    .src-card .src-meta {
        font-family: var(--f-mono);
        font-size: 0.68rem;
        color: var(--text-muted);
        letter-spacing: 0.06em;
        margin-bottom: 0.4rem;
    }
    .src-card .src-preview {
        font-family: var(--f-mono);
        font-size: 0.74rem;
        color: var(--text-dim);
        line-height: 1.55;
        border-left: 2px solid var(--gold);
        padding-left: 0.6rem;
        margin-top: 0.35rem;
    }
    </style>
    """, unsafe_allow_html=True)


inject_css()


st.markdown("""
<div class="hdr-wrap">
  <div class="hdr-title"><em>MIT</em> Course Planning Assistant</div>
  <div class="hdr-tag">Agentic RAG &nbsp;<span>·</span>&nbsp; EECS Catalog &nbsp;<span>·</span>&nbsp; Purple Merit Assessment</div>
</div>
""", unsafe_allow_html=True)


with st.sidebar:
    st.markdown("""
    <div style="font-family:'Cormorant Garamond',serif;font-size:1.35rem;font-weight:600;
                color:#c9a84c;letter-spacing:0.04em;margin-bottom:0.1rem;">
        Student Profile
    </div>
    <div style="font-family:'JetBrains Mono',monospace;font-size:0.62rem;color:#4e4a5e;
                letter-spacing:0.2em;text-transform:uppercase;margin-bottom:1.4rem;">
        Contextual Preferences
    </div>
    """, unsafe_allow_html=True)

    completed_courses_input = st.text_area(
        "Completed Courses",
        placeholder="Enter course codes, one per line:\n6.0001\n18.01\n18.02\n6.042J",
        help="MIT course codes you have completed, one per line.",
        height=120,
    )

    target_major = st.selectbox(
        "Target Program",
        options=[
            "Not specified",
            "6-2 (EECS)",
            "6-3 (CS & Engineering)",
            "6-4 (CS, AI & Decision Making)",
        ],
        index=0,
    )

    target_term = st.selectbox(
        "Planning For",
        options=[
            "Not specified",
            "Spring 2026",
            "Fall 2026",
            "Spring 2027",
            "Fall 2027",
            "Spring 2028",
        ],
        index=0,
    )

    max_courses = st.slider("Max Courses per Term", min_value=1, max_value=6, value=4)
    semesters_remaining = st.slider("Semesters Remaining", min_value=1, max_value=8, value=4)

    st.divider()

    st.markdown("""
    <div style="font-family:'Cormorant Garamond',serif;font-size:0.9rem;font-weight:600;
                color:#c9a84c;letter-spacing:0.06em;margin-bottom:0.6rem;">
        Architecture
    </div>
    <div style="font-family:'JetBrains Mono',monospace;font-size:0.7rem;color:#9d97a0;
                line-height:2;background:#191933;border:1px solid rgba(201,168,76,0.10);
                border-radius:6px;padding:0.8rem 0.9rem;">
        <span style="color:#c9a84c;">Graph</span> &nbsp;6-node LangGraph<br>
        01 &nbsp;Intake<br>
        02 &nbsp;Catalog Retriever (FAISS + MMR)<br>
        03 &nbsp;Planner<br>
        04 &nbsp;Verifier (3-layer)<br>
        05 &nbsp;Finalize<br>
        06 &nbsp;Suggest Advisor<br>
        <br>
        <span style="color:#c9a84c;">Embed</span> &nbsp;BAAI/bge-base-en-v1.5<br>
        <span style="color:#c9a84c;">Guard</span> &nbsp;Score · Sufficiency · Grounded
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    if st.button("Clear Conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.conversation_history = []
        st.rerun()


if "messages" not in st.session_state:
    st.session_state.messages = []
if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = []
if "thread_counter" not in st.session_state:
    st.session_state.thread_counter = 0


for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("sources"):
            with st.expander(f"Sources  ·  {len(msg['sources'])} chunks retrieved"):
                for i, src in enumerate(msg["sources"], 1):
                    title   = src.get("title", "Unknown")
                    chunk   = src.get("chunk_id", "N/A")
                    dtype   = src.get("doc_type", "")
                    section = src.get("section", "")
                    preview = src.get("preview", "")
                    st.markdown(
                        f'<div class="src-card">'
                        f'  <div class="src-title">{i}. {title}</div>'
                        f'  <div class="src-meta">{chunk} &nbsp;·&nbsp; {dtype} &nbsp;·&nbsp; {section}</div>'
                        f'  <div class="src-preview">{preview}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )


if user_input := st.chat_input("Ask about courses, prerequisites, or degree planning..."):

    context_parts = []
    if completed_courses_input.strip():
        courses = [c.strip() for c in completed_courses_input.strip().split("\n") if c.strip()]
        if courses:
            context_parts.append(f"I have completed: {', '.join(courses)}.")
    if target_major != "Not specified":
        context_parts.append(f"I am pursuing {target_major}.")
    if target_term != "Not specified":
        context_parts.append(f"I am planning for {target_term}.")
    context_parts.append(f"I want at most {max_courses} courses per term.")
    context_parts.append(f"I have {semesters_remaining} semesters remaining.")

    full_query = user_input
    if context_parts:
        full_query = f"{user_input}\n\nContext: {' '.join(context_parts)}"


    with st.chat_message("user"):
        st.markdown(user_input)

    st.session_state.messages.append({"role": "user", "content": user_input})
    st.session_state.conversation_history.append({"role": "user", "content": full_query})


    with st.chat_message("assistant"):
        with st.spinner("Searching catalog and analysing prerequisites…"):
            try:
                st.session_state.thread_counter += 1
                result = run_agent(
                    user_message=full_query,
                    conversation_history=st.session_state.conversation_history[:-1],
                    thread_id=f"thread-{st.session_state.thread_counter}",
                )

                response       = result.get("final_response") or "I encountered an error processing your request."
                status         = result.get("verification_status") or "PASS"
                retrieved_docs = result.get("retrieved_docs", [])

                st.markdown(response)


                sources_meta = []
                if retrieved_docs:
                    with st.expander(f"Sources  ·  {len(retrieved_docs)} documents retrieved"):
                        for i, doc in enumerate(retrieved_docs, 1):
                            meta    = doc.metadata
                            title   = meta.get("page_title", meta.get("section_heading", "Unknown"))
                            chunk   = meta.get("chunk_id", "N/A")
                            dtype   = meta.get("doc_type", meta.get("document_type", ""))
                            section = meta.get("section", "")
                            url     = meta.get("source_url", "")
                            preview = doc.page_content[:300]

                            url_part = f'<a href="{url}" style="font-family:var(--f-mono,monospace);font-size:0.68rem;color:#5b9bd5;">{url}</a><br>' if url else ""
                            st.markdown(
                                f'<div class="src-card">'
                                f'  <div class="src-title">{i}. {title}</div>'
                                f'  <div class="src-meta">{chunk} &nbsp;·&nbsp; {dtype} &nbsp;·&nbsp; {section}</div>'
                                f'  {url_part}'
                                f'  <div class="src-preview">{preview}…</div>'
                                f'</div>',
                                unsafe_allow_html=True,
                            )

                            sources_meta.append({
                                "title": title, "chunk_id": chunk,
                                "doc_type": dtype, "section": section, "preview": preview,
                            })


                if status == "PASS":
                    st.success("✓ PASS — all claims are citation-backed")
                elif status == "REVISED":
                    st.warning("~ REVISED — plan was corrected by verifier feedback")
                elif status == "ESCALATED":
                    st.error("✗ ESCALATED — referred to advisor (could not fully verify)")
                elif status == "CLARIFICATION":
                    st.info("? Clarification needed before planning can proceed")


                rq = result.get("retrieval_queries", [])
                if rq:
                    with st.expander("Retrieval queries used"):
                        for q in rq:
                            st.markdown(f"- `{q}`")

            except Exception as exc:
                response = (
                    f"**Error:** {exc}\n\n"
                    "Make sure:\n"
                    "1. LM Studio is running with a loaded model\n"
                    "2. The FAISS index has been built: `python scripts/ingest.py`"
                )
                sources_meta = []
                st.error(response)

    st.session_state.messages.append({
        "role": "assistant",
        "content": response,
        "sources": sources_meta,
    })
    st.session_state.conversation_history.append({"role": "assistant", "content": response})
