"""Bounded, local frame diagnostics; no remote reporting."""
from collections import deque
from pathlib import Path
from math import ceil, isfinite
import json
import os

class FrameTelemetry:
    def __init__(self, limit=300):
        self.samples=deque(maxlen=limit)

    def record(self, **phases):
        self.samples.append({k:float(v) for k,v in phases.items()
                             if isinstance(v,(int,float)) and isfinite(v) and v>=0})

    def report(self):
        def stats(values):
            values=sorted(values)
            at=lambda p:round(values[max(0,ceil(p*len(values))-1)],3)
            return dict(p50_ms=at(.50),p95_ms=at(.95),max_ms=round(values[-1],3))
        keys=sorted({k for row in self.samples for k in row})
        return dict(schema=1,unit='milliseconds',samples=len(self.samples),
                    phases={k:stats([row[k] for row in self.samples if k in row]) for k in keys})

    def export(self,path,**metadata):
        path=Path(path)
        path.parent.mkdir(parents=True,exist_ok=True)
        temp=path.with_suffix(path.suffix+'.tmp')
        try:
            temp.write_text(json.dumps(dict(self.report(),metadata=metadata),indent=2),encoding='utf-8')
            os.replace(temp,path)
        finally:
            if temp.exists():temp.unlink()
        return path
