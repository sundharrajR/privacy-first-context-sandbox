import pymupdf
from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sentence_transformers import SentenceTransformer

from database import init_db, get_db, DocumentChunk, AuditLog
from pii_scrubber import scrub_pii
from rag_engine import secure_rag_query

app = FastAPI(title="Privacy-First Enterprise Context Sandbox")

embedder = SentenceTransformer("BAAI/bge-small-en-v1.5")

VALID_ROLES = {"intern", "manager", "admin"}


class QueryRequest(BaseModel):
    question: str
    user_role: str


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/")
def health_check():
    return {"status": "online", "service": "Privacy-First Enterprise Context Sandbox"}


def extract_text(file_bytes: bytes, filename: str) -> str:
    lower_name = filename.lower()
    if lower_name.endswith(".pdf"):
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        return "\n".join(page.get_text() for page in doc)
    elif lower_name.endswith(".txt"):
        return file_bytes.decode("utf-8", errors="ignore")
    else:
        raise HTTPException(status_code=400, detail="Only .pdf and .txt files are supported.")


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    words = text.split()
    chunks = []
    for i in range(0, len(words), chunk_size - overlap):
        chunk = " ".join(words[i : i + chunk_size])
        if chunk.strip():
            chunks.append(chunk)
    return chunks


@app.post("/ingest")
async def ingest_document(
    file: UploadFile = File(...),
    clearance_level: str = Form(...),
    db: Session = Depends(get_db),
):
    role = clearance_level.strip().lower()
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="clearance_level must be intern, manager, or admin.")

    file_bytes = await file.read()
    raw_text = extract_text(file_bytes, file.filename)

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="Uploaded file contains no readable text.")

    # Replace existing chunks if the same filename is re-uploaded (prevents duplicate/mixed clearance leaks)
    deleted_count = db.query(DocumentChunk).filter(DocumentChunk.filename == file.filename).delete()

    scrub_result = scrub_pii(raw_text)
    clean_text = scrub_result["redacted_text"]

    chunks = chunk_text(clean_text)
    embeddings = embedder.encode(chunks).tolist()

    for chunk_str, vector in zip(chunks, embeddings):
        db.add(
            DocumentChunk(
                filename=file.filename,
                redacted_text=chunk_str,
                clearance_level=role,
                embedding=vector,
            )
        )

    action_note = f"Replaced {deleted_count} old chunks | " if deleted_count else ""
    log_details = (
        f"Ingested '{file.filename}' [Clearance: {role}] | {action_note}"
        f"Chunks: {len(chunks)} | PII Redacted: {scrub_result['redacted_count']} ({scrub_result['entity_breakdown']})"
    )
    db.add(AuditLog(action="INGEST_DOCUMENT", user_role="admin", details=log_details))
    db.commit()

    return {
        "status": "success",
        "filename": file.filename,
        "clearance_level": role,
        "chunks_stored": len(chunks),
        "pii_redacted_count": scrub_result["redacted_count"],
        "entity_breakdown": scrub_result["entity_breakdown"],
        "preview_redacted_text": clean_text[:600],
    }


@app.post("/query")
def query_sandbox(payload: QueryRequest, db: Session = Depends(get_db)):
    try:
        return secure_rag_query(
            question=payload.question,
            user_role=payload.user_role,
            embedder=embedder,
            db=db,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.delete("/vault")
def reset_vault(db: Session = Depends(get_db)):
    deleted_chunks = db.query(DocumentChunk).delete()
    db.add(
        AuditLog(
            action="VAULT_PURGED",
            user_role="admin",
            details=f"Purged all {deleted_chunks} indexed chunks from vector store.",
        )
    )
    db.commit()
    return {"status": "purged", "deleted_chunks": deleted_chunks}


@app.get("/stats")
def get_system_stats(db: Session = Depends(get_db)):
    return {
        "total_chunks": db.query(DocumentChunk).count(),
        "by_clearance": {
            "intern": db.query(DocumentChunk).filter(DocumentChunk.clearance_level == "intern").count(),
            "manager": db.query(DocumentChunk).filter(DocumentChunk.clearance_level == "manager").count(),
            "admin": db.query(DocumentChunk).filter(DocumentChunk.clearance_level == "admin").count(),
        },
        "blocked_events": db.query(AuditLog).filter(AuditLog.action == "GUARDRAIL_BLOCKED").count(),
        "total_events": db.query(AuditLog).count(),
    }


@app.get("/logs")
def get_audit_logs(db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(50).all()
    return [
        {
            "id": log.id,
            "timestamp": log.timestamp.isoformat(),
            "action": log.action,
            "user_role": log.user_role,
            "details": log.details,
        }
        for log in logs
    ]