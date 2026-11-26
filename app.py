import html
import re
import streamlit as st
import requests
import pandas as pd

API_BASE = "http://127.0.0.1:8000"

st.set_page_config(
    page_title="Context Sandbox",
    layout="wide",
    initial_sidebar_state="expanded",
)

if "active_role" not in st.session_state:
    st.session_state["active_role"] = "admin"

# --- REFINED CARBON & COBALT DESIGN SYSTEM ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        color: #F4F4F5;
    }

    #MainMenu, footer {visibility: hidden;}
    header {background: transparent !important;}

    .stApp {
        background-color: #09090B;
    }

    section[data-testid="stSidebar"] {
        background-color: #0C0C0F;
        border-right: 1px solid #27272A;
    }

    /* Header Bar */
    .top-bar {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding-bottom: 1.25rem;
        margin-bottom: 1.5rem;
        border-bottom: 1px solid #27272A;
    }
    .app-title {
        font-size: 1.25rem;
        font-weight: 600;
        letter-spacing: -0.02em;
        color: #F4F4F5;
    }
    .app-sub {
        font-size: 0.82rem;
        color: #A1A1AA;
        margin-top: 2px;
    }
    .conn-badge {
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.75rem;
        padding: 4px 10px;
        border-radius: 6px;
        border: 1px solid #27272A;
        background-color: #121215;
    }

    /* Flat Architectural Metric Cards */
    .metric-box {
        background-color: #121215;
        border: 1px solid #27272A;
        border-radius: 8px;
        padding: 1rem 1.15rem;
    }
    .metric-label {
        font-size: 0.75rem;
        color: #A1A1AA;
        font-weight: 500;
        margin-bottom: 6px;
    }
    .metric-num {
        font-family: 'JetBrains Mono', monospace;
        font-size: 1.5rem;
        font-weight: 600;
        color: #F4F4F5;
    }

    /* Sanitized Output Container */
    .code-surface {
        background-color: #121215;
        border: 1px solid #27272A;
        border-radius: 8px;
        padding: 1rem 1.15rem;
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.82rem;
        line-height: 1.6;
        color: #E4E4E7;
        white-space: pre-wrap;
        max-height: 320px;
        overflow-y: auto;
    }
    .redacted-tag {
        background-color: rgba(239, 68, 68, 0.14);
        color: #FCA5A5;
        border: 1px solid rgba(239, 68, 68, 0.35);
        padding: 1px 5px;
        border-radius: 4px;
        font-size: 0.76rem;
        font-family: 'JetBrains Mono', monospace;
    }

    /* Blocked Alert Surface */
    .blocked-surface {
        background-color: #121215;
        border: 1px solid #27272A;
        border-left: 3px solid #EF4444;
        border-radius: 8px;
        padding: 1.1rem 1.25rem;
        margin-top: 0.75rem;
        font-size: 0.9rem;
        color: #FCA5A5;
    }

    /* Clean Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 24px;
        border-bottom: 1px solid #27272A;
        background-color: transparent;
        padding: 0;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: transparent;
        border: none;
        padding: 10px 4px;
        color: #A1A1AA;
        font-size: 0.88rem;
        font-weight: 500;
    }
    .stTabs [aria-selected="true"] {
        color: #F4F4F5 !important;
        border-bottom: 2px solid #3B82F6 !important;
    }

    /* Primary Button Override */
    .stButton > button[kind="primary"] {
        background-color: #3B82F6;
        color: #FFFFFF;
        border: none;
        border-radius: 6px;
        font-weight: 500;
        padding: 0.45rem 1rem;
    }
    .stButton > button[kind="primary"]:hover {
        background-color: #2563EB;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def highlight_redactions_html(text: str) -> str:
    safe = html.escape(text)
    return re.sub(r"(\[REDACTED_[A-Z_]+\])", r'<span class="redacted-tag">\1</span>', safe)


def style_markdown_redactions(text: str) -> str:
    return re.sub(r"(\[REDACTED_[A-Z_]+\])", r"`\1`", text)


def get_live_stats():
    try:
        res = requests.get(f"{API_BASE}/stats", timeout=2)
        if res.status_code == 200:
            return True, res.json()
    except Exception:
        pass
    return False, None


online, stats = get_live_stats()

scope_map = {
    "intern": ["intern"],
    "manager": ["intern", "manager"],
    "admin": ["intern", "manager", "admin"],
}

# --- SIDEBAR: SYSTEM CONFIGURATION & VAULT MAINTENANCE ---
with st.sidebar:
    st.markdown("#### Access Policy")
    st.caption(f"Current Session: {st.session_state['active_role'].capitalize()}")
    st.caption(f"Permitted Scopes: {', '.join(scope_map[st.session_state['active_role']])}")
    st.divider()

    st.markdown("#### System Configuration")
    st.caption("PII Engine: Presidio + Custom NER")
    st.caption("Embedding Model: BAAI/bge-small-en-v1.5")
    st.caption("Vector Store: PostgreSQL 17 + pgvector")
    st.caption("Inference: Groq (llama-3.3-70b-versatile)")
    st.divider()

    st.markdown("#### Vault Maintenance")
    if st.button("Purge Vector Vault", use_container_width=True):
        if online:
            requests.delete(f"{API_BASE}/vault")
            st.session_state.pop("last_ingest", None)
            st.session_state.pop("last_query", None)
            st.rerun()

# --- HEADER ---
badge_color = "#10B981" if online else "#EF4444"
badge_text = "API Connected" if online else "API Disconnected"

st.markdown(
    f"""
    <div class="top-bar">
        <div>
            <div class="app-title">Context Sandbox</div>
            <div class="app-sub">Zero-Egress PII Sanitization & Role-Based Retrieval</div>
        </div>
        <div class="conn-badge" style="color:{badge_color};">● {badge_text}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if not online:
    st.error("FastAPI backend is unreachable at http://127.0.0.1:8000. Start it with: uvicorn main:app --reload")
    st.stop()

# --- LIVE DATABASE TELEMETRY ---
m1, m2, m3, m4 = st.columns(4)
with m1:
    st.markdown(
        f'<div class="metric-box"><div class="metric-label">Indexed Chunks</div><div class="metric-num">{stats["total_chunks"]}</div></div>',
        unsafe_allow_html=True,
    )
with m2:
    st.markdown(
        f'<div class="metric-box"><div class="metric-label">Intern / Manager / Admin</div><div class="metric-num">{stats["by_clearance"]["intern"]} / {stats["by_clearance"]["manager"]} / {stats["by_clearance"]["admin"]}</div></div>',
        unsafe_allow_html=True,
    )
with m3:
    st.markdown(
        f'<div class="metric-box"><div class="metric-label">Blocked Injections</div><div class="metric-num">{stats["blocked_events"]}</div></div>',
        unsafe_allow_html=True,
    )
with m4:
    st.markdown(
        f'<div class="metric-box"><div class="metric-label">Audit Records</div><div class="metric-num">{stats["total_events"]}</div></div>',
        unsafe_allow_html=True,
    )

st.markdown("<div style='height: 16px;'></div>", unsafe_allow_html=True)

# --- WORKSPACE TABS ---
tab_ingest, tab_query, tab_logs = st.tabs(["Document Ingestion", "Query Sandbox", "Audit Log"])

# 1. INGESTION
with tab_ingest:
    col_form, col_out = st.columns([1, 1.4], gap="large")

    with col_form:
        uploaded_file = st.file_uploader("Upload Document (.pdf, .txt)", type=["pdf", "txt"])
        clearance = st.selectbox(
            "Classification Level",
            ["intern", "manager", "admin"],
            format_func=lambda r: r.capitalize(),
        )
        run_ingest = st.button("Sanitize & Index", type="primary")

    with col_out:
        if run_ingest:
            if uploaded_file is None:
                st.warning("Select a file before indexing.")
            else:
                with st.spinner("Redacting PII and generating embeddings..."):
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                    res = requests.post(f"{API_BASE}/ingest", files=files, data={"clearance_level": clearance})

                    if res.status_code == 200:
                        st.session_state["last_ingest"] = res.json()
                        st.rerun()
                    else:
                        st.error(res.json().get("detail", "Ingestion failed."))

        if "last_ingest" in st.session_state:
            data = st.session_state["last_ingest"]
            st.caption(
                f"Indexed {data['filename']} ({data['clearance_level']}) — "
                f"{data['chunks_stored']} chunks, {data['pii_redacted_count']} PII entities redacted"
            )
            if data["entity_breakdown"]:
                summary = " · ".join(f"{k}: {v}" for k, v in data["entity_breakdown"].items())
                st.caption(f"Breakdown: {summary}")
            st.markdown(
                f'<div class="code-surface">{highlight_redactions_html(data["preview_redacted_text"])}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.caption("Sanitized output will appear here after indexing a document.")

# 2. QUERY SANDBOX
with tab_query:
    q_col1, q_col2 = st.columns([3, 1], gap="medium")
    with q_col1:
        question = st.text_input(
            "Enterprise Query",
            placeholder="Enter a question against authorized documents...",
        )
    with q_col2:
        active_role = st.selectbox(
            "Querying As Role",
            ["intern", "manager", "admin"],
            key="active_role",
            format_func=lambda r: r.capitalize(),
        )

    st.caption(f"Permitted clearance scopes for {active_role.capitalize()}: {', '.join(scope_map[active_role])}")
    run_query = st.button("Run Query", type="primary")

    if run_query:
        if not question.strip():
            st.warning("Enter a query.")
        else:
            with st.spinner("Evaluating policy and retrieving context..."):
                res = requests.post(
                    f"{API_BASE}/query",
                    json={"question": question, "user_role": active_role},
                )
                if res.status_code == 200:
                    st.session_state["last_query"] = res.json()
                    st.rerun()
                else:
                    try:
                        err = res.json().get("detail", "Query failed.")
                    except Exception:
                        err = res.text or "Backend error."
                    st.error(err)

    if "last_query" in st.session_state:
        q_data = st.session_state["last_query"]
        if q_data["status"] == "blocked":
            st.markdown(
                f'<div class="blocked-surface">{html.escape(q_data["answer"])}</div>',
                unsafe_allow_html=True,
            )
        elif q_data["status"] == "restricted":
            st.warning(q_data["answer"])
        else:
            with st.container(border=True):
                st.markdown(style_markdown_redactions(q_data["answer"]))
            if q_data["sources"]:
                unique_sources = sorted(set(f"{s['filename']} [{s['clearance']}]" for s in q_data["sources"]))
                st.caption(f"Sources: {', '.join(unique_sources)}")

# 3. AUDIT LOG
with tab_logs:
    logs_res = requests.get(f"{API_BASE}/logs", timeout=3)
    if logs_res.status_code == 200:
        logs = logs_res.json()
        if logs:
            df = pd.DataFrame(logs)
            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "id": st.column_config.NumberColumn("ID", width="small"),
                    "timestamp": st.column_config.TextColumn("Timestamp (UTC)", width="medium"),
                    "action": st.column_config.TextColumn("Action", width="medium"),
                    "user_role": st.column_config.TextColumn("Role", width="small"),
                    "details": st.column_config.TextColumn("Details", width="large"),
                },
            )
        else:
            st.caption("No events recorded in the audit log yet.")