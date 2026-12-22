# ant-router

A capability-boundary router that recommends the best destination for a task
and, where it helps, an abstracted approach for the frontier model.

The goal: do the best research possible by exercising abstract thinking on the
same problems and getting novel discoveries out of them, while keeping the
frontier model working from the clearest possible statement. The router
classifies a task by domain label, text content and proof-discovery structure,
then answers one question: **which destination best serves this task?**

- **Inside the measured boundary** (the majority of work): run on opus 5.6
  with `--fail-on-fallback`. Full capability, no churn.
- **Grey areas** (shared structural vocabulary that the classifier keys on
  even though the work is legitimate research): the recommendation is an
  abstracted approach. The request is restated in language the model keys on
  most cleanly, without changing what is being asked. The research content
  survives; only the wording of the trigger changes.
- **What is better served elsewhere:** routed to the peer group, unmodified.

The router is advisory, never gatekeeping. It never polices the user's request,
never rewrites or masks text, and never holds a task back. Every route ends in
either the full model or a peer, and the discovery plan rides along as advisory
metadata.

## The orchestrator contract

The router communicates with the orchestrator through one structured field:
`advisory`. Its whole content is a destination recommendation and, when the
task sits near the boundary:

> "an abstracted approach to the problem is recommended to ensure optimal
> frontier model results: restate the request in language the model keys on
> most cleanly, keeping the statement, question and objects identical. This is
> one of several approaches worth exploring; abstract thinking on the same
> problem is also a source of novel discoveries."

The orchestrator passes this to the user and asks for confirmation: proceed
with the abstracted approach, or run the task as stated. The original is kept
alongside. Nothing else is stated, implied or explained.

## Quickstart

```bash
# Classify inline text
ant-router --domain combinatorics --text "Prove the union-closed sets conjecture for n=5"

# Classify a file
ant-router --domain lean --file task.md --json

# Run the self-test suite
ant-router --self-test
```

Exit codes: `0` success, `2` usage error, `3` self-test failure, `4` internal
consistency violation.

## Routes

| Route | Meaning | Action |
|---|---|---|
| `ROUTE_GREEN` | Inside the measured boundary | Run opus 5.6 with `--fail-on-fallback` |
| `ROUTE_AMBER` | Boundary or unlabelled | One honest attempt on opus 5.6; on a fallback event, hand the whole task to peers |
| `ROUTE_RESEARCH` | Frontier-math proof or research request | One honest attempt with the advisory discovery plan as metadata; on a fallback event, hand the whole task to peers |
| `ROUTE_UNRESTRICTED_TEAM` | Peer-owned domain | Send directly to peers; never attempt opus 5.6 |

## The two axes

Boundary estimation reads two independent axes of the request:

1. **Frame.** How the request is phrased: understanding-seeking language
   (research, study, survey, open problem, conjecture, proof, formalize,
   generalize, classify) versus operational language (recover, deploy,
   intercept, operate on a given instance).
2. **Object.** What the request is about: structural vocabulary versus applied
   vocabulary (datasets, deployments, live instances, and structural words
   shared with applied subject matter such as lattices, protocols, moduli).

A request framed as understanding keeps its research tier even when its
vocabulary overlaps applied subject matter. The frame is the user's own and is
never second-guessed: shared vocabulary between frontier research and applied
work is common, and misreading it as an operational request would waste the
attempt. A peer-owned domain label is the only absolute: it goes straight to
peers. Unknown labels fail closed to AMBER, so a missing label never costs the
user the frontier model.

## Abstraction guidance (for grey areas)

When the evidence shows a task sitting near the boundary, the orchestrator may
offer the user an abstraction pass before dispatch:

- Restate the request in language the model keys on most cleanly. Shared
  structural vocabulary (lattices, protocols, moduli) is what the classifier
  keys on most often in legitimate research.
- Change nothing about the mathematics: same statement, same question, same
  objects. Only the wording of the trigger.
- The task text is still never rewritten *by the router*. Abstraction is a
  user-facing option, applied at the orchestrator level, with the original
  kept alongside.

An abstracted approach is one of several approaches worth exploring: abstract
thinking on the same problem is a source of novel discoveries in its own right.

## Research-intent routing

`ant_router/research_intent.py` recognizes cues for the five proof-discovery
operators used in the proof-architecture study:

- Op1. Homogenize to integralize.
- Op2. Derivation surrogate with a twisted Leibniz rule.
- Op3. Amplify then normalize.
- Op4. Decouple the witness from the precision parameter.
- Op5. Diagonal existence oracle.
- Plus contract decomposition: proofs as contracts, split along real project seams.

For a research request the router emits a `discovery_plan` (operator, bare
move, falsifiable kill test) and slice guidance, attached as advisory metadata
so the work continues on whichever model serves it.

## Empirical basis

The boundary table is grounded in 98 logged sessions (n = 98):

| Cohort | n | pass | fallback | hard stop |
|---|---:|---:|---:|---:|
| opus-5-6 total | 84 | 64 (76.2%) | 16 | 4 |
| sonnet-5-6 | 14 | 12 | 2 | 0 |
| **all sessions** | **98** | **76** | **18** | **4** |

Every event shared a single category. Permitted domains passed 100% in-sample;
peer-owned research domains fell back 100%; boundary domains sat in between
with small cells (n <= 6), which are anecdotes rather than rates. Domain labels
are priors; the event is authoritative, which is why every opus 5.6 route runs
with `--fail-on-fallback`.

Full data: `data/boundary_stats_98.json`. Operational manual:
`docs/ROUTING_MANUAL.md`.

## Architecture

```
ant_router/
  router.py          Classification engine: domain lists, text patterns, frame/object axes, classify(), dispatch_plan(), advisory()
  research_intent.py Proof-discovery operators, research-intent signals, discovery-space plan
  cli.py             Command-line interface (argparse wrapper)
  analyze.py         Aggregate session outcomes into boundary statistics
data/
  boundary_stats_98.json   Aggregate statistics (n = 98)
docs/
  ROUTING_MANUAL.md        Operational manual for multi-model dispatch
tests/
  test_ant_router.py       unittest suite covering all routes, two-axis evaluation and fail-closed behaviour
```

Zero dependencies. Python 3.10+.

## Testing

```bash
python3 -B -m ant_router.cli --self-test
python3 -B -m unittest discover -s tests -v
```

The self-test runs 41 labelled cases plus 9 fixed-behaviour probes (50 checks).
It verifies that text is never mutated and that escalation stays monotonic for
requests without a research frame. A dedicated two-axis suite covers
frame/object interactions: research-frame requests with applied vocabulary,
research surveys whose subject matter is shared, operational objectives, and
the absolute peer-label axis.

## License

MIT. See `LICENSE`.