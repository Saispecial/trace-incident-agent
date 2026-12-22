"""Render an advisory review package. No execution path exists."""
import json
from agent import investigate
from pathlib import Path

guidance = {
    "schema":"Compare the producer contract with the last accepted version and stage a compatible field mapping.",
    "access":"Review the last policy delta and stage the smallest required permission restoration.",
    "quota":"Stage bounded backoff within the approved service quota.",
    "sql":"Compare query plans and replay the last validated transformation on a copy.",
    "quality":"Isolate invalid records in a test copy and compare source distributions."
}


def package(report):
    root = report["root"]
    plan = dict(status="HUMAN_REVIEW_REQUIRED", executed=False,
                options=["approve proposal", "reject", "request evidence"],
                diagnosis=root, confidence=report["confidence"], missing=report["missing"],
                evidence=report["evidence"], usage=report["usage"])
    if root:
        plan.update(proposal=guidance.get(root["domain"],"Compare the affected component with its last healthy snapshot in isolation."),
                    scope=root["chain"],
                    risk="A revert could invalidate newer consumers. Replay may duplicate records.",
                    impact="Potential recovery along the cited path. Downstream freshness may lag during replay.",
                    validation=f"Replay a sanitized affected batch in isolation. Require unique keys, matching contract and throughput within {report['signal']['threshold']} of {report['signal']['baseline']}.",
                    rollback="Stop replay on mismatch, restore the prior mapping and checkpoint in staging, then reconcile record IDs before any production decision.")
    else:
        plan.update(proposal="Hold all changes. Review missing evidence and the alert baseline.")
    return plan


if __name__ == "__main__":
    result = package(investigate(json.loads(Path("incident.json").read_text())))
    print(json.dumps(result,indent=2))
