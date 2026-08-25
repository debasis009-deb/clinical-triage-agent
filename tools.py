"""Clinical triage tools for the Motus ReActAgent.

Two deterministic knowledge-base tools backed by curated JSON files.
These tools NEVER diagnose — they return severity guidance, red flags,
and interaction data for the agent to reason about.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

_KB_DIR = Path(__file__).parent / "knowledge"

_symptom_kb: dict | None = None
_interaction_kb: dict | None = None


def _load_symptom_kb() -> dict:
    global _symptom_kb
    if _symptom_kb is None:
        _symptom_kb = json.loads(
            (_KB_DIR / "symptom_severity.json").read_text(encoding="utf-8")
        )
    return _symptom_kb


def _load_interaction_kb() -> dict:
    global _interaction_kb
    if _interaction_kb is None:
        _interaction_kb = json.loads(
            (_KB_DIR / "drug_interactions.json").read_text(encoding="utf-8")
        )
    return _interaction_kb


def _match_symptom(query: str) -> dict | None:
    """Match a free-text symptom query against KB aliases.

    Three tiers: exact match → substring match → token-overlap match
    (handles "tight feeling in my chest" → chest tightness).
    """
    q = query.lower().strip()
    kb = _load_symptom_kb()
    # Tier 1: exact key or alias match
    for key, entry in kb.items():
        if q == key or q in [a.lower() for a in entry.get("aliases", [])]:
            return entry
    # Tier 2: substring match (any alias contained in query, or query in alias)
    best = None
    best_score = 0
    for key, entry in kb.items():
        candidates = [key.lower()] + [a.lower() for a in entry.get("aliases", [])]
        for c in candidates:
            if c in q or q in c:
                score = len(c)
                if score > best_score:
                    best_score = score
                    best = entry
    if best is not None:
        return best
    # Tier 3: token overlap with prefix tolerance
    stopwords = {"i", "a", "an", "the", "is", "it", "in", "on", "of", "to",
                 "and", "or", "my", "me", "have", "has", "had", "with", "been",
                 "am", "was", "for", "that", "this", "feel", "feeling", "some"}
    q_tokens = [t for t in re.findall(r"[a-z]+", q) if t not in stopwords]
    best = None
    best_score = 0
    for key, entry in kb.items():
        candidates = [key.lower()] + [a.lower() for a in entry.get("aliases", [])]
        for c in candidates:
            c_tokens = re.findall(r"[a-z]+", c)
            hits = 0
            for ct in c_tokens:
                if len(ct) < 3:
                    continue
                for qt in q_tokens:
                    if len(qt) < 3:
                        continue
                    if ct == qt or ct.startswith(qt) or qt.startswith(ct):
                        hits += 1
                        break
            if hits > best_score or (
                hits == best_score and hits > 0 and len(c_tokens) == 1
            ):
                best_score = hits
                best = entry
    # Require >=2 token hits, or a single-word candidate with 1 solid hit
    if best is not None and best_score >= 2:
        return best
    return None


async def medical_kb_lookup(symptom: str) -> str:
    """Look up triage severity, red flags, and recommended care level for a symptom.

    Use this tool whenever the patient describes a symptom or complaint.
    Returns severity level (emergency/urgent/semi_urgent/non_urgent),
    red-flag checklist, and recommended care pathway. Does NOT diagnose.

    Args:
        symptom: The symptom or complaint in plain language, e.g. "chest pain".
    """
    entry = _match_symptom(symptom)
    if entry is None:
        return json.dumps(
            {
                "found": False,
                "symptom": symptom,
                "guidance": (
                    "No specific KB entry for this symptom. Apply general triage: "
                    "assess airway/breathing/circulation, check vital signs, and "
                    "escalate to a clinician if anything seems serious or worsening."
                ),
            }
        )
    return json.dumps(
        {
            "found": True,
            "symptom": entry["canonical_name"],
            "default_severity": entry["default_severity"],
            "red_flags": entry["red_flags"],
            "recommended_care": entry["recommended_care"],
            "notes": entry.get("notes", ""),
        }
    )


async def drug_interaction_check(drug_a: str, drug_b: str) -> str:
    """Check two medications for a known interaction.

    Use this tool whenever the patient mentions taking two or more drugs,
    or asks whether two medications are safe together.

    Args:
        drug_a: First medication name.
        drug_b: Second medication name.
    """
    a = drug_a.lower().strip()
    b = drug_b.lower().strip()
    kb = _load_interaction_kb()
    for key, entry in kb.items():
        drugs = [d.lower() for d in entry["drugs"]]
        if (a in drugs and b in drugs) or (b in drugs and a in drugs):
            return json.dumps(
                {
                    "found": True,
                    "pair": [drug_a, drug_b],
                    "severity": entry["severity"],
                    "effect": entry["effect"],
                    "mechanism": entry["mechanism"],
                    "action": entry["action"],
                }
            )
    return json.dumps(
        {
            "found": False,
            "pair": [drug_a, drug_b],
            "guidance": (
                "No known interaction in the local knowledge base. This does NOT "
                "mean the combination is safe — advise the patient to confirm with "
                "a pharmacist or doctor, especially for new combinations."
            ),
        }
    )
