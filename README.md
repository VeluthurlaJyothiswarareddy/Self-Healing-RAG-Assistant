# Self-Healing RAG Assistant

A production-oriented, ChatGPT-style AI assistant that answers questions using **Retrieval-Augmented Generation (RAG)** with a **Self-Healing validation workflow** built on LangGraph. The system minimizes hallucinations by validating every answer against retrieved evidence before responding.

If the evidence is insufficient, the assistant responds:

> *"I don't have enough information to answer this confidently."*

It never fabricates information.

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Self-Healing RAG Workflow](#self-healing-rag-workflow)
- [Retrieval Strategy](#retrieval-strategy)
- [Document Processing](#document-processing)
- [Database Structure](#database-structure)
- [Authentication](#authentication)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Environment Variables](#environment-variables)
- [MongoDB Atlas Setup](#mongodb-atlas-setup)
- [API Reference](#api-reference)
- [Docker](#docker)
- [Security Notes](#security-notes)
- [License](#license)

---

## Overview

This application behaves like ChatGPT while adding enterprise RAG capabilities:

- Users register, log in, and manage multiple chat sessions
- Documents can be uploaded per chat (PDF, DOCX, TXT, CSV, XLSX, MD)
- Questions are answered using retrieved knowledge from uploaded and stored documents
- Every answer includes **source citations** and a **confidence score**
- A LangGraph pipeline validates answers and **self-heals** by rewriting queries and re-retrieving when quality is poor

### Recommended API Setup

| Purpose | Provider | Why |
|---|---|---|
| Chat & LangGraph LLM | **Groq** | Fast inference, OpenAI-compatible API |
| Embeddings | **OpenRouter** | OpenAI-compatible embeddings API; Groq does not offer embeddings |

---

## Key Features

- ChatGPT-style UI with sidebar, chat history, markdown rendering, and mobile layout
- Simple auth with bcrypt password hashing (localStorage session on frontend)
- Multi-format document upload and automatic chunking + embedding
- MongoDB Atlas for users, chats, messages, documents, and vector storage
- MongoDB Atlas Vector Search with **in-memory cosine similarity fallback** when the Atlas index is unavailable
- LangGraph self-healing loop with intent routing, context grading, critic agent, and query rewriting
- Configurable embedding providers: OpenRouter, OpenAI, Azure OpenAI, Gemini, Voyage AI
- Admin endpoint and seed script for global (organization-wide) documents

---

## Tech Stack

### Frontend

| Technology | Purpose |
|---|---|
| React (Vite) | UI framework |
| React Router | Page routing |
| Tailwind CSS | Styling |
| Axios | HTTP client |
| React Query | Server state management |
| React Markdown | Message rendering |
| Hero Icons | UI icons |

### Backend

| Technology | Purpose |
|---|---|
| Python FastAPI | REST API |
| LangChain | Text splitting, LLM/embedding integrations |
| LangGraph | Self-healing RAG workflow |
| Motor | Async MongoDB driver |
| Pydantic | Request/response validation |
| bcrypt (passlib) | Password hashing |

### Database & Search

| Technology | Purpose |
|---|---|
| MongoDB Atlas | Users, chats, messages, documents |
| MongoDB Atlas Vector Search | Semantic retrieval (with in-memory fallback) |

### Document Processing

| Format | Library |
|---|---|
| PDF | PyPDF |
| DOCX | docx2txt |
| TXT / MD | Built-in + Markdown parser |
| CSV | Pandas |
| XLSX | OpenPyXL + Pandas |
| Fallback | Unstructured |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Frontend (React + Vite)                     │
│   Login / Register / Chat UI / File Upload / Source Citations   │
└────────────────────────────┬────────────────────────────────────┘
                             │ REST API (Axios)
┌────────────────────────────▼────────────────────────────────────┐
│                     Backend (FastAPI)                           │
│  ┌──────────┐  ┌──────────────┐  ┌───────────────────────────┐  │
│  │ Auth API │  │  Chat API    │  │  Documents API            │  │
│  └────┬─────┘  └──────┬───────┘  └────────────┬──────────────┘  │
│       │               │                        │                │
│  ┌────▼───────────────▼────────────────────────▼──────────────┐ │
│  │                    Services Layer                          │ │
│  │  Auth · Chat · Documents · Embeddings · Vector Search · LLM│ │
│  └────────────────────────────┬───────────────────────────────┘ │
│                               │                                 │
│  ┌────────────────────────────▼───────────────────────────────┐ │
│  │              LangGraph Self-Healing Workflow                 │ │
│  │  Intent Router → Retriever → Grader → Generator → Critic    │ │
│  │       ↑                              │                       │ │
│  │       └── Query Rewriter ← Re-Retriever ← (retry loop)      │ │
│  └─────────────────────────────────────────────────────────────┘ │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│                      MongoDB Atlas                              │
│  users · chats · messages · documents · vector_documents      │
└─────────────────────────────────────────────────────────────────┘
```

---

## Self-Healing RAG Workflow

The core LangGraph pipeline runs on every user message:

```
START
  │
  ▼
Intent Router ─── conversational? ──► Answer Generator ──► END
  │
  ▼
Retriever (vector search + fallback)
  │
  ▼
Context Grader
  │
  ├── good context ──► Answer Generator ──► Critic
  │                                          │
  │                                    PASS? ├── YES ──► END
  │                                          │
  │                                          NO
  │                                          ▼
  └── poor context ──► Query Rewriter ──► Re-Retriever ──► Regenerator ──► Critic
                                                    (max 3 retries)
                                                          │
                                                    still FAIL ──► "insufficient info" ──► END
```

### LangGraph Nodes

| Node | Responsibility |
|---|---|
| **Intent Router** | Classifies question; chooses retrieval scope (`chat_documents`, `user_documents`, `global_documents`, `mixed`, or `none`) |
| **Retriever** | Runs vector search scoped to the correct document set |
| **Context Grader** | Evaluates whether retrieved chunks are relevant and sufficient |
| **Answer Generator** | Produces a grounded answer using only retrieved context + citations |
| **Critic Agent** | Scores groundedness, hallucination risk, completeness, citation validity |
| **Query Rewriter** | On failure, rewrites the query into multiple retrieval-friendly variants |
| **Re-Retriever** | Re-runs vector search with rewritten queries |
| **Regenerator** | Generates an improved answer from new context |
| **Final Decision** | Returns the answer on PASS, or insufficient-info message after max retries |

### Graph State

```python
{
  "user_id": str,
  "chat_id": str,
  "question": str,
  "chat_history": list,       # last 10 messages
  "uploaded_files": list,
  "retrieval_scope": str,
  "retrieval_queries": list,
  "retrieved_docs": list,
  "answer": str,
  "critique": dict,
  "retry_count": int,
  "confidence": float,
  "sources": list
}
```

---

## Retrieval Strategy

The system does **not** blindly search all documents. An intent router decides where to look:

| Scenario | Search Order |
|---|---|
| Question about uploaded files in current chat | Current chat documents → user documents → global documents |
| Question unrelated to current chat uploads | User documents → global documents (skips current chat) |
| Compare multiple uploaded files | Current chat documents only |
| No uploaded documents | User documents → global documents |
| Conversational (hi, thanks) | No retrieval |
| No relevant information found | Returns insufficient-information message |

Each retrieved chunk includes: `similarity_score`, `source_file`, `chunk_id`, and `chunk_text`.

### Vector Search Fallback

If the Atlas Vector Search index is missing or returns zero results, the system automatically falls back to **in-memory cosine similarity** against stored embeddings. This ensures the app works during development even before the Atlas index is configured.

---

## Document Processing

```
Upload → Validate type/size → Extract text → Clean → Chunk → Embed → Store
```

| Setting | Default |
|---|---|
| Chunk size | 1000 characters |
| Chunk overlap | 200 characters |
| Max upload size | 20 MB (configurable) |

**Supported formats:** PDF, DOCX, TXT, CSV, XLSX, MD

Chunks are stored in two collections:
- `documents` — full text and metadata
- `vector_documents` — per-chunk embeddings for retrieval

---

## Database Structure

### `users`
```json
{ "_id", "name", "email", "password", "created_at" }
```

### `chats`
```json
{ "_id", "user_id", "title", "created_at", "updated_at" }
```

### `messages`
```json
{ "_id", "chat_id", "role", "content", "sources", "confidence", "created_at" }
```

### `documents`
```json
{ "_id", "user_id", "chat_id", "file_name", "file_type", "text_content", "upload_time" }
```

### `vector_documents`
```json
{ "_id", "document_id", "chat_id", "user_id", "chunk_text", "embedding", "source_file", "chunk_number", "metadata" }
```

---

## Authentication

Simple session model without JWT:

1. User registers or logs in with email + password
2. Backend returns a user object (no password)
3. Frontend stores user info in `localStorage`
4. Protected routes require a logged-in user
5. Backend validates `user_id` ownership on every chat/document request

Passwords are hashed with **bcrypt**.

---

## Project Structure

```
selfHealingRAG/
├── .gitignore
├── README.md
│
├── backend/
│   ├── .env                  # Secrets (not committed) — create from .example.env
│   ├── .example.env          # Environment template
│   ├── .env.example          # Same template (alternate name)
│   ├── app/
│   │   ├── main.py           # FastAPI entry point
│   │   ├── config.py         # Settings from backend/.env
│   │   ├── api/              # Route handlers (auth, chat, documents)
│   │   ├── db/               # MongoDB client, indexes, vector index JSON
│   │   ├── langgraph/        # Self-healing RAG workflow
│   │   │   ├── state.py
│   │   │   ├── graph.py
│   │   │   ├── edges.py
│   │   │   └── nodes/        # Intent router, retriever, critic, etc.
│   │   ├── models/           # MongoDB helpers
│   │   ├── schemas/          # Pydantic DTOs
│   │   ├── services/         # Business logic
│   │   └── utils/            # Errors, text cleaning
│   ├── scripts/
│   │   └── seed_global_docs.py
│   ├── requirements.txt
│   └── Dockerfile
│
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── pages/            # Login, Register, Chat
    │   ├── components/       # Sidebar, MessageList, ChatInput, Sources
    │   ├── contexts/         # AuthContext
    │   ├── hooks/
    │   ├── services/         # Axios API client
    │   └── utils/
    ├── package.json
    ├── vite.config.js
    ├── Dockerfile
    └── nginx.conf
```

---

## Prerequisites

- **Python** 3.11+
- **Node.js** 20+
- **MongoDB Atlas** cluster ([create free cluster](https://www.mongodb.com/atlas))
- **Groq API key** — for chat/LLM ([console.groq.com](https://console.groq.com))
- **OpenRouter API key** — for embeddings ([openrouter.ai](https://openrouter.ai))

---

## Installation

### 1. Clone and configure environment

```bash
git clone <your-repo-url>
cd selfHealingRAG

cd backend
cp .example.env .env
# Edit backend/.env with your MongoDB URI, Groq key, and OpenRouter key
```

### 2. Start the backend

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs: http://localhost:8000/docs

### 3. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

App: http://localhost:5173

---

## Environment Variables

Copy [`backend/.example.env`](backend/.example.env) to `backend/.env` and fill in your values.

| Variable | Required | Description |
|---|---|---|
| `MONGODB_URI` | Yes | MongoDB Atlas connection string |
| `DATABASE_NAME` | Yes | Database name (default: `self_healing_rag`) |
| `LLM_PROVIDER` | Yes | `groq` for Groq chat LLM |
| `GROQ_API_KEY` | Yes* | Groq API key (*when `LLM_PROVIDER=groq`) |
| `CHAT_MODEL` | Yes | Groq model, e.g. `llama-3.3-70b-versatile` |
| `EMBEDDING_PROVIDER` | Yes | `openrouter` recommended |
| `OPENROUTER_API_KEY` | Yes* | OpenRouter key (*when `EMBEDDING_PROVIDER=openrouter`) |
| `EMBEDDING_MODEL` | Yes | e.g. `openai/text-embedding-3-small` |
| `EMBEDDING_DIMENSIONS` | Yes | Must match Atlas vector index (default: `1536`) |
| `MAX_RETRIES` | No | Self-healing retry limit (default: `3`) |
| `TOP_K` | No | Chunks retrieved per query (default: `5`) |
| `CHUNK_SIZE` | No | Text chunk size (default: `1000`) |
| `CHUNK_OVERLAP` | No | Chunk overlap (default: `200`) |
| `MAX_UPLOAD_MB` | No | Max file upload size (default: `20`) |
| `VECTOR_INDEX_NAME` | No | Atlas search index name (default: `vector_index`) |
| `CORS_ORIGINS` | No | Allowed frontend origins |
| `ADMIN_KEY` | No | Key for global document admin upload |

---

## MongoDB Atlas Setup

### 1. Create a cluster

Sign up at [MongoDB Atlas](https://www.mongodb.com/atlas) and create a cluster. Copy your connection string into `MONGODB_URI`.

### 2. Allow network access

In Atlas → **Network Access**, add your IP (or `0.0.0.0/0` for development).

### 3. Create Vector Search Index (recommended)

Atlas → **Search** → **Create Search Index** → **JSON Editor**

- **Database:** `self_healing_rag`
- **Collection:** `vector_documents`
- **Index name:** `vector_index`

```json
{
  "fields": [
    {
      "type": "vector",
      "path": "embedding",
      "numDimensions": 1536,
      "similarity": "cosine"
    },
    { "type": "filter", "path": "user_id" },
    { "type": "filter", "path": "chat_id" },
    { "type": "filter", "path": "source_file" }
  ]
}
```

> `numDimensions` must match `EMBEDDING_DIMENSIONS` in your `.env`.
>
> The app works without this index via in-memory fallback, but Atlas Vector Search is recommended for production.

A reference copy of this index definition is at [`backend/app/db/vector_index.json`](backend/app/db/vector_index.json).

### 4. Seed global documents (optional)

```bash
cd backend
source venv/bin/activate
PYTHONPATH=. python scripts/seed_global_docs.py /path/to/company-policy.pdf
```

Or via the admin API:

```bash
curl -X POST http://localhost:8000/documents/admin/upload \
  -F "file=@policy.pdf" \
  -F "admin_key=admin-secret"
```

---

## API Reference

### Authentication

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/auth/register` | Register a new user |
| `POST` | `/auth/login` | Login and receive user object |
| `GET` | `/auth/user/{id}` | Get user profile |

### Chat

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/chat/create` | Create a new chat |
| `GET` | `/chat/list/{user_id}` | List user's chats |
| `GET` | `/chat/{chat_id}?user_id=` | Get chat with messages |
| `DELETE` | `/chat/{chat_id}?user_id=` | Delete chat and related data |
| `POST` | `/chat/{chat_id}/message` | Send message (triggers LangGraph) |
| `POST` | `/chat/{chat_id}/upload` | Upload a document to a chat |

### Documents

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/documents/{chat_id}` | List documents in a chat |
| `DELETE` | `/documents/{document_id}?user_id=` | Delete a document |
| `POST` | `/documents/admin/upload` | Upload a global document (admin) |

### Message Response Format

```json
{
  "answer": "The standard working hours are 9:00 AM to 6:00 PM...",
  "sources": [
    {
      "source_file": "employee_handbook.pdf",
      "chunk_id": "abc123",
      "score": 0.92,
      "chunk_text": "Working hours are 9 AM to 6 PM..."
    }
  ],
  "confidence": 94,
  "critic_verdict": "PASS",
  "retrieval_scope": "chat_documents"
}
```

### Health Check

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Returns `{ "status": "ok" }` |

---

## Docker

```bash
cp backend/.example.env backend/.env
# Fill in your values in backend/.env

docker compose up --build
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |

---

## Security Notes

- **No JWT** — user identity is stored in `localStorage` and `user_id` is sent with API requests. The backend validates ownership on every protected route. Suitable for demos; use JWT or session cookies for production.
- **Never commit `backend/.env`** — it is listed in `.gitignore`. Use `backend/.example.env` as the template.
- **Rotate keys** if they are ever exposed in logs or commits.

---
