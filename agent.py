"""TRACE | best-first search over a time-constrained dependency graph."""
import json
import sys
from statistics import median
from pathlib import Path

# Operator vocabulary only. Raw text never enters reports or a command.
DOMAINS = "schema access capacity network quality sql code quota config dependency".split()
KINDS = ("change", "error", "healthy", "rejection", "timeout")


def baseline_window(series):
    """Choose a repeating regime by rolling one-step absolute error."""
    n = len(series)
    if n < 12:
        return series, None
    holdout = range(n//2, n)
    naive = sum(abs(series[i]-median(series[:i])) for i in holdout)
    choices = []
    for period in range(2, min(12, n//6)+1):
        loss = sum(abs(series[i]-median(series[i-period::-period])) for i in holdout)
        choices.append((loss, period))
    loss, period = min(choices)
    if loss < naive * .5:
        return series[n-period::-period], period
    return series, None


def investigate(data, budget=32):
    nodes = list(data["parents"])
    target = data["target"]
    ids = {n: f"N{i}" for i, n in enumerate(nodes)}
    series, period = baseline_window(data["history"])
    base = median(series)
    noise = median(abs(v - base) for v in series)
    limit = max(3 * 1.4826 * noise, .15 * abs(base), 1e-9)
    delta = abs(data["value"] - base)
    trace, evidence, candidates, gaps = [], [], [], []
    report = dict(signal=dict(node=ids[target], baseline=base, deviation=delta,
                              threshold=limit, observed=data["value"], time=data["time"]),
                  outcome="false alarm" if delta <= limit else "incident",
                  severity="none" if delta <= limit else "critical" if delta >= .5*abs(base) else "major",
                  evidence=evidence, investigation=trace, alternatives=candidates,
                  missing=gaps, root=None, confidence="low")
    if period:
        report["signal"].update(period=period, phase_samples=len(series))
    queue = [(target, data["time"], [], [])] if delta > limit else []
    seen = set()
    while queue and len(trace) < budget:
        node, cutoff, path, refs = queue.pop(0)
        if (node, cutoff) in seen:
            continue
        seen.add((node, cutoff))
        chain = [ids[node]] + path
        rows = []
        for i, raw in enumerate(data["events"]):
            tm, name, kind, domain, source = raw[:5]
            if name != node or not data["time"]-60 <= tm <= cutoff or kind not in KINDS:
                continue
            event = dict(id=f"E{i}", time=tm, node=ids[node], kind=kind,
                         domain=domain if domain in DOMAINS else "unknown",
                         source=source if source in ("audit", "log", "metric", "test") else "other")
            rows.append(event)
            evidence.append(event)
        rows.sort(key=lambda e: e["time"])
        failures = [e for e in rows if e["kind"] in ("error", "timeout", "rejection")]
        trace.append(dict(check=ids[node], before=cutoff, records=[e["id"] for e in rows],
                          purpose="verify symptom" if not path else "test upstream propagation"))
        if not failures:
            gaps.append(f"Need failure telemetry for {ids[node]} before {cutoff}")
        for f in failures:
            same = [r for r in rows if r["domain"] == f["domain"]]
            changes = [r for r in same if r["kind"] == "change" and r["time"] < f["time"]]
            change = changes[-1] if changes else None
            conflict = [r["id"] for r in same if r["kind"] == "healthy" and r["time"] >= f["time"]]
            sources = {r["source"] for r in same if r["kind"] in ("error","rejection","timeout")
                       and r["source"] != "other" and abs(r["time"]-f["time"]) <= 5}
            score = 1 + 3*bool(change) + 2*(len(sources)>1) + bool(path) - 5*bool(conflict)
            citations = ([change["id"]] if change else []) + [f["id"]] + refs
            candidates.append(dict(node=ids[node], domain=f["domain"], score=score,
                                   chain=chain, citations=citations, counterevidence=conflict,
                                   corroboration=[r["id"] for r in same if r["source"] in sources
                                                  and abs(r["time"]-f["time"]) <= 5 and r["kind"] in ("error","timeout","rejection")]))
        # Follow the first failure upstream, prioritizing propagation symptoms.
        if failures:
            first = failures[0]
            for parent in data["parents"][node]:
                if ids[parent] not in chain:
                    item = (parent, first["time"], chain, [first["id"]] + refs)
                    if first["domain"] == "dependency":
                        queue.insert(0, item)
                    else:
                        queue.append(item)
    if queue:
        gaps.append("Read budget exhausted")
    evidence[:] = sorted({e["id"]: e for e in evidence}.values(), key=lambda e:e["time"])
    candidates.sort(key=lambda h:-h["score"])
    if candidates:
        best = candidates[0]
        rival = next((h for h in candidates if (h["node"],h["domain"]) !=
                      (best["node"],best["domain"])), None)
        if (best["score"] >= 4 and not queue and best["domain"] != "unknown"
                and (not rival or best["score"]-rival["score"] >= 2)):
            report.update(root=best, confidence="high" if best["score"] >= 6 and not gaps else "medium")
    if delta > limit and not report["root"]:
        gaps.append("Obtain an independent check or time-matched change record to separate causes")
    report["usage"] = dict(model="TRACE symbolic search 1.0", tokens=0, tool_calls=len(trace),
                           budget=budget, external_services=[], seed=None, prompts=[])
    return report


if __name__ == "__main__":
    raw = sys.stdin.read() if sys.argv[1:] == ["-"] else Path(sys.argv[1] if len(sys.argv)>1 else "incident.json").read_text()
    print(json.dumps(investigate(json.loads(raw)), indent=2))
