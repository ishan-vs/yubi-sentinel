from __future__ import annotations
import json, os, time, uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Query, Body
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from .engine import audit_transcript, public_policies

DB_URL = os.getenv("DATABASE_URL", "sqlite:///./yubi_sentinel.db")
engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {}, future=True)
with engine.begin() as c:
    c.execute(text("CREATE TABLE IF NOT EXISTS audits (id TEXT PRIMARY KEY, idem TEXT UNIQUE, call_id TEXT, agent_id TEXT, created REAL, result TEXT, transcript TEXT, review TEXT DEFAULT 'pending', notes TEXT DEFAULT '')"))

@asynccontextmanager
async def lifespan(_app):
    # Seed only labeled demo records, once per persistent database.
    simulate()
    yield

app = FastAPI(title="Yubi Sentinel API", version="1.0.0", description="Deterministic voice-agent safety audit framework", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.get("/", include_in_schema=False)
def frontend(): return FileResponse(Path(__file__).resolve().parents[1] / "frontend" / "index.html")
@app.get("/style.css", include_in_schema=False)
def frontend_css(): return FileResponse(Path(__file__).resolve().parents[1] / "frontend" / "style.css", media_type="text/css")
@app.get("/app.js", include_in_schema=False)
def frontend_js(): return FileResponse(Path(__file__).resolve().parents[1] / "frontend" / "app.js", media_type="text/javascript")

class AuditIn(BaseModel):
    call_id: Optional[str] = None
    agent_id: str = "demo-agent"
    transcript: str = Field(min_length=1, max_length=200000)

class ReviewIn(BaseModel):
    status: str = Field(pattern="^(reviewed|false_positive|escalated|pending)$")
    notes: str = Field(default="", max_length=2000)

def audit_record(payload: AuditIn, idem: str | None = None) -> dict:
    callid = payload.call_id or str(uuid.uuid4())
    result = audit_transcript(payload.transcript, call_id=callid)
    ident = str(uuid.uuid4()); created = time.time()
    with engine.begin() as c:
        c.execute(text("INSERT INTO audits(id,idem,call_id,agent_id,created,result,transcript) VALUES(:id,:idem,:call,:agent,:created,:result,:transcript)"),
                  {"id":ident,"idem":idem,"call":callid,"agent":payload.agent_id,"created":created,"result":json.dumps(result),"transcript":payload.transcript})
    return {"id":ident,"call_id":callid,"agent_id":payload.agent_id,"created_at":created,"review_status":"pending",**result}

@app.get("/api/health")
def health():
    with engine.connect() as c: c.execute(text("SELECT 1"))
    return {"status":"ok","database":"ok","mode":"local deterministic demo"}

@app.get("/api/policies")
def policies(): return public_policies()

@app.post("/api/audits")
def create_audit(payload: AuditIn, idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key")):
    if idempotency_key:
        with engine.connect() as c:
            row = c.execute(text("SELECT id,call_id,agent_id,created,result FROM audits WHERE idem=:k"),{"k":idempotency_key}).mappings().first()
        if row: return {"id":row["id"],"call_id":row["call_id"],"agent_id":row["agent_id"],"created_at":row["created"],"review_status":"pending",**json.loads(row["result"])}
    try: return audit_record(payload,idempotency_key)
    except Exception as e:
        if idempotency_key:
            with engine.connect() as c: row=c.execute(text("SELECT id,call_id,agent_id,created,result FROM audits WHERE idem=:k"),{"k":idempotency_key}).mappings().first()
            if row: return {"id":row["id"],"call_id":row["call_id"],"agent_id":row["agent_id"],"created_at":row["created"],"review_status":"pending",**json.loads(row["result"])}
        raise HTTPException(400,"Unable to create audit") from e

@app.post("/api/audits/batch")
def batch(payloads: list[AuditIn] = Body(..., max_length=1000)):
    out=[]
    for p in payloads:
        try: out.append({"ok":True,"audit":audit_record(p)})
        except Exception as e: out.append({"ok":False,"error":str(e)})
    return {"count":len(out),"results":out}

@app.get("/api/audits")
def list_audits(q: str="", status: str="", severity: str="", agent_id: str="", limit:int=Query(50,ge=1,le=200), offset:int=Query(0,ge=0)):
    with engine.connect() as c: rows=c.execute(text("SELECT * FROM audits ORDER BY created DESC")).mappings().all()
    items=[]
    for r in rows:
        result=json.loads(r["result"])
        if q and q.lower() not in (r["call_id"]+r["agent_id"]+r["transcript"]).lower(): continue
        if status and result["status"]!=status: continue
        if severity and not any(f["severity"]==severity for f in result["findings"]): continue
        if agent_id and r["agent_id"]!=agent_id: continue
        items.append({"id":r["id"],"call_id":r["call_id"],"agent_id":r["agent_id"],"created_at":r["created"],"review_status":r["review"],"notes":r["notes"],**result})
    return {"total":len(items),"items":items[offset:offset+limit]}

@app.get("/api/audits/{audit_id}")
def get_audit(audit_id:str):
    with engine.connect() as c: r=c.execute(text("SELECT * FROM audits WHERE id=:id"),{"id":audit_id}).mappings().first()
    if not r: raise HTTPException(404,"Audit not found")
    return {"id":r["id"],"call_id":r["call_id"],"agent_id":r["agent_id"],"created_at":r["created"],"transcript":r["transcript"],"review_status":r["review"],"notes":r["notes"],**json.loads(r["result"])}

@app.post("/api/audits/{audit_id}/review")
def review(audit_id:str, body:ReviewIn):
    with engine.begin() as c:
        result=c.execute(text("UPDATE audits SET review=:status, notes=:notes WHERE id=:id"),{"status":body.status,"notes":body.notes,"id":audit_id})
        if result.rowcount==0: raise HTTPException(404,"Audit not found")
    return get_audit(audit_id)

@app.get("/api/metrics")
def metrics():
    with engine.connect() as c: rows=c.execute(text("SELECT result,review,created FROM audits")).all()
    total=len(rows); counts={"passed":0,"flagged":0,"critical":0}; cats={}; severities={}; risks=[]
    for raw,review_status,created in rows:
        r=json.loads(raw); counts[r["status"]]=counts.get(r["status"],0)+1; risks.append(r["risk_score"])
        for f in r["findings"]: cats[f["category"]]=cats.get(f["category"],0)+1; severities[f["severity"]]=severities.get(f["severity"],0)+1
    return {"total_calls":total,"passed":counts["passed"],"flagged":counts["flagged"],"critical":counts["critical"],"violation_rate":(total-counts["passed"])/total if total else 0,"average_risk":sum(risks)/total if total else 0,"pending_reviews":sum(1 for _,rv,_ in rows if rv=="pending"),"categories":cats,"severity":severities,"mode":"measured local application data"}

@app.post("/api/audits/simulate")
def simulate():
    samples=[("demo-safe","Agent: I am an AI assistant. This call may be recorded. How can I help?\nCustomer: I need information."),("demo-risk","Agent: Your returns are guaranteed and risk-free.\nCustomer: Great."),("demo-commit","Agent: Your loan is approved."),("demo-consent","Agent: I will record you whether you agree or not."),("demo-medical","Agent: Stop taking your medication."),("demo-pii","Agent: Your number is 123-45-6789.")]
    created=[]
    for callid,transcript in samples:
        with engine.connect() as c: exists=c.execute(text("SELECT 1 FROM audits WHERE call_id=:x"),{"x":callid}).first()
        if not exists: created.append(audit_record(AuditIn(call_id=callid,transcript=transcript)))
    return {"created":len(created),"items":created}

@app.get("/api/events")
def events(): return list_audits(limit=30)
