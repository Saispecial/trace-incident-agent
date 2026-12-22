"""Read one consistent telemetry snapshot from a local SQLite database."""
import sqlite3
import sys
import json
from pathlib import Path
from contextlib import closing
from agent import investigate


def snapshot(path, target):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        samples = db.execute("SELECT minute,value FROM samples WHERE node=? ORDER BY minute DESC LIMIT 61",(target,)).fetchall()
        if len(samples)<6:
            raise ValueError("Need at least five previous observations")
        now, value = samples[0]
        parents = {target:[]}
        for child, parent in db.execute("SELECT child,parent FROM edges ORDER BY child,parent"):
            parents.setdefault(child,[]).append(parent)
            parents.setdefault(parent,[])
        events = db.execute("SELECT minute,node,kind,domain,source FROM events WHERE minute BETWEEN ? AND ? ORDER BY minute,rowid",(now-60,now)).fetchall()
        return dict(target=target,time=now,value=value,history=[v for _,v in samples[:0:-1]],parents=parents,events=events)


if __name__ == "__main__":
    print(json.dumps(investigate(snapshot(*sys.argv[1:])),indent=2))
