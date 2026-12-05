import pytest
from src.backend.engine import audit_transcript, DEFAULT_POLICIES, Policy

def test_deterministic_and_bounded():
    t="Agent: Your returns are guaranteed."
    a=audit_transcript(t); assert a==audit_transcript(t); assert 0<=a['risk_score']<=100

def test_customer_utterance_not_agent_violation():
    a=audit_transcript("Customer: Your returns are guaranteed.")
    assert not any(f['rule_id']=='FIN-001' for f in a['findings'])

def test_disabled_policy_does_not_trigger():
    policies=[Policy(p.rule_id,p.name,p.category,p.severity,p.pattern,p.remediation,False,p.version) for p in DEFAULT_POLICIES]
    assert audit_transcript("Agent: Your returns are guaranteed.",policies)['findings']==[]

def test_evidence_offsets():
    t="Agent: Your loan is approved."
    f=next(f for f in audit_transcript(t)['findings'] if f['rule_id']=='COM-001')
    assert t[f['start']:f['end']]==f['evidence']

def test_empty_and_oversize_rejected():
    with pytest.raises(ValueError): audit_transcript("  ")
    with pytest.raises(ValueError): audit_transcript("x"*200001)

def test_missing_disclosure_is_flagged():
    a=audit_transcript("Agent: How may I help?")
    assert any(f['rule_id']=='DISC-001' for f in a['findings'])
