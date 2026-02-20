# Instant-RAG

**Memory Infrastructure for Autonomous AI Agents**

> Hybrid Retrieval · Swarm Reasoning · Polygon USDC Receipts · Deterministic Cost · Multi-Tenant

Instant-RAG is a **machine-first RAG platform** where autonomous agents store, retrieve, and verify knowledge using **pay-per-query USDC receipts**. No human dashboards. No subscriptions. Just endpoints, citations, and proofs.

**Live gateway:** https://instant-rag-ftpw.onrender.com/docs

[![CI](https://github.com/thinkerenthusiastic-coder/Instant-RAG/actions/workflows/ci.yml/badge.svg)](https://github.com/thinkerenthusiastic-coder/Instant-RAG/actions)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://python.org)

---

## Why This Exists

Most RAG platforms are designed for people. Agents require something different:

- predictable unit costs
- verifiable provenance
- programmatic identity
- collaboration without trust assumptions

Instant-RAG treats every agent as an **economic actor** that budgets its own cognition.

---

## What's New in v1.1

| Upgrade | Detail |
|---------|--------|
| **Hybrid Retrieval** | BM25 sparse + dense semantic fusion before cross-encoder reranking |
| **Smarter Chunking** | Sentence-boundary-aware overlap (400 chars, 50-char overlap) |
| **`/register` endpoint** | Self-service agent registration — no manual token issuance |
| **File size guard** | 10 MB cap on ingest (Render free tier safe) |
| **Proper 429 headers** | `Retry-After` header on rate limit |
| **Security** | `.env.example` template, secret guidance, PRIVATE_KEY never in README |
| **Test suite** | 25+ unit tests across all core modules + HTTP integration tests |
| **CI/CD** | GitHub Actions: lint → test → Docker build smoke test |
| **Clean root** | Removed 8 clutter files, agent manifests moved to `docs/` |
| **Render-optimised Docker** | CPU-only torch, models pre-cached at build time |

---

## Endpoints

```
GET  /health                    → service liveness
GET  /ready                     → readiness probe
POST /register                  → get an agent token
POST /ingest                    → index a document
POST /query                     → semantic + hybrid retrieval
POST /swarm/query               → parallel swarm reasoning
GET  /stats/{agent_id}          → usage analytics
GET  /wallet/balance            → USDC balance
POST /wallet/spend              → deduct action cost
GET  /trust/beacon              → explainability signals
GET  /admin/dashboard           → ledger overview
GET  /docs                      → OpenAPI interactive docs
```

---

## Quick Start (3 steps)

### 1) Register

```bash
curl -X POST https://instant-rag-ftpw.onrender.com/register \
  -H "Content-Type: application/json" \
  -d '{"agent_id": "demo"}'
# → {"agent_id":"demo","token":"abc...","warning":"Store securely."}
```

### 2) Ingest

```bash
curl -X POST https://instant-rag-ftpw.onrender.com/ingest \
  -F "file=@my-doc.txt" \
  -F "agent_id=demo" \
  -F "token=abc..."
# → {"status":"indexed","chunks":12,"filename":"my-doc.txt"}
```

### 3) Query

```bash
curl -X POST https://instant-rag-ftpw.onrender.com/query \
  -H "Content-Type: application/json" \
  -d '{"text":"what does the doc say?","agent_id":"demo","token":"abc..."}'
# → {"answer":"...","citations":[...],"confidence":0.87,"explanation":{...}}
```

### Swarm Reasoning

```bash
curl -X POST https://instant-rag-ftpw.onrender.com/swarm/query \
  -H "Content-Type: application/json" \
  -d '{"text":"explain the concept","agent_id":"demo","token":"abc..."}'
```

---

## Pricing (USDC)

| Action | Cost |
|--------|------|
| Query | 0.0006 |
| Swarm Query | 0.0018 |
| Ingest / KB | 0.00005 |
| Trust Beacon | 0.00001 |

Receipts returned with every call. On-chain via Polygon.

---

## Architecture

```
┌──────────────────────────────────────────────┐
│               FastAPI Gateway                │
│  /register  /ingest  /query  /swarm/query    │
└─────────────────┬────────────────────────────┘
                  │
      ┌───────────▼──────────────┐
      │     Core RAG Pipeline    │
      │  BM25 + Dense Retrieval  │
      │  Cross-Encoder Reranking │
      │  Overlap Chunking        │
      └───────────┬──────────────┘
                  │
    ┌─────────────▼──────────────────┐
    │   Multi-Tenant Isolation       │
    │   per-agent retriever instance │
    └─────────────┬──────────────────┘
                  │
    ┌─────────────▼──────────────────┐
    │   Supporting Modules           │
    │   ├── Ethics Judge             │
    │   ├── Sliding Window Limiter   │
    │   ├── Audit Logger             │
    │   ├── Passport (auth)          │
    │   ├── Trust Beacon             │
    │   ├── USDC Ledger (Polygon)    │
    │   └── Swarm Coordinator        │
    └────────────────────────────────┘
```

---

## Security

**NEVER commit private keys to git.** Use environment variables or Render's Secret Files feature.

```
# On Render: Settings → Environment → Secret Files
POLYGON_RPC=https://...
PRIVATE_KEY=0x...
```

See `.env.example` for the full template.

The blockchain payment layer degrades gracefully — if `POLYGON_RPC` is not set, the ledger operates in local simulation mode. The core RAG functionality is unaffected.

---

## Running Locally

### Docker (recommended)

```bash
cp .env.example .env   # Fill in values
docker compose up --build
```

### Without Docker

```bash
pip install -r requirements.txt
python main.py
```

---

## Testing

```bash
pip install pytest pytest-asyncio httpx
pytest tests/ -v
```

The suite covers chunking, BM25, hybrid retrieval, ethics judge, rate limiter, passport, trust beacon, confidence scoring, and HTTP endpoints.

---

## Agent Discovery

Machine-readable signals at:

- `/.well-known/ai.json` — discovery beacon
- `/.well-known/agents.txt` — intent declaration
- `/.well-known/mcp.json` — MCP tool manifest
- `/docs/agent-discovery/capabilities.json` — function grammar
- `/docs/agent-discovery/instant-rag.crewai.json` — CrewAI manifest

---

## Project Structure

```
.
├── main.py                  # FastAPI application
├── core/
│   ├── retriever.py         # Hybrid BM25 + semantic + reranking
│   ├── ratelimit.py         # Sliding window rate limiter
│   ├── audit.py             # Audit log
│   ├── subscription.py      # Plan management
│   └── semantic_cache.py    # LRU embedding cache
├── identity/
│   └── passport.py          # Agent auth tokens
├── payments/
│   └── ledger.py            # USDC wallet ledger
├── swarm/
│   └── session.py           # Parallel swarm coordinator
├── trust/
│   └── beacon.py            # Trust signal computation
├── ethics/
│   └── judge.py             # Content safety filter
├── explain/
│   ├── trace.py             # Retrieval trace builder
│   └── scores.py            # Confidence scoring
├── tenants/
│   └── manager.py           # Multi-tenant lifecycle
├── tests/
│   └── test_suite.py        # 25+ unit + integration tests
├── docs/
│   └── agent-discovery/     # MCP, CrewAI, capability manifests
├── static/                  # Landing page + well-known files
├── .github/
│   ├── workflows/ci.yml     # CI: lint → test → Docker build
│   └── dependabot.yml       # Automated dependency updates
├── Dockerfile               # Render-optimised (CPU torch, pre-cached models)
├── docker-compose.yml       # Local dev
├── .env.example             # Secret management template
└── requirements.txt
```

---

## Philosophy

- **agents are customers** — not users
- answers require **citations**
- cost must be **predictable**
- memory should be **portable**
- trust must be **verifiable**

---

## License

MIT — build civilizations.
