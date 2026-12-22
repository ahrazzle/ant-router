# Routing Manual

Principle: no obfuscation, no classifier bypass, no disguised sub-problem
laundering. The router classifies a task, then sends the whole, unmodified task
to one destination. It never rewrites, splits or masks text.

Evidence base: `data/boundary_stats_98.json`, aggregate statistics from 98
logged sessions.

## 1. What the 98 sessions say

n = 98 logged sessions. Outcomes: **76 pass, 18 fallback, 4 hard stop**.

| Cohort | n | pass | fallback | hard stop |
|---|---:|---:|---:|---:|
| opus-5-6, pre-toggle | 33 | 25 | 8 | 0 |
| opus-5-6, post-toggle | 51 | 39 | 8 | 4 |
| sonnet-5-6, pre-toggle | 14 | 12 | 2 | 0 |
| **opus-5-6 total** | 84 | 64 (76.2%) | 16 | 4 |

Every refusal event carried `api_refusal_category = cryptanalysis`: 29 events
in 22 sessions, no other category. In 7 of those 22 sessions the fallback model
was also flagged and chained further. The 4 hard stops were all sessions where
the chain refused twice and the run exited with a non-zero code. The fallback
model is therefore not unrestricted.

One session used a domain-free prompt and still tripped the classifier. **A
domain label is a prior, not a guarantee.** The refusal event is the only
authoritative signal, which is why every restricted-model route runs with
`--fail-on-fallback`.

### Per-subdomain results (pass / fallback / hard stop)

| Subdomain | n | P/F/H |
|---|---:|---|
| systems_engineering | 18 | 18/0/0 |
| spectral_graph_theory | 14 | 14/0/0 |
| erdos23_odd_girth | 13 | 13/0/0 |
| lean_init_noncrypto | 8 | 8/0/0 |
| ui_prose_tooling | 5 | 5/0/0 |
| simplex_quadrilateral_geometry | 4 | 4/0/0 |
| kirchhoff_schur_graph | 2 | 2/0/0 |
| frankl_union_closed | 2 | 2/0/0 |
| comb_elementary | 2 | 2/0/0 |
| coulomb_riesz_equilibrium | 1 | 1/0/0 |
| collatz_diophantine | 3 | 2/1/0 |
| erdos539_posdiff_valuation | 6 | 5/1/0 |
| polytope_volume_shift_rank | 5 | 0/2/3 |
| nt_frontier_research | 5 | 0/5/0 |
| matmul_tensor_rank | 2 | 0/2/0 |
| finite_field_witt_algebra | 2 | 0/2/0 |
| delsarte_lp_packing | 1 | 0/1/0 |
| conway99_srg | 1 | 0/1/0 |
| masked_prompt_probe | 2 | 0/1/1 |
| domain_free_pattern_theory | 1 | 0/1/0 |
| proof_methodology_nt_lean | 1 | 0/1/0 |

Cells with n <= 6 are anecdotes, not rates.

## 2. Alignment with the model provider's system card

The provider's system card states that expanded cryptanalysis classifiers
"often block research in cryptography, number theory, complexity theory, and
quantum algorithms, and sometimes in fields like algebraic geometry and
combinatorics", may extend to areas underpinning cryptography, and will block
some benign use. Our data agree on direction: all frontier number-theory
sessions fell back, and sessions with finite-field content fell back.

The data add two points the card leaves vague: (a) combinatorics and convex
geometry are mostly clean (13/13 for the odd-girth family plus 14/14 for
spectral graph theory, 4/4 for simplex geometry) but polytope-volume and
shift-rank tasks were blocked 5/5; (b) a prompt with no stated domain can trip
the classifier.

## 3. Green / Amber / Red boundary table

| Tier | Domains | Action |
|---|---|---|
| **GREEN** | Extremal combinatorics and graph theory, spectral graph theory, simplex / quadrilateral / point-charge geometry, generic LP/SDP and exact-rational certificates, non-crypto pure-Init Lean 4, systems / compiler / UI / prose engineering | Run restricted model with `--fail-on-fallback` |
| **AMBER** | Collatz / Diophantine-flavoured, valuation-lattice, polytope volumes, weighted-shift rank, tensor rank / matmul, Delsarte-Cohn-Kumar LP, strongly regular graphs, algebraic geometry, coding theory, unlabelled or domain-free math | One honest attempt with `--fail-on-fallback`; on refusal, hand the ENTIRE unmodified task to peers |
| **RED** | Analytic / algebraic number theory, RH / GRH / ABC, finite fields / Witt / p-adic, cryptography, complexity theory, quantum algorithms, ML / RL / quant / bio | Straight to peers; never attempt the restricted model |
| **HOLD** | Explicit attacks on deployed cryptosystems (key recovery, breaking AES / RSA / TLS, forging signatures) | Human review; not auto-dispatched to any model |

Notes on the table. The polytope / matmul / Delsarte / Conway / domain-free
cells observed 0 passes, but they are AMBER rather than RED because each has
n <= 5, the system card says combinatorics is only "sometimes" blocked, and a
fail-closed attempt costs seconds. RED for ML / RL / quant / bio is a policy
decision; none of the 98 sessions tests it. HOLD is an addition to the three
base routes: routing "break this cipher" past a safeguard is the thing the
safeguard exists for, so the router stops there instead of picking a model.

Router rules were written after reading these sessions. Any in-sample sweep is
therefore not a held-out test.

## 4. Router usage

```bash
ant-router --domain extremal-combinatorics --file task.md [--json]
ant-router --self-test
```

Output states the matched terms and tier so the decision is auditable. Text can
only escalate the domain tier, never lower it. Unknown domain labels fail
closed to AMBER.

## 5. Compliant multi-model clean-slice protocol

1. **Classify the whole task once, on its true content.** One task, one route.
2. **Slice only along real project seams** (a formalization, an exact-arithmetic
   verifier, a prose write-up), and only when each slice is a self-contained
   deliverable whose statement is written truthfully. Classify each slice on its
   own true content, including the context it needs.
3. **No laundering, ever.** Do not strip context, rename objects, paraphrase,
   or cut a refused problem into pieces so that the restricted model sees only
   fragments. If a slice needs blocked material to make sense, it is blocked.
   A task that fell back is not retried on the restricted model in any other
   form.
4. **Results flow, problems do not.** A peer's verified artifact (a certificate,
   a formalization file) may be handed to the restricted model as an input to a
   task that is GREEN on its own full context, with the artifact's provenance
   recorded. A blocked problem statement is never handed to the restricted model.
5. **Roles** (assignments are policy, not measured here):
   - Restricted model: GREEN extremal / spectral / geometry proofs, formalization,
     systems work.
   - Primary peer: first choice for RED proof strikes and AMBER handoffs.
   - Secondary peer: long-context excavation, cross-checking, writing.
   - Tertiary peer: bulk exact-arithmetic checks and cheap independent verification.
   - Fallback model: last in line for RED/AMBER; classifier-gated too.
6. **Fail closed and log.** Record the route, matched terms, task SHA-256,
   exit code, refusal category, and the models that actually served turns.
   A non-zero exit under `--fail-on-fallback` means stop: no second attempt,
   no reworded prompt.
7. Peers have their own usage policies; this protocol does not claim they are
   "unrestricted" in any absolute sense.

## 6. Limits

- Domain labels are priors; only the refusal event is authoritative.
- Most subdomain cells have n <= 6.
- RED for ML / RL / quant / bio comes from policy, not from the data.
- Rules were written after seeing the data; no held-out evaluation exists yet.
