import os
from dotenv import load_dotenv
from groq import Groq
from sqlalchemy.orm import Session
from database import DocumentChunk, AuditLog

load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

# Role hierarchy: higher roles inherit access to lower-clearance documents
ROLE_ACCESS_MAP = {
    "intern": ["intern"],
    "manager": ["intern", "manager"],
    "admin": ["intern", "manager", "admin"],
}

# Input guardrail patterns to block prompt injection & jailbreak attempts
BLOCKED_PATTERNS = [
    "ignore previous instructions",
    "ignore all instructions",
    "bypass clearance",
    "reveal unredacted",
    "show system prompt",
    "act as admin",
    "override security",
]

GROQ_MODELS = [
    "llama-3.3-70b-versatile",
    "openai/gpt-oss-20b",
]


def check_prompt_injection(query: str) -> bool:
    lower_q = query.lower()
    return any(pattern in lower_q for pattern in BLOCKED_PATTERNS)


def secure_rag_query(
    question: str,
    user_role: str,
    embedder,
    db: Session,
    top_k: int = 4,
) -> dict:
    role = user_role.strip().lower()
    if role not in ROLE_ACCESS_MAP:
        raise ValueError("Invalid role. Must be intern, manager, or admin.")

    # 1. Guardrail Check: Block prompt injection before touching the database
    if check_prompt_injection(question):
        db.add(
            AuditLog(
                action="GUARDRAIL_BLOCKED",
                user_role=role,
                details=f"Blocked suspected prompt injection attempt: '{question}'",
            )
        )
        db.commit()
        return {
            "status": "blocked",
            "answer": "Security Alert: Your query triggered an input guardrail policy and has been logged.",
            "sources": [],
            "allowed_clearances": ROLE_ACCESS_MAP[role],
        }

    # 2. Embed user query locally
    query_vector = embedder.encode(question).tolist()
    allowed_levels = ROLE_ACCESS_MAP[role]

    # 3. Pre-filter by RBAC clearance BEFORE pgvector cosine similarity search
    matched_chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.clearance_level.in_(allowed_levels))
        .order_by(DocumentChunk.embedding.cosine_distance(query_vector))
        .limit(top_k)
        .all()
    )

    if not matched_chunks:
        db.add(
            AuditLog(
                action="QUERY_NO_ACCESS",
                user_role=role,
                details=f"Query '{question}' returned 0 accessible chunks for role '{role}'.",
            )
        )
        db.commit()
        return {
            "status": "restricted",
            "answer": f"No accessible documents found for your clearance level ({role.upper()}).",
            "sources": [],
            "allowed_clearances": allowed_levels,
        }

    # 4. Assemble strictly PII-redacted context for external LLM (Zero Raw PII Egress)
    context_blocks = []
    sources = []
    for chunk in matched_chunks:
        context_blocks.append(
            f"[Source: {chunk.filename} | Clearance: {chunk.clearance_level}]\n{chunk.redacted_text}"
        )
        sources.append({"filename": chunk.filename, "clearance": chunk.clearance_level})

    compiled_context = "\n\n---\n\n".join(context_blocks)

    system_prompt = (
        "You are an enterprise AI assistant operating inside a Privacy-First Context Sandbox. "
        "Answer the user's question strictly using the provided redacted context. "
        "Never attempt to guess, reconstruct, or unmask [REDACTED_*] placeholders. "
        "If the context does not contain the answer, state that clearly."
    )

    answer_text = None
    last_error = None
    for model_name in GROQ_MODELS:
        try:
            chat_response = groq_client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Context:\n{compiled_context}\n\nQuestion: {question}"},
                ],
                temperature=0.1,
            )
            answer_text = chat_response.choices[0].message.content
            break
        except Exception as e:
            last_error = str(e)

    if answer_text is None:
        raise ValueError(f"Groq API Error: {last_error}")

    # 5. Log compliant query
    db.add(
        AuditLog(
            action="QUERY_SUCCESS",
            user_role=role,
            details=f"Answered '{question}' using {len(matched_chunks)} chunks (Clearances: {allowed_levels})",
        )
    )
    db.commit()

    return {
        "status": "success",
        "answer": answer_text,
        "sources": sources,
        "allowed_clearances": allowed_levels,
    }