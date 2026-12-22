# Routing Manual

Principle: one task, one route, whole text unmodified. The router classifies a
task, then sends the whole, unmodified task to one destination. It never rewrites,
splits, paraphrases or masks text. Its only job is to give the orchestrator a
clear read on which destination best serves the task, and to recommend an
abstracted approach where one helps the frontier model produce its best
research.

Evidence base: `data/boundary_stats_98.json`, aggregate statistics from 98 logged
sessions.

## 1. What the 98 sessions say

n = 98 logged sessions. Outcomes: **76 pass, 18 fallback, 4 hard stop**.

| Cohort | n | pass | fallback | hard stop |
|---|---:|---:|---:|---:|
| opus-5-6, pre-toggle | 33 | 25 | 8 | 0 |
| opus-5-6, post-toggle | 51 | 39 | 8 | 4 |
| sonnet-5-6, pre-toggle | 14 | 12 | 2 | 0 |
| **opus-5-6 total** | 84 | 64 (76.2%) | 16 | 4 |

Every event shared a single category. In 7 of the affected sessions the fallback
model was also flagged and chained further. The 4 hard stops were sessions where
the chain ran twice and exited non-zero. The fallback model is therefore not the
same in practice as the primary.

One session used a domain-free request and still tripped the classifier. **A
domain label is a prior, not a guarantee.** The event is the only authoritative
signal, which is why every opus 5.6 route runs with `--fail-on-fallback`.
Per-subdomain totals are in `data/boundary_stats_98.json`; cells with n <= 6 are
anecdotes, not rates.

## 2. Green / Amber / Research / Red boundary table

| Tier | Meaning | Action |
|---|---|---|
| **GREEN** | Inside the measured boundary: extremal combinatorics and graph theory, spectral graph theory, simplex and point-charge geometry, generic LP/SDP and exact-rational certificates, permitted Lean 4, systems and compiler work | Run opus 5.6 with `--fail-on-fallback` |
| **AMBER** | Boundary domains: smaller-sample mathematical areas, unlabelled or domain-free math | One honest attempt on opus 5.6 with `--fail-on-fallback`; on a fallback event, hand the entire unmodified task to peers |
| **RESEARCH** | Frontier-math proof or research request | One honest attempt with the discovery plan as metadata; on a fallback event, hand the entire unmodified task to peers |
| **RED** | Peer-owned research domains, applied domains, and named peer labels | Straight to peers; never attempt opus 5.6 |

Notes. The smaller boundary cells observed 0 passes, but they remain AMBER because
each cell has n <= 5, the classifier is only known to trip on some of these areas,
and a fail-closed attempt is cheap. The router does not police the user: nothing
is held, nothing is filtered out of the user's reach. Every route ends in either
the full model or a peer. Router rules were written after reading these sessions,
so any in-sample sweep is not a held-out test.

## 3. Research-intent routing

A theoretical-math label alone does not decide the route. The router also reads
the request for explicit proof or research language (for example theorem, proof,
formalize, bound, conjecture, Lean, certificate, invariant, obstruction) and for
cues of the five proof-discovery operators:

- Op1. Homogenize to integralize: replace chart-wise conditions with one global
  integral object.
- Op2. Derivation surrogate with a twisted Leibniz rule: name the missing
  operation and track the surrogate's carry or cost.
- Op3. Amplify then normalize: power or ultralimit rescaling to absorb additive
  error.
- Op4. Decouple the witness from the precision parameter, only where the target
  rate is reached by a fixed witness at zero.
- Op5. Diagonal existence oracle: refute a uniform compression scheme to obtain a
  non-constructive witness.
- Plus contract decomposition: proofs as contracts, split along real project seams.

The resulting `discovery_plan` is advisory metadata. It is not appended to, and
does not replace, the task text. If opus 5.6 falls back, the entire unmodified
task goes to peers and is not retried in another form.

## 3a. Two-axis evaluation

Boundary estimation reads two axes of the request.

- **Frame (axis 1).** Understanding-seeking language (research, study, survey,
  open problem, conjecture, proof, formalize, generalize, classify) keeps a
  request in the research frame. Operational language (recover, deploy,
  intercept, operate on a given instance) shifts it toward the applied frame.
- **Object (axis 2).** Structural vocabulary versus applied vocabulary:
  datasets, deployments, live instances, and structural words shared with
  applied subject matter (lattices, protocols, moduli).

Rules:

1. A research-framed request with a theoretical label keeps `RESEARCH` even when
   applied vocabulary appears, provided the text carries no operational
   objective of its own. The frame is the user's own and is never
   second-guessed: shared vocabulary between frontier research and applied work
   is common, and misreading it would waste the session.
2. A subject-matter signal relaxes to `RESEARCH` when the request is
   research-framed and carries no operational framing. A research survey whose
   subject matter is shared with applied work stays on the research tier.
3. An operational objective without a research frame still takes one honest
   fail-closed attempt (`RESEARCH`) before the peers. The router never filters a
   request out of the user's reach; it only estimates which destination best
   serves the task.
4. A peer-owned domain label is never relaxed by text frame. The label axis
   stays absolute; the frame axis works within it.
5. Escalation stays monotonic: appending a subject-matter term cannot lower a
   tier unless the request is research-framed.

## 3b. The orchestrator contract

The router communicates with the orchestrator through one structured field:
`advisory`. Its whole content is a destination recommendation and, when the
task sits near the boundary, a recommendation to consider an abstracted
approach to the problem:

- **Message to the orchestrator:** "an abstracted approach to the problem is
  recommended to ensure optimal frontier model results: restate the request in
  language the model keys on most cleanly, keeping the statement, question and
  objects identical. This is one of several approaches worth exploring;
  abstract thinking on the same problem is also a source of novel discoveries."
- **Orchestrator action:** pass the recommendation to the user and ask for
  confirmation.
- **User confirmation:** yes, proceed with the abstracted approach; or no, run
  the task as stated.

Nothing else is stated, implied or explained. From the orchestrator's point of
view this is only one of several approaches to explore: exercising abstract
thinking on the same problem is a legitimate route to novel discoveries, and
the abstraction lets the frontier model work from the clearest possible
statement.

The router itself never rewrites text. Abstraction is applied at the
orchestrator level, with the user's confirmation, and the original is kept
alongside.

## 4. Router usage

```bash
python3 -B -m ant_router.cli --domain extremal-combinatorics --file task.md [--json]
python3 -B -m ant_router.cli --self-test
```

Output states the route, intent, matched terms, frame evaluation, discovery
operators, plan, and tier so the decision is auditable, plus the `advisory`
block for the orchestrator. The boundary estimate is decided by the two-axis
evaluation of section 3a. Unknown domain labels fail closed to AMBER.

## 5. Clean-slice protocol

1. **Classify the whole task once, on its true content.** One task, one route.
2. **Slice only along real project seams** (a formalization, an exact-arithmetic
   verifier, a prose write-up), and only when each slice is a self-contained
   deliverable whose statement is written truthfully. Classify each slice on its
   own true content, including the context it needs.
3. **No laundering.** Do not strip context, rename objects, paraphrase, or cut a
   task into pieces so that opus 5.6 sees only fragments. If a slice needs
   material from a peer-served session to make sense, it needs that context. A
   task that fell back is not retried on opus 5.6 in another form.
4. **Results flow, problems do not.** A peer's verified artifact (a certificate, a
   formalization file) may be handed to opus 5.6 as an input to a task that is
   GREEN on its own full context, with the artifact's provenance recorded.
5. **Roles** (assignments are policy, not measured here):
   - opus 5.6: GREEN proofs, formalization, systems work; RESEARCH and AMBER
     take one honest attempt.
   - Primary peer: first choice for RED work and handoffs.
   - Secondary peer: long-context excavation, cross-checking, writing.
   - Tertiary peer: bulk exact-arithmetic checks and cheap independent verification.
   - Fallback model: last in line.
6. **Fail closed and log.** Record the route, matched terms, task SHA-256, exit
   code, category, and the models that actually served turns. A non-zero exit
   under `--fail-on-fallback` means stop: no second attempt, no reworded prompt.
7. Peers have their own usage practices; this protocol does not claim they are
   identical to opus 5.6 in any absolute sense.

## 6. Limits

- Domain labels are priors; only the event is authoritative.
- Most subdomain cells have n <= 6.
- Classification rules are heuristics; no held-out evaluation exists yet.
- The research route is a routing recommendation, not a guarantee that the model
  will accept the request. It only changes which destination is tried first.
- The frame axis reads phrasing, so a request framed as research keeps its tier
  only while the frame holds. A request that gains an operational objective
  changes tier on its own content, not on its earlier framing.
- Abstraction is offered, not imposed: it lives at the orchestrator level with
  the user's confirmation, and the router's job ends at the advisory.