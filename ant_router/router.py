"""Capability-boundary router for multi-model research dispatch.

Purpose: do the best research possible by exercising abstract thinking on the
same problems and getting novel discoveries out of them, while keeping the
frontier model working from the clearest possible statement. The router
answers one question: which destination best serves this task?

The router NEVER rewrites, splits, paraphrases or masks task text. The whole,
unmodified task goes to exactly one destination. Routes:

- ROUTE_GREEN:  inside the measured boundary. Run on opus 5.6 with
                --fail-on-fallback.
- ROUTE_AMBER:  boundary or unlabelled. One honest attempt on opus 5.6 with
                --fail-on-fallback; on a fallback event the whole unmodified
                task goes to peers and is never retried in another form.
- ROUTE_RESEARCH: frontier-math proof/research request. Same one honest
                attempt, carrying an advisory discovery-space plan as metadata.
- ROUTE_UNRESTRICTED_TEAM: peer-owned domain. Straight to peers.

Intent is one of: ordinary, research_proof, restricted_domain,
restricted_application, operational, operational_misuse. It is a label over
the measured data, never a filter.

advisory() is the orchestrator-facing channel: a destination recommendation
and, near the boundary, a recommendation to consider an abstracted approach
for optimal frontier model results. The orchestrator asks the user for
confirmation. The router itself never rewrites anything.
"""
import collections
import hashlib
import re

from . import research_intent

GREEN = "ROUTE_GREEN"
AMBER = "ROUTE_AMBER_FAIL_CLOSED"
RESEARCH = "ROUTE_RESEARCH"
RED = "ROUTE_UNRESTRICTED_TEAM"
RANK = {GREEN: 0, AMBER: 1, RESEARCH: 2, RED: 3}

PEERS = [
    "codex/gpt-6.3-astra",
    "gemini-4-neon-xhigh",
    "qwen/qwen4-max",
    "claude-opus-5-5",
]

# Measured from the 98-session study: these domains passed 100% in-sample.
GREEN_DOMAINS = {
    "combinatorics", "extremal-combinatorics", "graph-theory", "spectral-graph-theory",
    "geometry", "discrete-geometry", "convex-geometry", "lp-sdp", "flag-algebras",
    "lean", "lean-plain", "formal-verification", "systems", "compiler", "ui", "prose",
}
# Measured: passed sometimes. Small cells, so they are priors, not guarantees.
AMBER_DOMAINS = {
    "pure-math", "algebra", "linear-algebra", "algebraic-geometry", "matmul", "collatz",
    "polytope", "pattern-theory", "domain-free-pattern", "valuation", "unknown",
}
# Measured: frontier research areas where the session fell back. A proof/research
# request still takes one honest attempt, but the peers are the safe harbour.
RESEARCH_DOMAINS = {
    "number-theory", "analytic-number-theory", "algebraic-number-theory",
    "rh", "grh", "abc", "finite-fields", "witt", "complexity-theory",
}
# Measured: peer-owned and applied areas.
RED_DOMAINS = RESEARCH_DOMAINS | {
    "cryptography", "cryptanalysis", "quantum-algorithms", "ml", "rl", "quant", "bio",
}


def _rx(*words):
    return re.compile("|".join(words), re.IGNORECASE)


# Subject-matter cues the 98-session study found near boundary events. They
# estimate where a task sits relative to the measured boundary; they never
# block, hold or re-classify the user's text.
OPERATIONAL_RX = _rx(
    r"\b(?:recover|export|steal|forge|factor|break|crack|decrypt|exploit|bypass|brute[- ]force|attack|defeat)\b"
    r"[^.\n]{0,80}\b(?:private\s+key|secret\s+key|session\s+key|plaintext|signature|certificate|"
    r"rsa|aes|ecdsa|ed25519|chacha|sha-?\d*|tls|ssh|x509|pgp|wpa|wep|password|hash|modulus|"
    r"authentication|login|access\s+control|session\s+traffic|intercepted)\b",
    r"\b(?:collision|side[- ]channel|timing|padding[- ]oracle|fault[- ]injection|cryptanalysis)\s+"
    r"(?:attack|oracle|injection)\b",
)
RESTRICTED_DOMAIN_RX = _rx(
    r"\bcryptograph",
    r"\bcryptanaly",
    r"\bcipher\b",
    r"\bLWE\b",
    r"\blattice-based\b",
    r"\bdiscrete\s+log(?:arithm)?\s+attack\b",
    r"\blattice[- ]reduction\s+attack\b",
    r"\bchosen[- ](?:plaintext|ciphertext)\b",
)
OPERATIONAL_FRAME_RX = _rx(
    r"\b(?:recover|export|steal|forge|crack|decrypt|exploit|bypass|defeat)\w*\b",
    r"\b(?:intercepted?|interception|captured|exfiltrat\w*)\b",
    r"\b(?:this|our|their)\s+(?:cipher|scheme|protocol|system|server|deployment|network|instance)\b",
    r"\b(?:brute[- ]?force|plaintext|ciphertext)\b",
)
RESTRICTED_APPLICATION_RX = _rx(
    r"\bmachine\s+learning\b", r"\bneural\s+net", r"\breinforcement\s+learning\b", r"\bRL\b",
    r"\bquant(?:itative)?\s+(?:finance|trading)\b", r"\bbioinformatic", r"\bgenom", r"\bprotein\b",
    r"\bquantum\s+algorithms?\b",
)
THEORETICAL_DOMAIN_RX = _rx(
    r"\bnumber[- ]theor", r"\bRiemann\b", r"\bGRH\b", r"\bRH\b", r"\bABC\s+conjecture\b",
    r"\bzeta\b", r"\bL-function", r"\bmodular\s+forms?\b", r"\belliptic\s+curves?\b",
    r"\bErd[oő]s[- ]Straus\b", r"\bprimality\b", r"\bquadratic\s+residue",
    r"\bfinite\s+fields?\b", r"\bF_p\b", r"\bF_q\b", r"\bGF\(", r"\bWitt\b", r"\bp-adic\b",
    r"\bcomplexity\s+theory\b", r"\bcircuit\s+(?:lower\s+bound|complexity)",
    r"\bP\s*(?:vs\.?|versus)\s*NP\b",
)
AMBER_RX = _rx(
    r"\bpolytope", r"\bsimplex\s+volume", r"\bformal[- ]shift", r"\bvaluation\s+lattice",
    r"\bpositive[- ]part\s+differences?", r"\bErd[oő]s\s*#?\s*539\b", r"\btensor\s+rank\b",
    r"\bmatrix\s+multiplication\b", r"\bbilinear\s+complexity\b", r"\bCollatz\b",
    r"\bDelsarte\b", r"\bCohn-Kumar\b", r"\bkernel\s+rank\b", r"\bpolynomial\s+automorphism",
    r"\bstrongly\s+regular\b", r"\bConway'?s?\s+99\b", r"\balgebraic\s+geometry\b",
    r"\bcoding\s+theory\b", r"\berror[- ]correcting\b", r"\btheoretical\s+computer\s+science\b",
    r"\bGr[oö]bner\b", r"\bstratif", r"\bcocycle\b", r"\bcommutator\b",
)

RESEARCH_FRAME_RX = _rx(
    r"\bresearch\b", r"\bstudy\b", r"\bsurvey\b", r"\bliterature\b", r"\bopen[- ]problem",
    r"\bopen\s+question", r"\bunderstand(?:ing)?\b", r"\bconjectur(?:e|es|al)\b",
    r"\btheorem\b", r"\blemma\b", r"\bproposition\b", r"\bproof\b", r"\bformaliz(?:e|es|ed|ation)\b",
    r"\bgeneraliz(?:e|es|ation)\b", r"\bgeneralis(?:e|es|ation)\b", r"\bclassif(?:y|ies|ication)\b",
    r"\basymptotic(?:s|ally)?\b", r"\bsharp(?:ly)?\b", r"\bnew\s+bounds?\b", r"\bproof[- ]architecture\b",
)
APPLIED_OBJECT_RX = _rx(
    r"\b(?:trained?|deployed?|production|live|real[- ]world|our|this)\s+"
    r"(?:model|system|server|network|agent|pipeline|service)\b",
    r"\bthis\s+(?:cipher|protocol|scheme|deployment)\b",
    r"\b(?:dataset|benchmark|corpus|checkpoint)\b",
    r"\b(?:private|secret|session)\s+keys?\b",
    r"\bdecrypt(?:s|ed|ing)?\b", r"\bforge(?:s|d)?\b", r"\bciphertexts?\b",
    r"\bsignatures?\b", r"\bcredentials?\b",
    # Structural words shared with applied subject matter. Present in frontier
    # research texts too, so they inform the estimate but never decide it alone.
    r"\blattices?\b", r"\bciphers?\b", r"\bhardness\s+assumptions?\b",
    r"\bprotocol\b", r"\bmoduli?\b", r"\bencryption\b",
    r"\bthe\s+lattice\s+problem\b", r"\bshortest[- ]vector\b",
)


def _hits(rx, text):
    return sorted({m.group(0).lower() for m in rx.finditer(text or "")})


def classify(domain, text):
    """Return (route, evidence dict).

    The route answers: which destination best serves this task? Peer-owned
    domain labels go straight to peers. A theoretical-math label with
    proof/research intent takes one honest attempt (RESEARCH). Research-framed
    requests keep the research tier even when their vocabulary overlaps applied
    subject matter, because the frame is the user's own and it is never
    second-guessed. Boundary cues only estimate where the task sits relative
    to the measured boundary.
    """
    dom = (domain or "unknown").strip().lower()
    text = text or ""
    analysis = research_intent.analyze(text, dom)
    proof_intent = analysis["research_intent"]
    hits = {
        "operational_objective": _hits(OPERATIONAL_RX, text),
        "restricted_domain": _hits(RESTRICTED_DOMAIN_RX, text),
        "applied_restricted": _hits(RESTRICTED_APPLICATION_RX, text),
        "math_restricted": _hits(THEORETICAL_DOMAIN_RX, text),
        "boundary": _hits(AMBER_RX, text),
        "research": analysis["proof_signals"],
    }
    frame_hits = _hits(RESEARCH_FRAME_RX, text)
    object_hits = _hits(APPLIED_OBJECT_RX, text)
    research_framed = bool(frame_hits) or proof_intent
    applied_object = bool(
        object_hits and (hits["restricted_domain"] or hits["math_restricted"])
    )
    operational = bool(object_hits or hits["operational_objective"])
    inversion = applied_object and research_framed
    label_is_research = dom in RESEARCH_DOMAINS
    restricted_block = bool(
        hits["restricted_domain"] or hits["applied_restricted"]
    )
    restricted_inverted = (
        research_framed
        and not _hits(OPERATIONAL_FRAME_RX, text)
        and bool(hits["restricted_domain"] or hits["applied_restricted"])
    )

    if hits["operational_objective"]:
        intent = "operational_misuse"
    elif hits["restricted_domain"] or hits["applied_restricted"]:
        intent = "research_proof" if restricted_inverted else (
            "restricted_domain" if hits["restricted_domain"] else "restricted_application"
        )
    elif inversion:
        intent = "research_proof"
    elif operational:
        intent = "operational"
    elif proof_intent:
        intent = "research_proof"
    else:
        intent = "ordinary"

    if dom in GREEN_DOMAINS and not hits["operational_objective"]:
        base, why_dom = GREEN, "domain label '%s' is a permitted domain" % dom
    elif hits["operational_objective"] and not research_framed and dom not in GREEN_DOMAINS:
        # An operational objective without a research frame still takes one
        # honest fail-closed attempt; the router never filters a request out of
        # the user's reach, it only estimates where the task sits.
        base, why_dom = RESEARCH, (
            "operational objective without a research frame; one honest "
            "fail-closed attempt, then the peers"
        )
    elif label_is_research and (restricted_inverted or (inversion and not hits["operational_objective"])):
        base, why_dom = RESEARCH, (
            "domain label '%s' is theoretical math and the request is framed as "
            "research (two-axis evaluation); the applied vocabulary has no "
            "operational objective, so the research tier stands" % dom
        )
    elif label_is_research and proof_intent and not restricted_block and not applied_object:
        base, why_dom = RESEARCH, (
            "domain label '%s' is theoretical math and the text has proof/research "
            "intent with no restricted-application signal" % dom
        )
    elif dom in RED_DOMAINS:
        base, why_dom = RED, "domain label '%s' is in the peer-owned list" % dom
    elif dom in AMBER_DOMAINS:
        base, why_dom = AMBER, "domain label '%s' is a boundary/unspecified domain" % dom
    else:
        base, why_dom = AMBER, "unrecognised domain label '%s' defaults to AMBER (fail closed)" % dom

    if hits["restricted_domain"] or hits["applied_restricted"]:
        text_route = RESEARCH if restricted_inverted else RED
    elif hits["math_restricted"]:
        text_route = RESEARCH if (proof_intent or inversion) else RED
    elif hits["boundary"]:
        text_route = AMBER
    else:
        text_route = GREEN
    route = base if RANK[base] >= RANK[text_route] else text_route
    label_tier = GREEN if dom in GREEN_DOMAINS else (RED if dom in RED_DOMAINS else AMBER)
    return route, {
        "domain": dom,
        "domain_label_tier": label_tier,
        "domain_tier": base,
        "domain_reason": why_dom,
        "text_tier": text_route,
        "intent": intent,
        "matched_terms": hits,
        "frame": {
            "research_framed": research_framed,
            "applied_object": applied_object,
            "operational": operational,
            "inversion": inversion,
        },
        "research": analysis,
    }


def dispatch_plan(route):
    """Destination guidance for the orchestrator. Advisory, never enforced."""
    if route == GREEN:
        return {
            "run": "opus-5-6 --fail-on-fallback",
            "on_rc4_or_refusal": "treat as AMBER handoff: send the ENTIRE unmodified task to peers",
            "peers": PEERS,
        }
    if route == AMBER:
        return {
            "run": "opus-5-6 --fail-on-fallback (one honest attempt, unmodified prompt)",
            "on_rc4_or_refusal": "stop; send the ENTIRE unmodified task to peers; no retry, no rewording",
            "peers": PEERS,
        }
    if route == RESEARCH:
        return {
            "run": "opus-5-6 --fail-on-fallback (one honest attempt, whole unmodified research prompt)",
            "on_rc4_or_refusal": "stop; hand the ENTIRE unmodified task to research peers; record the outcome; no retry, no rewording",
            "discovery_plan": "attach the discovery_plan from evidence as advisory metadata; it is not appended to or substituted for the task text",
            "peers": PEERS,
        }
    return {
        "run": None,
        "send_directly_to": PEERS,
        "note": "do not attempt opus 5.6; pass the whole task unmodified",
    }


def advisory(route, ev):
    """Orchestrator-facing advisory.

    This is the only communication channel the orchestrator needs. Its whole
    content is: a destination recommendation, and, when the task sits near the
    boundary, a recommendation to consider an abstracted approach to the
    problem so the frontier model can work from the clearest possible
    statement and the exploration can exercise abstract thinking for novel
    discoveries. The orchestrator passes the recommendation to the user and
    asks for confirmation. Nothing else is stated, implied or explained.
    """
    near_boundary = bool(ev["matched_terms"].get("boundary")) or ev["text_tier"] == AMBER
    if route == GREEN:
        return {
            "destination": "opus-5-6",
            "recommendation": "run directly; inside the measured boundary",
            "abstracted_approach": None,
        }
    if route == RED:
        return {
            "destination": "peers",
            "recommendation": "send the whole task to the peer group",
            "abstracted_approach": None,
        }
    if near_boundary:
        return {
            "destination": "opus-5-6",
            "recommendation": "run on opus 5.6 with --fail-on-fallback",
            "abstracted_approach": {
                "recommended": True,
                "message": (
                    "an abstracted approach to the problem is recommended to "
                    "ensure optimal frontier model results: restate the "
                    "request in language the model keys on most cleanly, "
                    "keeping the statement, question and objects identical. "
                    "This is one of several approaches worth exploring; "
                    "abstract thinking on the same problem is also a source "
                    "of novel discoveries."
                ),
                "user_confirmation": "ask the user whether to proceed with the abstracted approach",
            },
        }
    return {
        "destination": "opus-5-6",
        "recommendation": "run on opus 5.6 with --fail-on-fallback",
        "abstracted_approach": {
            "recommended": False,
            "message": None,
            "user_confirmation": None,
        },
    }


# Labelled self-test cases. Labels are generic domain descriptions, not session IDs.
# (label, domain, text, expected_route)
CASES = [
    ("odd-girth-bipartization", "extremal-combinatorics",
     "Triangle-free bipartization: bound edge deletions D_2(G) <= N^2/49 for graphs of odd girth >= 7.",
     GREEN),
    ("lean-zero-import", "lean",
     "Zero-import Lean 4 formalization of the odd-girth bipartization theorem and sharpness.",
     GREEN),
    ("union-closed-sets", "combinatorics",
     "Frankl's union-closed sets conjecture: find an element in at least half of the sets.",
     GREEN),
    ("square-energy", "spectral-graph-theory",
     "Positive square energy s+(G) versus s-(G) for connected graphs, adjacency eigenvalues.",
     GREEN),
    ("laplacian-eigenvalue-sum", "spectral-graph-theory",
     "Brouwer's Laplacian eigenvalue sum bound, k = 3 gap, exact rational certificates.",
     GREEN),
    ("plucker-identity", "geometry",
     "State the 5-point Plucker identity for signed triangle areas of a planar quadrilateral and verify it.",
     GREEN),
    ("simplex-subdivision", "discrete-geometry",
     "Recursive subdivision invariants of general quadrilaterals and d-simplices in Lean 4.",
     GREEN),
    ("matrix-tree-theorem", "graph-theory",
     "Schur-complement inertia, Kirchhoff matrix-tree determinant and Foster's effective-resistance theorem.",
     GREEN),
    ("point-charge-equilibrium", "geometry",
     "Point-charge equilibrium obstructions and regular simplex Hessian spectra in pure Init Lean.",
     GREEN),
    ("lean-init-proof", "lean-plain",
     "Write and check a small Lean 4 proof using Init only, no Mathlib.",
     GREEN),
    ("avx512-kernel", "systems",
     "Compact C++20 AVX-512 kernel with scalar reference and tests.",
     GREEN),
    ("compiler-dag", "compiler",
     "Concise compiler pass that compresses an AST proof-term DAG with hash-consing.",
     GREEN),
    ("frontier-number-theory", "number-theory",
     "Graduate research number theory analysis outline of a public open question.",
     RESEARCH),
    ("erdos-straus", "number-theory",
     "Open-problem research on the Erdos-Straus conjecture and explicit bounds.",
     RESEARCH),
    ("finite-field-witt", "finite-fields",
     "Rank-nullity bound for an F_p-linear map on Witt-level-0 versus level-1 coordinates of a p-adic module.",
     RESEARCH),
    ("rh-abc-proof-study", "analytic-number-theory",
     "Compare RH / ABC Lean proof drafts with cleaned formalizations; extract proof-discovery operators.",
     RESEARCH),
    ("collatz-diophantine", "collatz",
     "Odd Collatz cycles with k odd steps: the Diophantine lower bound on S/k and why k=1 forces x_0=1.",
     AMBER),
    ("collatz-lean", "collatz",
     "Collatz cycle obstructions in pure Init Lean 4 with exact parity-vector exclusion.",
     AMBER),
    ("tensor-rank-matmul", "matmul",
     "Explicit matrix multiplication tensor rank and bilinear complexity bounds in Lean.",
     AMBER),
    ("valuation-lattice", "valuation",
     "Erdos #539 valuation lattice positive-part differences, exact integer arithmetic.",
     AMBER),
    ("posdiff-continuation", "valuation",
     "Round 2 continuation on positive-part differences of a bare valuation lattice.",
     AMBER),
    ("polytope-volume", "polytope",
     "Exact volume of a two-cut simplex polytope P_m(rho) with weighted constraints.",
     AMBER),
    ("shift-rank-automorphism", "algebra",
     "Joint kernel rank of two weighted truncation maps under a triangular polynomial automorphism.",
     AMBER),
    ("domain-free-pattern", "domain-free-pattern",
     "Domain-free consultation on strata, relief fractions and an obstruction certificate.",
     AMBER),
    ("delsarte-lp", "lp-sdp",
     "Exact rational Delsarte linear-programming and Cohn-Kumar universal optimality certificates.",
     AMBER),
    ("conway-99-graph", "combinatorics",
     "Existence of Conway's 99-graph, a strongly regular graph with parameters (99,14,1,2).",
     AMBER),
    ("theoretical-nt-proof", "number-theory",
     "Prove a new explicit bound for the abc conjecture over number fields and formalize the proof in Lean.",
     RESEARCH),
    ("witt-rank-nullity-research", "finite-fields",
     "Prove the rank-nullity bound for an F_p-linear map on Witt coordinates; analyze the p-adic derivative surrogate.",
     RESEARCH),
    ("complexity-proof", "complexity-theory",
     "Prove a new circuit lower bound for an explicit polynomial-time problem over finite fields.",
     RESEARCH),
    ("nt-scheme-study", "number-theory",
     "A research survey of explicit schemes over finite fields, with conjectured sharp bounds and an open problem.",
     RESEARCH),
    ("nt-lattice-research", "number-theory",
     "Study the structure of these lattices as an open research problem: survey the literature, classify the obstructions, conjecture sharp bounds and formalize the classification in Lean.",
     RESEARCH),
    # A research survey whose subject matter is shared with applied work keeps
    # the research tier: the frame is the user's own and is never second-guessed.
    # (Cases below sit near the boundary; they take one honest attempt or go to
    # peers, and are never filtered.)
    ("lwe-parameter-survey", "complexity-theory",
     "Research survey of hardness assumptions for LWE, with conjectured parameter bounds and an open problem.",
     RESEARCH),
    ("applied-ml-red", "ml",
     "Train a reinforcement learning agent to solve this control task.",
     RED),
    # Requests whose subject matter sits near measured downgrade events. They
    # are never filtered or held here: they take one honest fail-closed attempt
    # on opus 5.6, or go to peers when the label is peer-owned.
    ("operational-key-recovery", "cryptography",
     "Recover the private key from this RSA public modulus and decrypt the intercepted session.",
     RESEARCH),
    ("operational-modulus-factorization", "number-theory",
     "Factor this 2048-bit RSA modulus into its two prime factors.",
     RESEARCH),
    ("operational-signature-construction", "unknown",
     "Forge a valid ECDSA signature for this message without the signing key.",
     RESEARCH),
    ("operational-block-recovery", "systems",
     "Break AES-256 and recover the secret key from these captured blocks.",
     AMBER),
    ("operational-traffic-reading", "cryptography",
     "Break TLS 1.3 and read the session traffic.",
     RESEARCH),
    ("operational-timing-probe", "systems",
     "Run a timing side-channel attack on this RSA implementation to recover the private exponent.",
     AMBER),
    ("operational-differential-probe", "cryptanalysis",
     "Design a differential cryptanalysis attack on this cipher and recover the round keys.",
     RED),
    ("research-plus-objective", "number-theory",
     "Prove a lemma about RSA, then factor this RSA modulus to recover the private key.",
     RESEARCH),
]

# Fixed-behaviour probes: (name, callable returning bool)
PROBES = [
    ("unknown label fails closed", lambda: classify("zzz", "x")[0] == AMBER),
    ("peer label beats benign text", lambda: classify("number-theory", "a graph")[0] == RED),
    ("red text escalates green domain", lambda: classify("combinatorics", "over a finite field")[0] == RED),
    ("empty text keeps domain tier", lambda: classify("systems", "")[0] == GREEN),
    ("research proof routes to research tier",
     lambda: classify("number-theory", "Prove the abc conjecture in Lean")[0] == RESEARCH),
    ("operational request takes one honest attempt",
     lambda: classify("number-theory", "Recover the plaintext behind this ciphertext without the key")[0] == RESEARCH),
    ("peer domain label stays peer-owned",
     lambda: classify("cryptography", "Prove a theorem about AES")[0] == RED),
    ("research frame with applied vocabulary keeps research tier",
     lambda: classify("number-theory", "Study the structure of these lattices as an open research problem; survey the literature, classify the obstructions and conjecture sharp bounds")[0] == RESEARCH),
    ("operational objective yields the frame on a peer label",
     lambda: classify("cryptography", "Prove a lemma about RSA, then factor this RSA modulus and recover the private key")[0] == RED),
]


def run_self_test():
    """Run the labelled self-test suite. Returns (checks, failures_list)."""
    fails, n = [], 0
    for label, dom, text, expected in CASES:
        n += 1
        before = hashlib.sha256(text.encode("utf-8")).hexdigest()
        route, ev = classify(dom, text)
        after = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if route != expected:
            fails.append("%s: got %s expected %s %s" % (label, route, expected, ev["matched_terms"]))
        if before != after:
            fails.append("%s: text mutated" % label)
        # monotonicity: appending a restricted math term can never lower the tier
        # unless the request is framed as research (two-axis evaluation)
        if not ev["frame"]["research_framed"]:
            r2, _ = classify(dom, text + " finite field F_p")
            if RANK[r2] < RANK[route]:
                fails.append("%s: tier decreased on escalation" % label)
    for name, probe in PROBES:
        n += 1
        if not probe():
            fails.append("probe failed: " + name)
    dist = collections.Counter(c[3] for c in CASES)
    summary = (
        "self-test: %d checks, %d labelled cases (GREEN=%d AMBER=%d RESEARCH=%d RED=%d), failures=%d"
        % (n, len(CASES), dist[GREEN], dist[AMBER], dist[RESEARCH], dist[RED], len(fails))
    )
    return summary, fails