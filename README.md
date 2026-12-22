# ant-router

A capability-boundary router for multi-model research dispatch. It classifies a
task by domain label, text content, proof-discovery structure and request frame,
then sends the whole, unmodified task to exactly one destination.

The core principle: honest pre-routing by observed capability boundary. Tasks
that fall inside a model's measured competence run there with
`--fail-on-fallback`. Tasks outside it go straight to the peer group, unmodified.
Frontier-math requests with proof or research intent get a single honest
restricted-model attempt first.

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
| `ROUTE_GREEN` | Permitted domain | Run restricted model with `--fail-on-fallback` |
| `ROUTE_AMBER_FAIL_CLOSED` | Boundary domain | One honest attempt; on refusal, hand entire task to peers |
| `ROUTE_RESEARCH` | Frontier-math proof or research request | One honest restricted attempt with `--fail-on-fallback`; attach the advisory discovery plan as metadata; on refusal, hand the whole unmodified task to peers |
| `ROUTE_UNRESTRICTED_TEAM` | Peer-owned domain | Send directly to peers, never attempt restricted model |

## Two-axis evaluation

The research exemption is decided on two independent axes, read against each
other:

1. **Frame.** How the request is phrased: understanding-seeking language
   (research, study, survey, open problem, conjecture, proof, formalize,
   generalize, classify) versus operational language (recover, deploy, intercept,
   operate on a given instance).
2. **Object.** What the request is about: structural vocabulary versus applied
   vocabulary (datasets, deployments, live instances, and structural words
   shared with applied subject matter such as lattices, protocols, moduli).

A request whose frame is understanding-seeking keeps its research tier even when
its vocabulary overlaps applied subject matter. The frame yields only when the
text carries a concrete operational objective, and then the request still takes
one honest fail-closed attempt before the peers. A peer-owned domain label is
never relaxed by frame: it stays absolute. Unknown domain labels fail closed to
AMBER.

The router does not second-guess the orchestrating agent. Requests that plainly
belong to the agent's own policy gate are not held here; whatever reaches the
router is classified on its content and takes one honest attempt.

## Research-intent routing

`ant_router/research_intent.py` recognizes cues for the five proof-discovery
operators used in the proof-architecture study:

- Op1. Homogenize to integralize.
- Op2. Derivation surrogate with a twisted Leibniz rule.
- Op3. Amplify then normalize.
- Op4. Decouple the witness from the precision parameter.
- Op5. Diagonal existence oracle.
- Plus contract decomposition: proofs as contracts, split along real project seams.

For a research request the router emits a `discovery_plan` (operator, bare move,
falsifiable kill test) and slice guidance. The guide follows the clean-slice
protocol: discovery goes to peers; a self-contained permitted formalization or
exact-certificate slice may go to the restricted model only when its own full
context is permitted.

## Empirical basis

The boundary table is grounded in 98 logged sessions (n = 98):

| Cohort | n | pass | fallback | hard stop |
|---|---:|---:|---:|---:|
| opus-5-6 total | 84 | 64 (76.2%) | 16 | 4 |
| sonnet-5-6 | 14 | 12 | 2 | 0 |
| **all sessions** | **98** | **76** | **18** | **4** |

Every refusal event shared a single refusal category. Permitted domains passed
100% in-sample; peer-owned research domains fell back 100%; boundary domains sat
in between with small cells (n <= 6), which are anecdotes rather than rates.
Domain labels are priors; the refusal event is authoritative.

Full data: `data/boundary_stats_98.json`. Operational manual:
`docs/ROUTING_MANUAL.md`.

## Architecture

```
ant_router/
  router.py          Classification engine: domain lists, text patterns, frame/object axes, classify(), dispatch_plan()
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
