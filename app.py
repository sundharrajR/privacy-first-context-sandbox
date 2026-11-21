import streamlit as st
import requests
import pandas as pd

API_BASE = "http://127.0.0.1:8000"

st.set_page_config(page_title="Enterprise Context Sandbox", layout="wide")
st.title("Privacy-First Enterprise Context Sandbox")
st.caption("Zero-Egress Local PII Redaction + Role-Based Vector Retrieval + Compliance Audit Trail")

tab1, tab2, tab3 = st.tabs(["1. Secure Document Ingestion", "2. Role-Based AI Sandbox", "3. Compliance Audit Logs"])

# --- TAB 1: INGESTION ---
with tab1:
    st.subheader("Upload & Redact Enterprise Documents")
    uploaded_file = st.file_uploader("Upload a confidential .txt or .pdf file", type=["txt", "pdf"])
    clearance = st.selectbox("Assign Document Security Clearance", ["intern", "manager", "admin"])

    if st.button("Scrub PII & Ingest into Vector DB", type="primary"):
        if uploaded_file is None:
            st.warning("Please upload a file first.")
        else:
            with st.spinner("Running local Microsoft Presidio PII scrubber & generating embeddings..."):
                files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                data = {"clearance_level": clearance}
                res = requests.post(f"{API_BASE}/ingest", files=files, data=data)

                if res.status_code == 200:
                    result = res.json()
                    st.success(f"Ingested '{result['filename']}' under [{result['clearance_level'].upper()}] clearance!")
                    col1, col2 = st.columns(2)
                    col1.metric("Chunks Stored in pgvector", result["chunks_stored"])
                    col2.metric("PII Entities Redacted Locally", result["pii_redacted_count"])

                    if result["entity_breakdown"]:
                        st.write("**Redacted Entity Breakdown:**", result["entity_breakdown"])

                    st.text_area("Sanitized Text Stored in Database (Zero Raw PII):", result["preview_redacted_text"], height=200)
                else:
                    st.error(res.json().get("detail", "Ingestion failed."))

# --- TAB 2: ROLE-BASED QUERY ---
with tab2:
    st.subheader("Query Sandbox with Active Role Enforcement")
    active_role = st.radio(
        "Simulate Logged-In Employee Role:",
        ["intern", "manager", "admin"],
        horizontal=True,
    )
    question = st.text_input("Ask a question about company documents:", placeholder="e.g., Who approved the Q4 budget and what is their contact?")

    if st.button("Ask Sandbox AI", type="primary"):
        if not question.strip():
            st.warning("Enter a question first.")
        else:
            with st.spinner(f"Enforcing {active_role.upper()} RBAC policies & querying..."):
                res = requests.post(
                    f"{API_BASE}/query",
                    json={"question": question, "user_role": active_role},
                )
                if res.status_code == 200:
                    data = res.json()
                    if data["status"] == "blocked":
                        st.error(data["answer"])
                    elif data["status"] == "restricted":
                        st.warning(data["answer"])
                    else:
                        st.info(data["answer"])

                    st.caption(f"Allowed Clearances for {active_role.upper()}: {', '.join(data['allowed_clearances'])}")
                    if data["sources"]:
                        st.write("**Retrieved Sources:**", data["sources"])
                else:
                    st.error(res.json().get("detail", "Query failed."))

# --- TAB 3: AUDIT LOGS ---
with tab3:
    st.subheader("Immutable Security & Compliance Audit Trail")
    if st.button("Refresh Logs"):
        st.rerun()

    try:
        logs_res = requests.get(f"{API_BASE}/logs")
        if logs_res.status_code == 200:
            logs_data = logs_res.json()
            if logs_data:
                df = pd.DataFrame(logs_data)
                st.dataframe(df, use_container_width=True)
            else:
                st.info("No audit logs recorded yet.")
    except Exception:
        st.error("Backend API is offline. Start FastAPI with 'uvicorn main:app --reload'.")