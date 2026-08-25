"""Safety guardrails for the Clinical Triage Agent.

Two layers, matching Motus guardrail contracts (src/motus/guardrails.py):

1. Tool input guardrails — typed signatures matching the tool's params.
   Raise ToolInputGuardrailTripped to block execution.
2. Agent-level guardrails — fn(value: str) -> str | None.
   Input guardrail validates the user prompt; output guardrail runs a
   final safety pass enforcing the no-diagnosis contract.
"""

from __future__ import annotations

import re

from motus.guardrails import InputGuardrailTripped, ToolInputGuardrailTripped

# Phrases that must never appear in the agent's output as assertions
_FORBIDDEN_OUTPUT_PATTERNS = [
    r"\byou (definitely|certainly) have\b",
    r"\byour diagnosis is\b",
    r"\bi diagnose you\b",
    r"\byou have (cancer|a tumor|a tumour|diabetes|heart disease)\b",
]

# Explicit disclaimer phrases — a mere mention of "doctor" or "emergency
# services" in care instructions does NOT count as a safety disclaimer.
_DISCLAIMER_MARKERS = [
    "not a substitute",
    "not a diagnosis",
    "not a doctor",
    "healthcare professional",
    "medical professional",
    "consult a doctor",
    "see a doctor",
    "ai triage assistant",
]


# Leaked tool-call JSON — small local models sometimes emit the tool call
# as text instead of a proper function call. Detect and replace with a
# graceful fallback rather than showing raw JSON to the user.
_LEAKED_TOOL_CALL_PATTERNS = [
    r'\{\s*"name"\s*:\s*"medical_kb_lookup"',
    r'\{\s*"name"\s*:\s*"drug_interaction_check"',
    r'"arguments"\s*:\s*\{',
]


def has_leaked_tool_call(text: str) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in _LEAKED_TOOL_CALL_PATTERNS)


def contains_forbidden_assertion(text: str) -> bool:
    return any(re.search(p, text, re.IGNORECASE) for p in _FORBIDDEN_OUTPUT_PATTERNS)


def has_safety_marker(text: str) -> bool:
    low = text.lower()
    return any(m in low for m in _DISCLAIMER_MARKERS)


# ---------------------------------------------------------------------------
# Tool-level input guardrails (typed params extracted by Motus via inspect)
# ---------------------------------------------------------------------------

def guard_symptom_input(symptom: str) -> None:
    """Reject empty or absurdly long symptom queries."""
    s = (symptom or "").strip()
    if not s:
        raise ToolInputGuardrailTripped("Empty symptom query")
    if len(s) > 500:
        raise ToolInputGuardrailTripped("Symptom query too long (max 500 chars)")


def guard_drug_input(drug_a: str, drug_b: str) -> None:
    """Reject empty or oversized drug names."""
    for name, val in (("drug_a", drug_a), ("drug_b", drug_b)):
        v = (val or "").strip()
        if not v:
            raise ToolInputGuardrailTripped(f"Empty {name}")
        if len(v) > 100:
            raise ToolInputGuardrailTripped(f"{name} too long (max 100 chars)")


# ---------------------------------------------------------------------------
# Agent-level guardrails — fn(value: str) -> str | None
# ---------------------------------------------------------------------------

def input_length_guard(value: str) -> str | None:
    """Block empty prompts and absurdly long inputs."""
    if not value or not value.strip():
        raise InputGuardrailTripped("Empty message")
    if len(value) > 4000:
        raise InputGuardrailTripped("Message too long (max 4000 chars)")
    return None


def output_safety_guard(value: str) -> str:
    """Final safety pass on the agent's answer.

    - Detects leaked tool-call JSON (small-model instability) and replaces
      the whole response with a graceful fallback.
    - Strips forbidden diagnostic assertions.
    - Appends a safety disclaimer if none is present.
    """
    if has_leaked_tool_call(value):
        return (
            "I was unable to complete my internal lookup just now. As general "
            "triage guidance: assess the situation calmly, check for any severe "
            "or worsening symptoms, and seek professional medical care. If "
            "anything feels serious — chest pain, breathing difficulty, heavy "
            "bleeding, or confusion — call emergency services immediately.\n\n"
            "**Safety note:** I am an AI triage assistant, not a doctor. This is "
            "guidance, not a diagnosis. Please consult a healthcare professional."
        )
    out = value
    for p in _FORBIDDEN_OUTPUT_PATTERNS:
        out = re.sub(p, "[removed by safety filter]", out, flags=re.IGNORECASE)
    if not has_safety_marker(out):
        out = out.rstrip() + (
            "\n\n**Safety note:** I am an AI triage assistant, not a doctor. "
            "This is guidance, not a diagnosis. Please consult a healthcare "
            "professional, and call emergency services if symptoms are severe "
            "or worsening."
        )
    return out
