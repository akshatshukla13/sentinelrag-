"""Database models.

Security note: every Chunk row carries a denormalized ``owner_id`` so the
retrieval query can enforce document-level authorization *inside* the SQL
WHERE clause — a chunk belonging to another user is never even loaded.
"""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    documents = relationship("Document", back_populates="owner", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    owner = relationship("User", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")


class Chunk(Base):
    __tablename__ = "chunks"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), index=True, nullable=False)
    # Denormalized owner — this is what makes owner-scoped retrieval a single
    # indexed WHERE clause instead of a post-retrieval filter.
    owner_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    chunk_index = Column(Integer, nullable=False)
    text = Column(Text, nullable=False)
    # Embedding stored as JSON array of floats (portable across SQLite/Postgres;
    # with pgvector this column maps naturally to a vector type).
    embedding = Column(Text, nullable=False)

    document = relationship("Document", back_populates="chunks")
