"""SentinelRAG API.

Security model in one paragraph: chunks are stored with their owner's id and
the retrieval query filters on that id, so another user's content is never
loaded into memory, never embedded in a prompt, and can never leak through
the answer. Uploaded document text is always treated as data — including
documents that contain prompt-injection instructions.
"""
import json

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import models
from .chunking import chunk_text, extract_text
from .database import Base, engine, get_db
from .embeddings import cosine_similarity, get_embedder
from .llm import get_llm
from .security import create_access_token, get_current_user, hash_password, verify_password

Base.metadata.create_all(bind=engine)

app = FastAPI(title="SentinelRAG", description="Secure Document Intelligence Platform", version="1.0.0")

embedder = get_embedder()
llm = get_llm()


# ---------------------------------------------------------------- schemas
class AuthRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)


# ---------------------------------------------------------------- auth
@app.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(req: AuthRequest, db: Session = Depends(get_db)):
    if db.query(models.User).filter(models.User.email == req.email).first():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email already registered")
    user = models.User(email=req.email, password_hash=hash_password(req.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"id": user.id, "email": user.email}


@app.post("/auth/login")
def login(req: AuthRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == req.email).first()
    if user is None or not verify_password(req.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return {"access_token": create_access_token(user.id), "token_type": "bearer"}


# ---------------------------------------------------------------- documents
@app.post("/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if not file.filename.lower().endswith((".pdf", ".txt")):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Only .pdf and .txt files are supported")
    raw = await file.read()
    text = extract_text(file.filename, raw)
    pieces = chunk_text(text)
    if not pieces:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No extractable text found in file")

    doc = models.Document(owner_id=current_user.id, filename=file.filename)
    db.add(doc)
    db.flush()
    for idx, piece in enumerate(pieces):
        db.add(
            models.Chunk(
                document_id=doc.id,
                owner_id=current_user.id,  # denormalized for owner-scoped retrieval
                chunk_index=idx,
                text=piece,
                embedding=json.dumps(embedder.embed(piece)),
            )
        )
    db.commit()
    return {"document_id": doc.id, "filename": doc.filename, "chunks": len(pieces)}


@app.get("/documents")
def list_documents(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    docs = (
        db.query(models.Document)
        .filter(models.Document.owner_id == current_user.id)
        .order_by(models.Document.id)
        .all()
    )
    return [{"document_id": d.id, "filename": d.filename} for d in docs]


# ---------------------------------------------------------------- ask
@app.post("/ask")
def ask(
    req: AskRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    # AUTHORIZATION AT RETRIEVAL: the WHERE clause restricts the search space
    # to the caller's own chunks. Other users' chunks are never loaded.
    own_chunks = (
        db.query(models.Chunk)
        .filter(models.Chunk.owner_id == current_user.id)
        .all()
    )
    qvec = embedder.embed(req.question)
    scored = [
        (cosine_similarity(qvec, json.loads(c.embedding)), c) for c in own_chunks
    ]
    scored.sort(key=lambda t: t[0], reverse=True)
    top = [(s, c) for s, c in scored[: req.top_k] if s > 0]

    contexts = [c.text for _, c in top]
    answer = llm.answer(req.question, contexts)
    sources = [
        {
            "document_id": c.document_id,
            "filename": c.document.filename,
            "chunk_id": c.id,
            "score": round(float(s), 4),
            "snippet": c.text[:200],
        }
        for s, c in top
    ]
    return {"answer": answer, "sources": sources}


@app.get("/health")
def health():
    return {"status": "ok"}
