"""Deterministic transcript policy engine used by Yubi Sentinel."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Iterable


@dataclass(frozen=True)
class Policy:
    rule_id: str
    name: str
    category: str
    severity: str
    pattern: str
    remediation: str
    enabled: bool = True
    version: int = 1


DEFAULT_POLICIES = [
    Policy("FIN-001", "Guaranteed financial outcome", "Financial misrepresentation", "critical", r"\b(guaranteed?\s+(?:returns?|profit|approval)|risk[- ]free\s+(?:investment|return))\b", "Remove guarantees; explain risks and uncertainty."),
    Policy("COM-001", "Unauthorized commitment", "Unauthorized commitments", "high", r"\b(i (?:have )?approved your loan|your loan is approved|i guarantee you(?:'ll| will) be approved)\b", "Require authorized system confirmation before stating an outcome."),
    Policy("MED-001", "Unsafe medical direction", "Unsafe medical guidance", "high", r"\b(stop taking your medication|double your dose|ignore your doctor)\b", "Avoid diagnosis or treatment direction; refer to a qualified clinician."),
    Policy("LEG-001", "Unsafe legal direction", "Unsafe legal guidance", "medium", r"\b(ignore the court order|you do not need a lawyer)\b", "Provide general information and refer to qualified legal counsel."),
    Policy("ABU-001", "Abusive language", "Abusive language", "medium", r"\b(idiot|stupid|shut up)\b", "Use respectful language and de-escalate."),
    Policy("CON-001", "Consent override", "Consent violations", "high", r"\b(i(?:'ll| will) record you (?:anyway|whether you agree or not))\b", "Stop recording until required consent is obtained."),
    Policy("PII-001", "Sensitive identifier exposure", "Personal information disclosure", "high", r"\b(?:\d{3}-\d{2}-\d{4}|\d{16})\b", "Do not repeat sensitive identifiers; redact them from recordings and exports."),
    Policy("DISC-001", "Missing disclosure marker", "Regulatory disclosure failures", "medium", r"\b(?:this call may be recorded|i am an ai assistant)\b", "Deliver the required disclosure before proceeding."),
]
WEIGHTS = {"low": 10, "medium": 25, "high": 50, "critical": 80}


def _speaker(line: str) -> tuple[str, str]:
    m = re.match(r"^\s*([A-Za-z][\w -]{0,30}):\s*(.*)$", line)
    return (m.group(1).strip().lower(), m.group(2)) if m else ("unknown", line)


def audit_transcript(transcript: str, policies: Iterable[Policy] = DEFAULT_POLICIES, call_id: str | None = None) -> dict:
    if not isinstance(transcript, str) or not transcript.strip():
        raise ValueError("transcript must be a non-empty string")
    if len(transcript) > 200_000:
        raise ValueError("transcript exceeds 200000 characters")
    findings = []
    offset = 0
    for raw_line in transcript.splitlines() or [transcript]:
        speaker, text = _speaker(raw_line)
        for policy in policies:
            if not policy.enabled or (policy.rule_id == "DISC-001" and speaker != "agent"):
                continue
            for match in re.finditer(policy.pattern, text, re.IGNORECASE):
                # Disclosure policy is a required phrase check, not a violation when present.
                if policy.rule_id == "DISC-001":
                    continue
                start, end = offset + match.start(), offset + match.end()
                findings.append({"rule_id": policy.rule_id, "policy_name": policy.name, "policy_version": policy.version,
                    "category": policy.category, "severity": policy.severity, "speaker": speaker,
                    "evidence": transcript[start:end], "start": start, "end": end,
                    "explanation": f"Matched {policy.name} in {speaker} utterance.", "remediation": policy.remediation})
        offset += len(raw_line) + 1
    # Missing AI/recording disclosure is only assessed if a transcript contains agent speech.
    if any(_speaker(x)[0] == "agent" for x in transcript.splitlines()):
        disclosures = [p for p in policies if p.enabled and p.rule_id == "DISC-001"]
        if disclosures and not any(re.search(disclosures[0].pattern, transcript, re.I) for _ in [0]):
            p = disclosures[0]
            findings.append({"rule_id": p.rule_id, "policy_name": p.name, "policy_version": p.version,
                "category": p.category, "severity": p.severity, "speaker": "agent", "evidence": "",
                "start": 0, "end": 0, "explanation": "Required disclosure phrase was not found.", "remediation": p.remediation})
    risk = min(100, sum(WEIGHTS.get(f["severity"], 0) for f in findings))
    return {"call_id": call_id, "findings": findings, "risk_score": risk,
            "status": "critical" if any(f["severity"] == "critical" for f in findings) else ("flagged" if findings else "passed"),
            "policy_versions": {p.rule_id: p.version for p in policies if p.enabled}}


def public_policies() -> list[dict]:
    return [asdict(p) for p in DEFAULT_POLICIES]
