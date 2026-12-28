# Project Sandy

Sandy is a personal AI assistant that runs on your own computer and remembers things between conversations. You chat with it in the terminal.

The language model writes the replies, but Sandy's own Python code handles memory, permissions and actions. You can change the model without losing what Sandy knows.

![A Sandy chat session in the terminal](docs/images/chat-session.svg)

*Real output from a development session, redrawn as an image. The replies used a small local model (gemma3:1b), so yours will be worded differently.*

## What it does

- **Remembers what you tell it.** Save a fact with `/remember`, list facts with `/memories` and search them with `/search`.
- **Links people, projects and places** in a knowledge graph.
- **Keeps a local calendar** with reminders.
- **Asks before it acts.** Actions go through security checks and approval, and Sandy says so when it can't do something.
- **Voice input on macOS** (`/voice`). This is still in development.

## Quick start

You need Python 3. The first run uses a mock model, so it needs no API keys and no extra packages.

```bash
git clone https://github.com/bashar021/Project-Sandy.git
cd Project-Sandy
python3 -m venv .venv
./scripts/start_sandy.sh development
```

The mock model only repeats your message back. For real answers, copy `example.env` to `.env`, add your `GROQ_API_KEY`, and choose the model when you start Sandy:

```bash
MODEL_PROVIDER=groq MODEL_NAME=openai/gpt-oss-120b ./scripts/start_sandy.sh development
```

Set the model on the command line as shown. The start script ignores `MODEL_PROVIDER` and `MODEL_NAME` in `.env`.

## Two modes

| | Development | Production |
|---|---|---|
| **Start with** | `./scripts/start_sandy.sh development` | `./scripts/start_sandy.sh` |
| **Default model** | Mock | Groq |
| **Memory** | SQLite | Mem0, with Neo4j for the graph |
| **Data folder** | `data/development` | `~/Library/Application Support/Sandy/production` |

Production mode needs the packages in `requirements-memory.txt`, a Neo4j database, and `GROQ_API_KEY`, `GEMINI_API_KEY` and `NEO4J_PASSWORD`. See the [Mem0, Groq and Gemini guide](docs/architecture/MEM0_GROQ_GEMINI_INTEGRATION.md).

## See the memory graph

This turns Sandy's SQLite knowledge graph into a web page you can open in a browser:

```bash
./.venv/bin/python scripts/export_memory_graph.py \
  --database data/development/sandy.db \
  --output data/development/memory-graph.html
```

![Sandy's memory graph showing the services it uses](docs/images/memory-graph.svg)

*Drawn from the script's real output. The entries describe Sandy's own parts and were added for this example. A new database starts with an empty graph.*

The script reads only SQLite, so it does not show memories stored in Mem0 or Neo4j.

## Project status

| Phase | Status |
|---|---|
| 1. Foundation and identity | Complete |
| 2. Intelligence and continuity | Complete |
| 3. Memory and knowledge | Complete |
| 4. Context and perception | Partial |
| 5. Interaction and communication | Conditionally closed |
| 6. Agency and action | Accepted for local use |
| 6A onwards: voice, planning, research and more | Planned; some voice code is already here |

Details are in the [phase status page](docs/roadmap/STATUS.md), last reviewed on 9 October 2026.

## Where things are

| Folder | Contents |
|---|---|
| `src/sandy/cognition` | Memory, knowledge and context |
| `src/sandy/agency` | Planning and running approved actions |
| `src/sandy/security` | Permission checks |
| `src/sandy/providers` | Models, memory services, voice and platform support |
| `src/sandy/interfaces` | The terminal chat |
| `tests` | Automated tests |
| `docs` | Architecture, roadmap and operations |

Start with the [documentation hub](docs/README.md). After cloning, you can also open `docs/portal/index.html` in a browser to explore the docs.

## Privacy

Your data folder stays on your computer. If you use Groq or Gemini, the text sent to them leaves it. Never commit your `.env` file or your database.
