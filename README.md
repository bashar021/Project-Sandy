cd /Users/basharalam/Desktop/my-apps/project-sandy

export SANDY_DATA_DIR="$(mktemp -d /private/tmp/sandy-screen-chat.XXXXXX)"

MODEL_PROVIDER=groq \
MODEL_NAME=llama-3.3-70b-versatile \
GROQ_API_KEY="your-groq-key" \
MODEL_TEMPERATURE=0.7 \
MODEL_MAX_TOKENS=1024 \
MODEL_TIMEOUT=30 \
MODEL_MAX_RETRIES=0 \
./.venv/bin/python -m src.sandy.interfaces.cli


# Production / your private Sandy
cd /Users/basharalam/Desktop/my-apps/project-sandy
MODEL_NAME=llama3:8b ./scripts/launch_personal_sandy.sh


# Development only
cd /Users/basharalam/Desktop/my-apps/project-sandy
./scripts/launch_development_sandy.sh


# Optional Groq + Gemini embeddings + Mem0 derived retrieval
# Keep API keys in the shell environment; never put them in SandyConfig or SQLite.
export MODEL_PROVIDER=groq
export MODEL_NAME=llama-3.3-70b-versatile
export GROQ_API_KEY="..."
export GEMINI_API_KEY="..."
export SANDY_MEMORY_PROVIDER=mem0
export SANDY_MEM0_MODE=oss
export GEMINI_EMBEDDING_MODEL=gemini-embedding-001
./.venv/bin/python -m src.sandy.interfaces.cli

Install the optional adapter dependencies first:

```bash
./.venv/bin/pip install -r requirements-memory.txt
```

Mem0 is a rebuildable retrieval index only. Sandy's SQLite `MemoryStore`
remains authoritative, sensitive memories are not mirrored, and provider
failure falls back to the deterministic local index.
