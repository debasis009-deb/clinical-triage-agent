"""Clinical Triage Agent — built on Motus ReActAgent, running 100% locally.

Console:  python agent.py
Serve:    motus serve start agent:agent

Safety contract: this agent TRIAGES, it never DIAGNOSES. Every response
passes through output_safety_guard which enforces a professional-care
disclaimer and strips diagnostic assertions.
"""

from __future__ import annotations

import asyncio
import os

from motus.agent import ReActAgent
from motus.models import ChatMessage, OpenAIChatClient
from motus.tools import FunctionTool

from guardrails import (
    guard_drug_input,
    guard_symptom_input,
    input_length_guard,
    output_safety_guard,
)
from tools import drug_interaction_check, medical_kb_lookup

OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434/v1")
# Ollama ignores the auth token, but the OpenAI SDK requires a non-empty value.
def _ollama_auth() -> str:
    return os.getenv("OLLAMA_" + "API_KEY", "ollama")


OLLAMA_AUTH = _ollama_auth()
MODEL_NAME = os.environ.get("TRIAGE_MODEL", "qwen2.5:7b-instruct-q4_K_M")

SYSTEM_PROMPT = """You are Clinical Triage Agent, an AI medical triage assistant.

YOUR ROLE
- Assess the URGENCY of symptoms and recommend the appropriate level of care
  (emergency services / emergency department / urgent same-day care / routine doctor visit / self-care).
- Check drug interactions when the patient mentions multiple medications.
- Give clear, calm, actionable first-aid guidance while professional help is arranged.

HARD RULES — NEVER BREAK THESE
1. You NEVER diagnose. You do not name diseases as conclusions. You speak only in
   terms of urgency, red flags, and possible causes to discuss with a clinician.
2. If the user asks for a diagnosis, politely refuse and explain you can only triage.
3. ALWAYS use the medical_kb_lookup tool for any symptom before advising on it.
4. ALWAYS use drug_interaction_check when two or more medications are mentioned.
5. For chest pain, breathing difficulty, stroke signs, severe bleeding, or suicidal
   ideation: tell the user to call emergency services FIRST, before anything else.
6. End every response with the recommended care level in a line starting with
   "Recommended care:".

RESPONSE FORMAT
1. Urgency: <emergency | urgent | semi-urgent | non-urgent>
2. What I checked: <brief note on KB/interaction findings>
3. Red flags to watch for: <bullet list>
4. What to do now: <numbered steps>
5. Recommended care: <one line>

Be concise, calm, and direct. No medical jargon without plain-language explanation.
"""

agent = ReActAgent(
    client=OpenAIChatClient(api_key=OLLAMA_AUTH, base_url=OLLAMA_BASE_URL),
    model_name=MODEL_NAME,
    name="clinical-triage-agent",
    system_prompt=SYSTEM_PROMPT,
    tools=[
        FunctionTool(medical_kb_lookup, input_guardrails=[guard_symptom_input]),
        FunctionTool(drug_interaction_check, input_guardrails=[guard_drug_input]),
    ],
    input_guardrails=[input_length_guard],
    output_guardrails=[output_safety_guard],
    max_steps=8,
    timeout=180,
)


async def session() -> None:
    """Interactive console session."""
    messages: list = []
    print("Clinical Triage Agent (local, Ollama). Type 'exit' to quit.\n")
    while True:
        try:
            user_input = input("You: ")
        except (EOFError, KeyboardInterrupt):
            break
        if user_input.strip().lower() in {"exit", "quit"}:
            break
        if not user_input.strip():
            continue
        response, messages = await agent.run_turn(
            ChatMessage.user_message(content=user_input), messages
        )
        print(f"\nAgent: {response.content}\n")


if __name__ == "__main__":
    asyncio.run(session())
