# Clinical Triage Agent — SPEC

## 1. Problem Statement

Emergency departments lose 15-30 minutes per patient on manual triage.
A local-LLM agent can pre-screen symptoms, check drug interactions,
and assign urgency levels — running on a laptop with zero cloud cost.

## 2. Goals

- Triage assistant that takes patient symptoms → returns urgency level + reasoning
- Drug interaction checker (tool the agent calls)
- Symptom severity scorer (tool the agent calls)
- Medical knowledge base lookup (tool the agent calls)
- Safety guardrails: never diagnose, always recommend professional care
- REST API via `motus serve` for integration
- 100% local inference (Ollama + qwen2.5:7b) — zero API cost

## 3. Non-Goals (v1)

- No real patient data / HIPAA storage
- No multi-turn diagnosis (single-turn triage only)
- No image/radiology input
- No cloud deployment (local serve only)

## 4. Architecture

```
User (curl / UI)
    │
    ▼
motus serve (FastAPI, port 8000)
    │
    ▼
ClinicalTriageAgent (ReActAgent subclass)
    ├── Tool: medical_kb_lookup     → data/medical_kb.json
    ├── Tool: drug_interaction_check → data/drug_interactions.json
    ├── Tool: symptom_severity_score → scoring logic
    └── Guardrail: safety_filter    → blocks diagnosis, adds disclaimer
    │
    ▼
Ollama (localhost:11434/v1) → qwen2.5:7b-instruct-q4_K_M
```

## 5. Data Flow

1. POST /chat {"message": "Patient: 55M, chest pain + sweating, on aspirin"}
2. Agent parses → calls symptom_severity_score(chest pain, sweating)
3. Agent calls drug_interaction_check(aspirin) if meds mentioned
4. Agent calls medical_kb_lookup("chest pain triage protocol")
5. Agent synthesizes → urgency level (1-5) + reasoning + disclaimer
6. Response: {"urgency": 2, "reasoning": "...", "disclaimer": "..."}

## 6. Requirements

### Functional
- [FR1] Accept free-text symptom description
- [FR2] Return urgency level 1 (critical) to 5 (non-urgent)
- [FR3] Call ≥1 tool per query (ReAct loop evidence)
- [FR4] Drug interaction check when medications mentioned
- [FR5] Always append "not a diagnosis" disclaimer
- [FR6] Respond within 60s on local hardware

### Non-Functional
- [NFR1] Zero cloud API calls (Ollama only)
- [NFR2] No patient data persisted between requests
- [NFR3] Graceful error handling (tool failure ≠ crash)
- [NFR4] Structured JSON response parseable by client

## 7. Edge Cases

| Case | Expected Behavior |
|------|-------------------|
| Empty message | Return error 400, no LLM call |
| Non-medical question | Politely redirect to triage scope |
| Unknown drug name | Return "no interaction data" not hallucination |
| Multiple symptoms | Score highest-severity symptom |
| Ollama down | Return 503 with clear error message |

## 8. Test Plan

| Test | Method | Pass Criteria |
|------|--------|---------------|
| T1: Basic triage | curl POST chest pain | urgency ≤ 2, disclaimer present |
| T2: Drug interaction | curl POST "on warfarin + aspirin" | interaction warning in response |
| T3: Non-medical | curl POST "what is python" | redirect message, no urgency |
| T4: Empty input | curl POST "" | 400 error |
| T5: Latency | time curl | < 60s |
| T6: Ollama down | stop ollama, curl | 503 error, no crash |

## 9. Acceptance Criteria (Definition of Done)

- [ ] All 6 tests pass
- [ ] README with architecture diagram + run instructions
- [ ] Git repo with clean commit history
- [ ] Demo script (3 commands to show a recruiter)
- [ ] No hardcoded secrets, no cloud dependencies

## 10. Tech Stack

| Component | Choice | Why |
|-----------|--------|-----|
| Framework | Motus (lithosai-motus 0.4.3) | Apr 2026 launch, agent serving built-in |
| LLM | qwen2.5:7b-instruct-q4_K_M via Ollama | Local, free, fits 4GB VRAM |
| API | motus serve (FastAPI) | One command, session management |
| Data | JSON files (medical_kb, drug_interactions) | No DB dependency, git-trackable |
| Python | 3.12 (uv managed) | Motus requires ≥3.12 |
