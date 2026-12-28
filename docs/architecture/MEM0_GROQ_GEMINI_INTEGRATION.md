# Mem0 + Groq + Gemini integration

## Requirement

Use Groq for Sandy's conversational LLM and Gemini for embeddings used by
Mem0. Keep credentials in environment variables and preserve Sandy's existing
memory, security, and conversation authorities.

## Ownership

```text
Sandy SQLite MemoryStore (authoritative facts and lifecycle)
        |
        +-- deterministic local retrieval (always available fallback)
        |
        +-- Mem0/Qdrant derived index (optional, rebuildable)
                |
                +-- Gemini embeddings
                +-- Groq-backed Mem0 extraction/configuration

Groq -> existing ModelInterface -> conversation/orchestration
```

Mem0 results are mapped back to active SQLite `memory_id` values before they
are returned. A stale, unknown, superseded, sensitive, or missing ID cannot
become a Sandy fact. Mem0 failure never rolls back a committed SQLite memory
write and falls back to the deterministic local index.

## Graph status and visualization

The installed Mem0 OSS package is configured as a vector-derived index only.
Its current OSS distribution does not expose the former external `graph_store`
configuration. Enabling a Neo4j/Memgraph backend would therefore require a
separate provider choice and deployment decision; it is not silently enabled.

Sandy's existing Phase 3 `PersonalKnowledgeGraph` remains the authoritative
local graph and is stored in SQLite. Export a read-only visual from any Sandy
database with:

```bash
PYTHONPATH=src:. ./.venv/bin/python scripts/export_memory_graph.py \
  --database "$SANDY_DATA_DIR/sandy.db" \
  --output "$SANDY_DATA_DIR/memory-graph.html"
```

Open the generated `memory-graph.html` locally in a browser. It shows entity
nodes, relationship edges, provenance, and optional memory-evidence nodes. The
default export excludes memory text; use `--include-memory-content` only in a
private local review.

## Configuration

```bash
export MODEL_PROVIDER=groq
export MODEL_NAME=llama-3.3-70b-versatile
export GROQ_API_KEY='...'
export GEMINI_API_KEY='...'
export SANDY_MEMORY_PROVIDER=mem0
export SANDY_MEM0_MODE=oss
export GEMINI_EMBEDDING_MODEL=gemini-embedding-001
```

Install the optional dependencies with:

```bash
./.venv/bin/pip install -r requirements-memory.txt
```

The configured Mem0 index is stored below the selected Sandy data root in
`mem0-index`. Do not share a development index with the personal-production
data root.

## Safety and acceptance

- API keys are read from environment variables and are not persisted or
  included in diagnostics.
- Only normal-sensitivity memories are mirrored.
- SQLite remains the source of truth for recall, supersession, provenance,
  sensitivity, and authorization decisions.
- No Mem0 result can grant approval, trigger Agency, or mutate memory.
- Offline tests use injected fake Groq, Gemini, and Mem0 calls.
- Live provider acceptance remains a separate test requiring the user's keys,
  installed packages, and explicit local test decision.

## Deployment boundary

This Sandy release supports **Mem0 OSS only**. Mem0 Platform, `MemoryClient`,
`MEM0_API_KEY`, managed graph storage, and cloud Mem0 synchronization are not
supported configuration paths.

Mem0's local index and Qdrant data remain below the selected Sandy data root.
Sandy's SQLite `MemoryStore` and Phase 3 `PersonalKnowledgeGraph` remain the
authoritative local stores; the Mem0 index is derived, rebuildable, and cannot
grant approvals or mutate authoritative state. The local HTML exporter above is
the supported memory-graph visualization.
