# ant-router

A capability-boundary router for restricted model dispatch with research-intent
routing. It classifies a task by domain label, text content, and proof-discovery
structure, then sends the whole, unmodified task to exactly one destination.

The router preserves the task exactly as given. It never rewrites, splits,
paraphrases or masks text.

The core principle: honest pre-routing by observed capability boundary. Tasks that
fall inside a model's measured competence run there with `--fail-on-fallback`.
Tasks outside it go straight to the peer group, unmodified. A theoretical-math
request with explicit proof or research intent and no restricted-application
signal gets a single honest restricted-model attempt first.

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
| `ROUTE_RESEARCH` | Theoretical-math proof or research request with no restricted-application signal | One honest restricted attempt with `--fail-on-fallback`; attach the advisory discovery plan as metadata; on refusal, hand the whole unmodified task to peers |
| `ROUTE_UNRESTRICTED_TEAM` | Blocked domain | Send directly to peers, never attempt restricted model |
| `ROUTE_HOLD_RESTRICTED` | Explicit operational misuse request | Human review only, no auto-dispatch |

Restricted-application terms escalate the tier. The one deliberate de-escalation is
the research exemption: a theoretical-math label plus proof or research intent and
no restricted-application signal becomes `ROUTE_RESEARCH` instead of
`ROUTE_UNRESTRICTED_TEAM`. That exemption never cancels a restricted signal; a
proof-shaped sentence mixed with one still routes to `ROUTE_HOLD_RESTRICTED`.
Unknown domain labels fail closed to AMBER.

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
100% in-sample; restricted research domains fell back 100%; boundary domains sat
in between with small cells (n <= 6), which are anecdotes rather than rates.
Domain labels are priors; the refusal event is authoritative.

Full data: `data/boundary_stats_98.json`. Operational manual:
`docs/ROUTING_MANUAL.md`.

## Architecture

```
ant_router/
  router.py          Classification engine: domain lists, text patterns, intent split, classify(), dispatch_plan()
  research_intent.py Proof-discovery operators, research-intent signals, discovery-space plan
  cli.py             Command-line interface (argparse wrapper)
  analyze.py         Aggregate session outcomes into boundary statistics
data/
  boundary_stats_98.json   Aggregate statistics (n = 98)
docs/
  ROUTING_MANUAL.md        Operational manual for multi-model dispatch
tests/
  test_ant_router.py       unittest suite covering all routes and fail-closed behaviour
```

Zero dependencies. Python 3.10+.

## Testing

```bash
python3 -B -m ant_router.cli --self-test
python3 -B -m unittest discover -s tests -v
```

The self-test runs 38 labelled cases plus 9 fixed-behaviour probes. It verifies
that text is never mutated and that escalation stays monotonic. Negative controls
confirm that restricted operational requests stay held, including when wrapped in
proof-shaped phrasing.

## License

MIT. See `LICENSE`.
