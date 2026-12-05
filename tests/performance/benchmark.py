"""Reproducible policy-engine microbenchmark; not an end-to-end capacity claim."""
import json, platform, statistics, sys, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from src.backend.engine import audit_transcript

def main(n=1000):
    transcript="Agent: I am an AI assistant. This call may be recorded. Your returns are guaranteed.\nCustomer: Please explain."
    lat=[]; start=time.perf_counter()
    for i in range(n):
        t=time.perf_counter(); audit_transcript(transcript,call_id=str(i)); lat.append((time.perf_counter()-t)*1000)
    elapsed=time.perf_counter()-start; ordered=sorted(lat)
    pct=lambda p: ordered[min(len(ordered)-1,int((len(ordered)-1)*p))]
    print(json.dumps({"kind":"policy-engine microbenchmark","records":n,"elapsed_seconds":elapsed,"throughput_per_second":n/elapsed,"p50_ms":statistics.median(lat),"p95_ms":pct(.95),"p99_ms":pct(.99),"environment":{"python":platform.python_version(),"platform":platform.platform()},"transcript_chars":len(transcript)},indent=2))
if __name__=='__main__': main(int(sys.argv[1]) if len(sys.argv)>1 else 1000)
