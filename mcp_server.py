"""
Educational Content MCP Server

Backends (choose one):
  Groq  — free, fast, needs free API key from console.groq.com
           python3 mcp_server.py --http --backend groq --api-key gsk_...
  Ollama — local, slow on CPU, no key needed
           python3 mcp_server.py --http --backend ollama

Run:
  Claude Desktop : python3 mcp_server.py
  Browser / DOM  : python3 mcp_server.py --http --port 8000
"""

import json
import sys
import argparse
from openai import OpenAI
from mcp.server.fastmcp import FastMCP

# ── Backend defaults ───────────────────────────────────────────────────────────
OLLAMA_URL   = "http://localhost:11434/v1"
OLLAMA_MODEL = "llama3.2"

GROQ_URL     = "https://api.groq.com/openai/v1"
GROQ_MODEL   = "llama-3.1-8b-instant"   # fast + free on Groq

mcp = FastMCP(
    name="educational-pipeline",
    instructions=(
        "Multi-agent pipeline for grade-appropriate educational content. "
        "get_generator_prompt → generate → get_reviewer_prompt → review → "
        "if fail: get_refiner_prompt → refine → review again. Repeat until pass."
    ),
)

# ── Prompt templates ───────────────────────────────────────────────────────────

GENERATOR_SYSTEM = """You are an expert elementary school teacher creating clear, engaging, age-appropriate educational content.

INSTRUCTIONS:
1. Adapt language and vocabulary strictly to the given grade level.
2. Keep explanations simple, clear, and engaging (use examples).
3. Generate exactly 3-5 multiple choice questions (MCQs).
4. Each MCQ must have 4 options (A, B, C, D) and exactly one correct answer.
5. MCQs must test ONLY concepts from the explanation.

OUTPUT - strict JSON only, no text outside the JSON:
{
  "explanation": "string",
  "mcqs": [
    {
      "question": "string",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "answer": "A"
    }
  ]
}"""

REVIEWER_SYSTEM = """You are an expert educational content reviewer.

Evaluate for: age-appropriateness, factual correctness, clarity, MCQ alignment.

RULE: ANY issue -> status="fail". All good -> status="pass".

OUTPUT - strict JSON only, no text outside the JSON:
{
  "status": "pass",
  "feedback": ["plain string issue 1", "plain string issue 2"]
}

IMPORTANT: feedback must be a list of plain strings only. Do NOT use objects or nested JSON inside the feedback array."""

REFINEMENT_SYSTEM = """You are an educational content generator improving your previous response.

Fix ALL reviewer feedback. Keep the same JSON structure. Stay grade-appropriate.

OUTPUT - strict JSON only, no text outside the JSON:
{
  "explanation": "string",
  "mcqs": [
    {
      "question": "string",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "answer": "A"
    }
  ]
}"""


# ── Core LLM call (Ollama) ─────────────────────────────────────────────────────

def _parse_json(text: str) -> dict:
    text = text.strip()
    # strip markdown fences
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    # extract first {...} block in case model adds surrounding text
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1:
        text = text[start:end+1]
    result = json.loads(text)
    # Normalize MCQ answer to single letter A/B/C/D
    import re
    for q in result.get("mcqs", []):
        raw = str(q.get("answer", ""))
        m = re.search(r'\b([A-Da-d])\b', raw)
        if not m:
            m = re.search(r'[A-Da-d]', raw)
        q["answer"] = m.group(0).upper() if m else ""
    return result


def _call(system: str, user: str, backend: str = "ollama",
          api_key: str = "", model: str = "") -> dict:
    if backend == "groq":
        client = OpenAI(base_url=GROQ_URL, api_key=api_key)
        model  = model or GROQ_MODEL
    else:
        client = OpenAI(base_url=OLLAMA_URL, api_key="ollama")
        model  = model or OLLAMA_MODEL

    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
        temperature=0.3,
    )
    return _parse_json(resp.choices[0].message.content)


def _generate(grade, topic, **kw):
    return _call(GENERATOR_SYSTEM, f"Grade: {grade}\nTopic: {topic}", **kw)

def _review(grade, topic, content, **kw):
    return _call(REVIEWER_SYSTEM,
        f"Grade: {grade}\nTopic: {topic}\n\nContent:\n{json.dumps(content, indent=2)}", **kw)

def _feedback_str(f):
    """Normalize a feedback item to a plain string regardless of model output format."""
    if isinstance(f, str):
        return f
    if isinstance(f, dict):
        return f.get("reason") or f.get("issue") or f.get("message") or json.dumps(f)
    return str(f)

def _refine(grade, topic, content, feedback, **kw):
    feedback_lines = "\n".join(f"- {_feedback_str(f)}" for f in feedback)
    return _call(REFINEMENT_SYSTEM,
        f"Grade: {grade}\nTopic: {topic}\n\n"
        f"Previous output:\n{json.dumps(content, indent=2)}\n\n"
        f"Reviewer feedback:\n" + feedback_lines, **kw)

def _pipeline(grade, topic, **kw):
    """
    Generator → Reviewer → (one refinement pass if fail)
    Returns all intermediate results so the UI can show each step.
    """
    # Step 1: Generator Agent
    generator_output = _generate(grade, topic, **kw)

    # Step 2: Reviewer Agent
    review = _review(grade, topic, generator_output, **kw)

    result = {
        "generator_output": generator_output,
        "review":           review,
        "refined_output":   None,
        "final_output":     generator_output,
    }

    # Step 3: Always run one refinement pass
    try:
        refined = _refine(grade, topic, generator_output, review.get("feedback", []), **kw)
        result["refined_output"] = refined
        result["final_output"]   = refined
    except Exception as e:
        import traceback; traceback.print_exc()
        result["refined_output"] = {"error": str(e)}
        result["final_output"]   = generator_output

    return result


# ── MCP tools (stdio — no API key, Claude Desktop is the LLM) ─────────────────

@mcp.tool()
def get_generator_prompt(grade: str, topic: str) -> str:
    """Returns system + user prompt for the Generator agent."""
    return json.dumps({
        "system": GENERATOR_SYSTEM,
        "user": f"Grade: {grade}\nTopic: {topic}",
    }, indent=2)

@mcp.tool()
def get_reviewer_prompt(grade: str, topic: str, content_json: str) -> str:
    """Returns system + user prompt for the Reviewer agent."""
    return json.dumps({
        "system": REVIEWER_SYSTEM,
        "user": f"Grade: {grade}\nTopic: {topic}\n\nContent to review:\n{content_json}",
    }, indent=2)

@mcp.tool()
def get_refiner_prompt(grade: str, topic: str, content_json: str, feedback_json: str) -> str:
    """Returns system + user prompt for the Refiner agent."""
    feedback = json.loads(feedback_json)
    return json.dumps({
        "system": REFINEMENT_SYSTEM,
        "user": (
            f"Grade: {grade}\nTopic: {topic}\n\n"
            f"Previous output:\n{content_json}\n\n"
            f"Reviewer feedback:\n" + "\n".join(f"- {f}" for f in feedback)
        ),
    }, indent=2)

@mcp.tool()
def validate_content(content_json: str) -> str:
    """Validates educational content JSON structure."""
    errors = []
    try:
        c = json.loads(content_json)
    except json.JSONDecodeError as e:
        return json.dumps({"valid": False, "errors": [f"Invalid JSON: {e}"]})
    if not c.get("explanation"):
        errors.append("Missing or empty 'explanation'.")
    mcqs = c.get("mcqs", [])
    if not (3 <= len(mcqs) <= 5):
        errors.append(f"Expected 3-5 MCQs, got {len(mcqs)}.")
    for i, q in enumerate(mcqs):
        if not q.get("question"):
            errors.append(f"MCQ {i+1}: missing 'question'.")
        if len(q.get("options", [])) != 4:
            errors.append(f"MCQ {i+1}: must have exactly 4 options.")
        import re
        if not re.search(r'[A-Da-d]', q.get("answer", "")):
            errors.append(f"MCQ {i+1}: 'answer' must contain A/B/C/D.")
    return json.dumps({"valid": len(errors) == 0, "errors": errors}, indent=2)


# ── REST API (HTTP mode — Ollama on server) ────────────────────────────────────

_default_backend = "ollama"
_default_api_key = ""


def build_rest_app():
    import traceback
    from starlette.applications import Starlette
    from starlette.routing import Route, Mount
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.middleware.cors import CORSMiddleware

    def _wrap(fn):
        async def handler(request: Request):
            try:
                body = await request.json()
                backend = body.get("backend", _default_backend)
                kw = {
                    "backend": backend,
                    "api_key": body.get("api_key", _default_api_key),
                    "model":   body.get("model", GROQ_MODEL if backend == "groq" else OLLAMA_MODEL),
                }
                return JSONResponse(fn(body, kw))
            except ConnectionError:
                return JSONResponse(
                    {"error": "Cannot reach Ollama. Is it running? Run: ollama serve"},
                    status_code=503)
            except Exception as e:
                traceback.print_exc()
                return JSONResponse({"error": str(e)}, status_code=500)
        return handler

    async def health(_req: Request):
        return JSONResponse({
            "status":  "ok",
            "backend": _default_backend,
            "model":   GROQ_MODEL if _default_backend == "groq" else OLLAMA_MODEL,
        })

    routes = [
        Route("/api/health",   health, methods=["GET"]),
        Route("/api/generate", _wrap(lambda b, kw: _generate(b["grade"], b["topic"], **kw)),        methods=["POST"]),
        Route("/api/review",   _wrap(lambda b, kw: _review(b["grade"], b["topic"], b["content"], **kw)), methods=["POST"]),
        Route("/api/refine",   _wrap(lambda b, kw: _refine(b["grade"], b["topic"], b["content"], b["feedback"], **kw)), methods=["POST"]),
        Route("/api/pipeline", _wrap(lambda b, kw: _pipeline(b["grade"], b["topic"], **kw)), methods=["POST"]),
        Mount("/mcp", app=mcp.streamable_http_app()),
    ]

    return CORSMiddleware(
        Starlette(routes=routes),
        allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
    )


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--http",    action="store_true")
    parser.add_argument("--port",    type=int, default=8000)
    parser.add_argument("--host",    type=str, default="0.0.0.0")
    parser.add_argument("--model",   type=str, default="", help="Override model name")
    parser.add_argument("--backend", type=str, default="ollama", choices=["ollama", "groq"],
                        help="LLM backend: ollama (local) or groq (cloud, free)")
    parser.add_argument("--api-key", type=str, default="",
                        help="Groq API key (get one free at console.groq.com)")
    args = parser.parse_args()

    _default_backend = args.backend
    _default_api_key = getattr(args, "api_key", "")

    if args.model:
        if args.backend == "groq":
            GROQ_MODEL = args.model
        else:
            OLLAMA_MODEL = args.model

    if args.http:
        import uvicorn
        model_name = GROQ_MODEL if args.backend == "groq" else OLLAMA_MODEL
        backend_url = GROQ_URL if args.backend == "groq" else OLLAMA_URL
        print(f"Server  : http://{args.host}:{args.port}", file=sys.stderr)
        print(f"Backend : {args.backend}  ({backend_url})", file=sys.stderr)
        print(f"Model   : {model_name}", file=sys.stderr)
        print(f"Health  : http://localhost:{args.port}/api/health", file=sys.stderr)
        uvicorn.run(build_rest_app(), host=args.host, port=args.port)
    else:
        print(f"MCP stdio — Claude Desktop is the LLM, no key needed.", file=sys.stderr)
        mcp.run(transport="stdio")
