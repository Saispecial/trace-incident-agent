# TRACE | IITM FedEx SMART Center Hackathon · Level 1

[Presentation and design](TRACE.pdf) · [Evidence record](replay.json) · [Synthetic input](incident.json)

Run **python demo.py** from this directory with Python 3.10+ and open http://127.0.0.1:8765. No packages, credentials, cloud calls or installation. Use sanitized fixtures only in this local console.

1. Investigate the drop from 100 to 37. Follow E5, E6, E1 and E0 from feed to dashboard. E7 corroborates rejection. The gateway recovered at E4.
2. Remove feed evidence. The agent should withhold attribution. Restore it and move the schema change after the first rejection to weaken the hypothesis.
3. Select normal traffic. The agent stops before checking dependencies.

## Reproduce or integrate

### Same number, different incident

Select **Scheduled dip**, then **Missed peak**. Both show 37 shipments. Their histories put the next sample at different phases of a three-sample cycle. TRACE expects 37 in the first case and 100 in the second. The second case triggers investigation.

Use evenly spaced history from oldest to newest. With at least six cycles, TRACE tests periods 2 through 12 samples on the latter half of history, predicting each point using only previous observations. It uses phase-specific medians only if total absolute error falls by more than half versus a running global median. Otherwise it retains the original baseline. Irregular sampling, recent schedule changes and short histories can produce misleading estimates.

In test_periods, each cycle starts at 37 and otherwise stays at 100. Over eleven cycle lengths, the original global median detector flagged 10 scheduled dips and caught 10 zero-throughput outages. The adaptive detector flagged zero scheduled dips and caught all 11 outages. These are controlled synthetic checks on a single pattern. The original replay and evidence IDs remain unchanged.

- python agent.py incident.json prints a JSON report. Use python agent.py - for a snapshot on stdin.
- python live.py telemetry.db board reads a consistent SQLite snapshot in read-only mode. Supply samples(minute,node,value), edges(child,parent), events(minute,node,kind,domain,source) as ordinary tables. See test_io.py for a runnable database fixture. Use an integer minute clock and at least five preceding numeric samples per target. Invoke per alert.
- python -m unittest -v runs the suite. The 100 parameter combinations reuse one topology and vary time and domain. They test invariance, not field accuracy.
- JSON contract follows incident.json. List every node in parents, including leaves. Times are minutes. Event columns match the database. Sources are audit, log, metric or test. See agent.py for event types and domains. Map platform-specific codes upstream. Unknown domains cannot win. No raw log parsing.
- E indices refer to zero-based snapshot event positions. N indices follow parent dictionary insertion order. Keep snapshots locally for lookup. Names are replaced, extra text is discarded and categories are allowlisted. Supply sanitized numeric telemetry and trusted schema mappings. Never put credentials in samples.

## Decision model and limits

TRACE 1.0 uses deterministic symbolic graph search. The alert threshold is the larger of 15% of the absolute median and three scaled median absolute deviations, with a positive floor. A deviation of at least half the absolute baseline is critical. A 60-minute window and 32 node checks bound each run. Follow upstream edges only through observed failures and restrict each parent to its child's first failure time. Dependencies receive queue priority.

Each failure earns one point, a preceding same-domain change three, a second source type within five minutes two, and an upstream path one. A subsequent same-domain health observation subtracts five. Require four points and a two-point lead over different node/domain pairs. Six points with complete coverage earns high confidence. Scores are ordinal. Correlated signals can mislead, a recovery can conceal a transient cause, and missing intermediate telemetry can break a path. Validate before action. No execution or remediation interface.

Runtime declaration in each report counts logical node checks, not SQL statements. No prompts, sampling, LLM, external services or tokens. Python standard library only. Development assisted by OpenAI Codex. All examples are synthetic.
