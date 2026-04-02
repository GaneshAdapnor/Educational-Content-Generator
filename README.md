# MindBloom

**AI-powered educational content generator for grades K–8**

MindBloom uses a three-agent pipeline to generate, review, and refine grade-appropriate explanations and multiple choice questions — running entirely on your local machine, free, with no API key required.

---

## How It Works

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  Generator Agent │────▶│  Reviewer Agent  │────▶│  Refiner Agent  │
│                 │     │                 │     │                 │
│ Creates         │     │ Checks for      │     │ Fixes issues &  │
│ explanation     │     │ accuracy, age-  │     │ improves MCQs   │
│ + MCQs          │     │ fit, clarity    │     │ with answer key │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

| Step | Agent | What You See |
|---|---|---|
| 1 | Generator | Explanation + MCQs (no answers shown) |
| 2 | Reviewer | PASS / FAIL badge with detailed feedback |
| 3 | Refiner | Corrected MCQs with answers highlighted in green |

---

## Features

- **100% free** — powered by [Ollama](https://ollama.com), runs on your own machine
- **No API key** — no account, no credits, no internet dependency
- **Three-agent pipeline** — generate, review, and refine in one click
- **Visual step-by-step UI** — see every agent's output clearly separated
- **MCP server** — compatible with Claude Desktop
- **REST API** — integrate with any frontend or tool

---

## Tech Stack

| Layer | Technology |
|---|---|
| AI Backend | [Ollama](https://ollama.com) — local LLM runtime |
| AI Model | `llama3.2` |
| Agent Framework | FastMCP |
| REST Server | Starlette + Uvicorn |
| Frontend | HTML / CSS / JavaScript |
| LLM Client | OpenAI Python SDK (OpenAI-compatible) |

---

## Installation

### Prerequisites

- Python 3.8 or higher
- ~2 GB disk space for the AI model

---

### 1. Check Python

```bash
python3 --version
```

If not installed, download it from [python.org](https://www.python.org/downloads/).

---

### 2. Clone the Repository

```bash
git clone https://github.com/your-username/MindBloom.git
cd MindBloom
```

> No Git? Download the ZIP from GitHub, extract it, and open a terminal inside the folder.

---

### 3. Install Python Dependencies

```bash
pip install openai "mcp[cli]" fastmcp starlette uvicorn
```

> If `pip` is not found, use `pip3` instead.

---

### 4. Install Ollama

Ollama runs the AI model locally on your computer.

**Linux / macOS**
```bash
curl -fsSL https://ollama.com/install.sh | sh
```

**Windows**
Download and run the installer from [ollama.com](https://ollama.com).

---

### 5. Download the AI Model

Run this once. It downloads the `llama3.2` model (~2 GB):

```bash
ollama pull llama3.2
```

Wait for the download to complete before continuing.

---

## Running the App

You need **three terminals** open at the same time.

**Terminal 1 — Start Ollama**
```bash
ollama serve
```

**Terminal 2 — Start MindBloom server**
```bash
python3 mcp_server.py --http
```

Expected output:
```
Server  : http://0.0.0.0:8000
Backend : ollama  (http://localhost:11434/v1)
Model   : llama3.2
Health  : http://localhost:8000/api/health
```

**Terminal 3 — Serve the frontend**
```bash
python3 -m http.server 5500
```

Then open your browser and go to:

```
http://localhost:5500/index.html
```

---

## Quick Start (Returning Users)

After the first-time setup, just run these three commands:

```bash
# Terminal 1
ollama serve

# Terminal 2
python3 mcp_server.py --http

# Terminal 3
python3 -m http.server 5500
```

Open `http://localhost:5500/index.html`.

---

## Usage

1. Select a **Grade** from the dropdown (Kindergarten – Grade 8)
2. Type a **Topic** in the input field
3. Click **Run Agent Pipeline**

**Example topics to try:**
- `Water Cycle` — Grade 3
- `Types of Angles` — Grade 5
- `Photosynthesis` — Grade 6
- `Quantum Entanglement` — Kindergarten *(forces a reviewer FAIL)*

---

## API Reference

Base URL: `http://localhost:8000`

All endpoints accept and return `application/json`.

### `GET /api/health`

Check server status.

```json
{ "status": "ok", "backend": "ollama", "model": "llama3.2" }
```

---

### `POST /api/pipeline`

Run the full three-agent pipeline.

**Request**
```json
{ "grade": "4", "topic": "Water Cycle" }
```

**Response**
```json
{
  "generator_output": { "explanation": "...", "mcqs": [...] },
  "review":           { "status": "fail", "feedback": ["..."] },
  "refined_output":   { "explanation": "...", "mcqs": [...] },
  "final_output":     { "explanation": "...", "mcqs": [...] }
}
```

---

### `POST /api/generate`

Run only the Generator agent.

```json
{ "grade": "3", "topic": "Photosynthesis" }
```

### `POST /api/review`

Run only the Reviewer agent.

```json
{
  "grade": "3",
  "topic": "Photosynthesis",
  "content": { "explanation": "...", "mcqs": [...] }
}
```

### `POST /api/refine`

Run only the Refiner agent.

```json
{
  "grade": "3",
  "topic": "Photosynthesis",
  "content": { "explanation": "...", "mcqs": [...] },
  "feedback": ["Feedback point 1", "Feedback point 2"]
}
```

---

## MCP Tools (Claude Desktop)

Run in stdio mode for use with Claude Desktop:

```bash
python3 mcp_server.py
```

Available tools:

| Tool | Description |
|---|---|
| `get_generator_prompt` | System + user prompt for the Generator agent |
| `get_reviewer_prompt` | System + user prompt for the Reviewer agent |
| `get_refiner_prompt` | System + user prompt for the Refiner agent |
| `validate_content` | Validates generated content JSON structure |

**Claude Desktop config** (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "mindbloom": {
      "command": "python3",
      "args": ["/absolute/path/to/mcp_server.py"]
    }
  }
}
```

---

## CLI Reference

```
python3 mcp_server.py [OPTIONS]

  --http              Start as HTTP server (browser UI mode)
  --host TEXT         Bind host              (default: 0.0.0.0)
  --port INT          Bind port              (default: 8000)
  --model TEXT        Override model name
  --backend TEXT      ollama or groq         (default: ollama)
  --api-key TEXT      API key (Groq only)
```

---

## Project Structure

```
MindBloom/
├── mcp_server.py            # Agent pipeline, MCP tools, REST API
├── index.html               # Browser UI
├── educational_pipeline.py  # Standalone reference script
└── README.md
```

---

## License

MIT
