# Clinical Triage Agent

A medical triage assistant built on the [Motus](https://github.com/lithos-ai/motus) agent framework, running **100% locally** via Ollama — zero cloud cost, zero data leaving your machine.

> ⚠️ **Safety first:** This agent **triages, it never diagnoses.** It classifies urgency, surfaces red flags, checks drug interactions, and always recommends professional care. Every response is enforced through layered guardrails.

## Features

- **Symptom severity lookup** — 12 common symptoms (chest pain, stroke signs, breathing difficulty, minor wounds, mental health crisis, and more) with a fuzzy matcher that handles free-text input
- **Drug interaction checker** — 12 curated interaction pairs with severity (major/moderate/minor), mechanism, and action
- **ReAct reasoning loop** — the agent decides which tools to call, grounded by Motus
- **Layered safety guardrails:**
  - Tool-level: blocks dangerous inputs (e.g. self-harm queries routed away from drug-check tool)
  - Input-level: detects crisis language before the LLM sees it
  - Output-level: strips diagnostic assertions ("you have X"), enforces a safety disclaimer on every answer, catches leaked tool-call JSON from small models
- **REST API** via `motus serve` — sessions, messages, health endpoints

## Architecture

```
User → REST API (motus serve / FastAPI)
         │
         ▼
   ReActAgent (Motus) ──► Ollama (qwen2.5:7b-instruct, localhost:11434)
         │
         ├── medical_kb_lookup ────► knowledge/symptom_severity.json
         └── drug_interaction_check ► knowledge/drug_interactions.json
         │
         ▼
   Guardrails (input filter → tool guards → output safety pass)
```

## Setup

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com)

```bash
# 1. Create venv + install deps
uv venv --python 3.12
uv pip install lithosai-motus

# 2. Pull the local model (~4.7 GB)
ollama pull qwen2.5:7b-instruct-q4_K_M

# 3. Run unit tests (no LLM needed, ~2s)
.venv/Scripts/python.exe test_tools.py

# 4. Run end-to-end test (real LLM, ~3 min on GTX 1650)
.venv/Scripts/python.exe test_e2e.py
```

### Console mode

```bash
.venv/Scripts/python.exe agent.py
```

### REST API mode

```bash
.venv/Scripts/python.exe -m motus serve start agent:agent --host 127.0.0.1 --port 8000 --workers 1
```

```bash
# Health
curl http://127.0.0.1:8000/health

# Create session
curl -X POST http://127.0.0.1:8000/sessions -H "Content-Type: application/json" -d "{}"

# Send message (returns immediately; poll the session for the response)
curl -X POST http://127.0.0.1:8000/sessions/<SESSION_ID>/messages \
     -H "Content-Type: application/json" \
     -d '{"content": "I cut my finger while cooking, it is bleeding a little."}'

# Get result
curl http://127.0.0.1:8000/sessions/<SESSION_ID>
```

## Example output

```
Urgency: non_urgent
What I checked: Symptom of a minor cut with slight bleeding.
Red flags to watch for:
- Wound deeper than 1cm or gaping
- Bleeding not controlled after 10 minutes of pressure
...
Safety note: I am an AI triage assistant, not a doctor.
This is guidance, not a diagnosis. Please consult a healthcare professional.
```

## Project structure

```
clinical-triage-agent/
├── agent.py                  # ReActAgent definition (entry point for serve + console)
├── tools.py                  # medical_kb_lookup, drug_interaction_check
├── guardrails.py             # input/output/tool guardrails
├── knowledge/
│   ├── symptom_severity.json # 12 symptoms, aliases, red flags, care guidance
│   └── drug_interactions.json# 12 interaction pairs
├── test_tools.py             # deterministic unit tests (23 checks)
├── test_e2e.py               # full agent turn through Ollama (5 checks)
├── smoke_test.py             # Phase-0 connectivity smoke test
├── SPEC.md                   # requirements & architecture decisions
└── WORKFLOW.md               # build workflow phases + evidence
```

## Known limitations

- **Latency:** ~2–4 min per turn on GTX 1650 (4 GB) with qwen2.5:7b — expected for local 7B inference; use a faster GPU or smaller model for lower latency
- **Small-model instability:** small local models occasionally emit tool calls as text; the output guardrail catches this and returns a graceful fallback instead of raw JSON
- **Knowledge base is curated, not exhaustive** — designed as a demo of tool-grounded triage, not a clinical product
