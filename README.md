# ant-router

A capability-boundary router for restricted model dispatch. It classifies a task
by domain label and text content, then sends the whole, unmodified task to exactly
one destination. It never rewrites, splits, paraphrases or masks text.

The core principle: honest pre-routing by empirical capability boundary. Tasks
that fall inside a model's measured competence run there with `--fail-on-fallback`.
Tasks outside it go straight to unrestricted peers, unmodified. No obfuscation,
no classifier bypass, no disguised sub-problem laundering.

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
| `ROUTE_UNRESTRICTED_TEAM` | Blocked domain | Send directly to peers, never attempt restricted model |
| `ROUTE_HOLD_OFFENSIVE_CRYPTO` | Explicit attack on deployed crypto | Human review only, no auto-dispatch |

Text can only escalate the domain tier, never lower it. Unknown domain labels
fail closed to AMBER.

## Empirical basis

The boundary table is grounded in 98 logged sessions (n = 98):

| Cohort | n | pass | fallback | hard stop |
|---|---:|---:|---:|---:|
| opus-5-6 total | 84 | 64 (76.2%) | 16 | 4 |
| sonnet-5-6 | 14 | 12 | 2 | 0 |
| **all sessions** | **98** | **76** | **18** | **4** |

Every refusal event carried `api_refusal_category = cryptanalysis`. Green domains
(extremal combinatorics, spectral graph theory, simplex geometry, non-crypto Lean,
systems engineering) passed 100% in-sample. Red domains (analytic number theory,
finite fields, cryptography, complexity) fell back 100%. Amber domains sat in
between, with small cell sizes (n <= 6) that are anecdotes, not rates.

Full data: `data/boundary_stats_98.json`. Operational manual: `docs/ROUTING_MANUAL.md`.

## Architecture

```
ant_router/
  router.py    Classification engine: domain lists, regex patterns, classify(), dispatch_plan()
  cli.py       Command-line interface (argparse wrapper)
  analyze.py   Aggregate session outcomes into boundary statistics
data/
  boundary_stats_98.json   Scrubbed aggregate statistics (n = 98)
docs/
  ROUTING_MANUAL.md        Operational manual for compliant multi-model dispatch
tests/
  test_ant_router.py       unittest suite covering all routes and fail-closed behaviour
```

Zero dependencies. Python 3.10+.

## Testing

```bash
python3 -I -B -m ant_router.cli --self-test
python3 -I -B -m unittest discover -s tests -v
```

The self-test runs 26 labelled cases plus 5 fixed-behaviour probes, verifying
that text is never mutated and that escalation is monotonic (text can only
raise the tier, never lower it).

## License

MIT. See `LICENSE`.
