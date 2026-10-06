export SANDY_DATA_DIR="$(mktemp -d /tmp/sandy-phase2-final-acceptance.XXXXXX)"

MODEL_PROVIDER=ollama \
MODEL_NAME=llama3:8b \
MODEL_TEMPERATURE=0.7 \
MODEL_MAX_TOKENS=1024 \
MODEL_TIMEOUT=30 \
MODEL_MAX_RETRIES=0 \
./.venv/bin/python -m src.sandy.interfaces.cli
