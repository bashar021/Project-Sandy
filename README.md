# Project Sandy

Sandy is a personal AI assistant that runs on your own computer and remembers things between conversations. You chat with it in the terminal.

The language model writes the replies, but Sandy's own Python code handles memory, permissions and actions. You can change the model without losing what Sandy knows.

![A Sandy chat session in the terminal](docs/images/chat-session.svg)

*Real output from a development session, redrawn as an image. The replies used a small local model (gemma3:1b), so yours will be worded differently.*

## About the project

Most chatbots forget you when a conversation ends, or keep your history on someone else's servers. Sandy is built the other way round: its identity, memory and rules live in a database on your computer, and the language model is a part you can swap.

Each message goes through these steps:

```mermaid
flowchart LR
    A[Your message] --> B[Work out what you want]
    B --> C[Find matching memories]
    C --> D[Model writes a reply]
    B --> E[Security check and approval]
    E --> F[Run the action and check the result]
    D --> G[Reply]
    F --> G
```

Three rules shape the design:

- **The model can't give itself permission.** Its replies, saved memories and quoted text can inform a request, but only the security checks and your approval allow an action.
- **Memories have a source.** Sandy records where each one came from, and you can correct it.
- **Sandy doesn't pretend.** If something is unavailable or its result is unknown, Sandy should say so.

It is written in Python, with a small Swift helper for voice on macOS.

## What it does

- **Remembers what you tell it.** Save a fact with `/remember`, list facts with `/memories` and search them with `/search`.
- **Links people, projects and places** in a knowledge graph.
- **Keeps a local calendar** with reminders.
- **Asks before it acts.** Actions go through security checks and approval, and Sandy says so when it can't do something.
- **Voice input on macOS** (`/voice`). This is still in development.

## How to start the project

You need Git, Python 3 and a Mac or Linux terminal. Sandy has mainly been run on macOS.

### 1. Download and set up

```bash
git clone https://github.com/bashar021/Project-Sandy.git
cd Project-Sandy
python3 -m venv .venv
```

### 2. Start Sandy

```bash
./scripts/start_sandy.sh development
```

This needs no API keys and no extra packages. When you see `Sandy is ready.`, type a message and press Enter. The default mock model only repeats your message back, which is enough to check that everything works.

### 3. Get real answers

Copy the example settings file:

```bash
cp example.env .env
```

Open `.env` and add your [Groq](https://console.groq.com/keys) key after `GROQ_API_KEY=`. Then start Sandy with a real model:

```bash
MODEL_PROVIDER=groq MODEL_NAME=openai/gpt-oss-120b ./scripts/start_sandy.sh development
```

Set the model on the command line as shown. The start script ignores `MODEL_PROVIDER` and `MODEL_NAME` in `.env`.

### Commands

| Type this | To do this |
|---|---|
| `/remember I like tea` | Save a memory |
| `/memories` | List your memories |
| `/search tea` | Search your memories |
| `/voice` | Speak instead of typing (macOS, needs extra setup) |
| `exit` | Stop Sandy |

Memories are still there the next time you start Sandy.

### Production mode

Development mode is for trying Sandy out. Production mode keeps your personal data in a separate place and uses more services:

| | Development | Production |
|---|---|---|
| **Start with** | `./scripts/start_sandy.sh development` | `./scripts/start_sandy.sh` |
| **Default model** | Mock | Groq |
| **Memory** | SQLite | Mem0, with Neo4j for the graph |
| **Data folder** | `data/development` | `~/Library/Application Support/Sandy/production` |

Before you start production mode:

1. Install the extra packages: `./.venv/bin/pip install -r requirements-memory.txt`
2. Start a [Neo4j](https://neo4j.com/docs/operations-manual/current/installation/) database on this computer.
3. Add `GROQ_API_KEY`, `GEMINI_API_KEY` and `NEO4J_PASSWORD` to `.env`.

See the [Mem0, Groq and Gemini guide](docs/architecture/MEM0_GROQ_GEMINI_INTEGRATION.md) for more.

### If it doesn't start

| Message | Fix |
|---|---|
| `.venv/bin/python: No such file or directory` | Run `python3 -m venv .venv` in the project folder. |
| `ModelAuthenticationError` | Add your `GROQ_API_KEY` to `.env`. |
| `RuntimeError` in production mode | Check the three production steps above. |

### Run the tests

```bash
./.venv/bin/pip install pytest
PYTHONPATH=src:. ./.venv/bin/python -m pytest tests/security
```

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
