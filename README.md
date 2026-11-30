# Privacy-First Enterprise Context Sandbox (Zero-Egress RAG + RBAC Guardrails)

An enterprise-grade Retrieval-Augmented Generation (RAG) and compliance governance sandbox designed to prevent sensitive PII leakage and unauthorized data access across internal AI workflows.

## Architecture & Security Controls

1. **Zero-Egress Local PII Scrubbing (`Microsoft Presidio`=(software development kit , detects, classifies, and redacts sensitive data and PII) + `spaCy`=(python lib for NLP)):**
   - Extracts text from `.pdf` and `.txt` documents locally via `PyMuPDF`=(python lib for read,extract,edit,render pdf).
   - Detects and masks `PERSON`, `EMAIL_ADDRESS`, `PHONE_NUMBER`, `CREDIT_CARD`, `US_SSN`, and `IP_ADDRESS` on local CPU before chunking, vectorization, or external LLM exposure.
2. **Pre-Filtered Role-Based Vector Retrieval (`PostgreSQL 17` + `pgvector`= extension for postgreSQL):**
   - Generates 384-dimensional local embeddings via `BAAI/bge-small-en-v1.5`.
   - Enforces hierarchical Role-Based Access Control (`intern` -> `manager` -> `admin`) at the SQL query layer *prior* to cosine similarity search (`<=>`).
3. **Input Guardrails & Audit Logging (`FastAPI` + `SQLAlchemy`):**
   - Blocks prompt-injection and privilege-escalation attempts before database execution.
   - Records every document ingestion, authorized query, unauthorized access block, and guardrail trigger in an immutable `audit_logs` table.

## Project Structure

```text
context-sandbox/
├── docker-compose.yml   # PostgreSQL 17 + pgvector container
├── requirements.txt     # Python dependencies
├── database.py          # SQLAlchemy schema & pgvector initialization
├── pii_scrubber.py      # Microsoft Presidio local PII detection & redaction
├── rag_engine.py        # Input guardrails, RBAC vector search & Groq LLM inference
├── main.py              # FastAPI REST endpoints (/ingest, /query, /logs)
└── app.py               # Streamlit interactive demo dashboard

Tech Stack

Backend: Python 3.10, FastAPI, Uvicorn, SQLAlchemy

Database: PostgreSQL 17 + pgvector (Docker)

Privacy & Embeddings: Microsoft Presidio, spaCy (en_core_web_lg), HuggingFace sentence-transformers (BAAI/bge-small-en-v1.5), PyMuPDF

Inference & UI: Groq (llama-3.3-70b-versatile), Streamlit

Quickstart

:: 1. Start PostgreSQL + pgvector container
docker compose up -d

:: 2. Create virtual environment & install dependencies
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
python -m spacy download en_core_web_lg

:: 3. Configure environment variable
echo GROQ_API_KEY=your_groq_api_key > .env

:: 4. Start FastAPI backend & Streamlit dashboard (in separate terminals)
uvicorn main:app --reload
streamlit run app.py

