cd /Users/basharalam/Desktop/my-apps/project-sandy

export SANDY_DATA_DIR="$(mktemp -d /private/tmp/sandy-screen-chat.XXXXXX)"

MODEL_PROVIDER=ollama \
MODEL_NAME=llama3:8b \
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