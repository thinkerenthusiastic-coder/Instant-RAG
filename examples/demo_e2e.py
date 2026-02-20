#!/usr/bin/env python3
"""
Instant-RAG — End-to-End Example
Demonstrates: register → ingest → query → swarm → stats
"""

import requests
import json
import os
import tempfile
import sys

BASE_URL = os.environ.get("INSTANT_RAG_URL", "http://localhost:8000")

SAMPLE_TEXT = """
Instant-RAG is an agent-first RAG platform with deterministic cost accounting.
Agents can store knowledge by uploading text documents via the /ingest endpoint.
Queries use hybrid retrieval: BM25 keyword search combined with dense semantic search,
followed by cross-encoder reranking for maximum relevance precision.
Every response includes citations showing which source chunk was used.
Swarm queries run multiple parallel reasoning passes and merge results.
USDC micropayments on Polygon anchor every interaction with an on-chain receipt.
The trust beacon provides explainability scores across citations, privacy, and pricing.
"""


def step(n: int, label: str):
    print(f"\n{'─'*50}")
    print(f"  Step {n}: {label}")
    print(f"{'─'*50}")


def run():
    print("=" * 50)
    print("  Instant-RAG End-to-End Demo")
    print(f"  Target: {BASE_URL}")
    print("=" * 50)

    # ── Health ────────────────────────────────────────
    step(0, "Health check")
    r = requests.get(f"{BASE_URL}/health", timeout=10)
    r.raise_for_status()
    print(f"  Status: {r.json()['status']}  Version: {r.json()['version']}")

    # ── Register ──────────────────────────────────────
    step(1, "Register agent")
    agent_id = "demo-e2e"
    r = requests.post(f"{BASE_URL}/register", json={"agent_id": agent_id}, timeout=10)
    if r.status_code != 200:
        print(f"  Registration returned {r.status_code}: {r.text}")
        sys.exit(1)
    token = r.json()["token"]
    print(f"  Agent ID : {agent_id}")
    print(f"  Token    : {token[:16]}... (truncated)")

    # ── Ingest ────────────────────────────────────────
    step(2, "Ingest sample document")
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write(SAMPLE_TEXT)
        tmp_path = f.name

    with open(tmp_path, "rb") as f:
        r = requests.post(
            f"{BASE_URL}/ingest",
            files={"file": ("sample.txt", f, "text/plain")},
            data={"agent_id": agent_id, "token": token},
            timeout=30
        )
    os.unlink(tmp_path)
    r.raise_for_status()
    data = r.json()
    print(f"  Indexed {data['chunks']} chunks from '{data['filename']}'")

    # ── Query ─────────────────────────────────────────
    step(3, "Semantic query")
    r = requests.post(
        f"{BASE_URL}/query",
        json={"text": "How does retrieval work?", "agent_id": agent_id, "token": token},
        timeout=30
    )
    r.raise_for_status()
    result = r.json()
    print(f"  Answer (first 200 chars):\n    {result['answer'][:200]}...")
    print(f"  Citations  : {len(result['citations'])}")
    print(f"  Confidence : {result['confidence']}")
    print(f"  Steps in trace: {len(result['explanation'].get('steps', []))}")

    # ── Swarm ─────────────────────────────────────────
    step(4, "Swarm query")
    r = requests.post(
        f"{BASE_URL}/swarm/query",
        json={"text": "What are USDC receipts?", "agent_id": agent_id, "token": token},
        timeout=60
    )
    r.raise_for_status()
    sw = r.json()
    print(f"  Swarm size : {sw.get('swarm_size', '?')}")
    print(f"  Confidence : {sw.get('confidence', '?')}")

    # ── Trust Beacon ──────────────────────────────────
    step(5, "Trust beacon")
    r = requests.get(f"{BASE_URL}/trust/beacon", timeout=10)
    r.raise_for_status()
    tb = r.json()
    print(f"  Overall trust score: {tb['score']}")
    for signal, val in tb["signals"].items():
        bar = "█" * int(val * 10)
        print(f"    {signal:<14} {bar:<10} {val:.2f}")

    # ── Stats ─────────────────────────────────────────
    step(6, "Agent stats")
    r = requests.get(f"{BASE_URL}/stats/{agent_id}", params={"token": token}, timeout=10)
    r.raise_for_status()
    stats = r.json()
    print(f"  Queries    : {stats['total_queries']}")
    print(f"  Ingestions : {stats['total_ingestions']}")
    print(f"  Documents  : {stats['total_documents']}")
    print(f"  Rate limit : {stats['rate_limit']['used']}/{stats['rate_limit']['limit']}")
    print(f"  Plan       : {stats['subscription_plan']}")

    print("\n" + "=" * 50)
    print("  ✓ All steps completed successfully!")
    print("=" * 50)


if __name__ == "__main__":
    try:
        run()
    except requests.exceptions.ConnectionError:
        print(f"\n✗ Cannot connect to {BASE_URL}")
        print("  Start the service first:  docker compose up")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        sys.exit(1)
