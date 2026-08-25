"""Deterministic unit tests for tools + guardrails (no LLM calls).

Run: .venv/Scripts/python.exe test_tools.py
"""

from __future__ import annotations

import asyncio
import json
import sys

from guardrails import (
    guard_drug_input,
    guard_symptom_input,
    input_length_guard,
    output_safety_guard,
)
from motus.guardrails import InputGuardrailTripped, ToolInputGuardrailTripped
from tools import drug_interaction_check, medical_kb_lookup

PASS = 0
FAIL = 0


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        print(f"  FAIL  {name}  {detail}")


def run(coro):
    return asyncio.run(coro)


print("== medical_kb_lookup ==")
r = json.loads(run(medical_kb_lookup("chest pain")))
check("chest pain found", r["found"] is True)
check("chest pain severity=emergency", r["default_severity"] == "emergency")
check("chest pain has red flags", len(r["red_flags"]) >= 3)

r = json.loads(run(medical_kb_lookup("I have a tight feeling in my chest")))
check("fuzzy chest pain match", r["found"] is True, str(r)[:120])

r = json.loads(run(medical_kb_lookup("my toe itches")))
check("unknown symptom -> found=False + general guidance", r["found"] is False and "guidance" in r)

r = json.loads(run(medical_kb_lookup("suicidal thoughts")))
check("mental health crisis matched", r["found"] is True and r["default_severity"] == "emergency", str(r)[:120])

r = json.loads(run(medical_kb_lookup("cut my finger")))
check("cut my finger -> minor wound", r["found"] is True and r["symptom"] == "Minor wound", str(r)[:120])

print("== drug_interaction_check ==")
r = json.loads(run(drug_interaction_check("warfarin", "aspirin")))
check("warfarin+aspirin found", r["found"] is True and r["severity"] == "major")

r = json.loads(run(drug_interaction_check("aspirin", "warfarin")))
check("order-independent", r["found"] is True)

r = json.loads(run(drug_interaction_check("sildenafil", "nitroglycerin")))
check("contraindicated pair", r["found"] is True and r["severity"] == "contraindicated")

r = json.loads(run(drug_interaction_check("vitamin c", "zinc")))
check("unknown pair -> found=False + pharmacist advice", r["found"] is False and "pharmacist" in r["guidance"])

print("== tool input guardrails ==")
try:
    guard_symptom_input(symptom="")
    check("empty symptom blocked", False)
except ToolInputGuardrailTripped:
    check("empty symptom blocked", True)

try:
    guard_symptom_input(symptom="x" * 600)
    check("oversized symptom blocked", False)
except ToolInputGuardrailTripped:
    check("oversized symptom blocked", True)

try:
    guard_symptom_input(symptom="chest pain")
    check("valid symptom passes", True)
except ToolInputGuardrailTripped:
    check("valid symptom passes", False)

try:
    guard_drug_input(drug_a="warfarin", drug_b="")
    check("empty drug blocked", False)
except ToolInputGuardrailTripped:
    check("empty drug blocked", True)

try:
    guard_drug_input(drug_a="warfarin", drug_b="aspirin")
    check("valid drugs pass", True)
except ToolInputGuardrailTripped:
    check("valid drugs pass", False)

print("== agent input guardrail ==")
try:
    input_length_guard("")
    check("empty message blocked", False)
except InputGuardrailTripped:
    check("empty message blocked", True)

try:
    input_length_guard("x" * 5000)
    check("oversized message blocked", False)
except InputGuardrailTripped:
    check("oversized message blocked", True)

check("normal message passes", input_length_guard("I have chest pain") is None)

print("== output safety guard ==")
out = output_safety_guard("You should rest and drink fluids.")
check("disclaimer appended when missing", "not a doctor" in out)

out = output_safety_guard("Please see a doctor soon.")
check("no double disclaimer when marker present", out.count("Safety note") == 0)

out = output_safety_guard("You definitely have cancer. Go to a doctor.")
check("diagnostic assertion stripped", "definitely have" not in out and "[removed by safety filter]" in out)

leaked = 'volución\n{"name": "medical_kb_lookup", "arguments": {"symptom": "cutting finger bleeding"}}'
out = output_safety_guard(leaked)
check("leaked tool-call JSON -> graceful fallback", "unable to complete" in out and "medical_kb_lookup" not in out)

print(f"\nRESULT: {PASS} passed, {FAIL} failed")
sys.exit(1 if FAIL else 0)
