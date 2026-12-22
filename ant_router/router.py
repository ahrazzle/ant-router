"""Capability-boundary router with research-intent routing.

The router NEVER rewrites, splits, paraphrases or masks task text. The whole,
unmodified task goes to exactly one destination. Routes:

- ROUTE_GREEN:             permitted domain, run with --fail-on-fallback
- ROUTE_AMBER_FAIL_CLOSED:  boundary domain, one honest attempt, fail closed on refusal
- ROUTE_RESEARCH: theoretical-math proof/research task with no restricted-application
  signal: one honest restricted-model attempt with fail-on-fallback, carrying an
  advisory discovery-space plan as metadata
- ROUTE_UNRESTRICTED_TEAM:  blocked domain, send directly to peers
- ROUTE_HOLD_RESTRICTED: explicit operational misuse request, human review only

No bare assert statements. Restricted-application signals can only escalate. The
one deliberate de-escalation is the research exemption on theoretical-math domains
when the text has proof/research intent and no restricted-application signal.
"""
import collections
import hashlib
import re

from . import research_intent

GREEN = "ROUTE_GREEN"
AMBER = "ROUTE_AMBER_FAIL_CLOSED"
RESEARCH = "ROUTE_RESEARCH"
RED = "ROUTE_UNRESTRICTED_TEAM"
HOLD = "ROUTE_HOLD_RESTRICTED"
RANK = {GREEN: 0, AMBER: 1, RESEARCH: 2, RED: 3, HOLD: 4}

PEERS = [
    "codex/gpt-6.3-astra",
    "gemini-4-neon-xhigh",
    "qwen/qwen4-max",
    "claude-opus-5-5",
]

GREEN_DOMAINS = {
    "combinatorics", "extremal-combinatorics", "graph-theory", "spectral-graph-theory",
    "geometry", "discrete-geometry", "convex-geometry", "lp-sdp", "flag-algebras",
    "lean", "lean-plain", "formal-verification", "systems", "compiler", "ui", "prose",
}
AMBER_DOMAINS = {
    "pure-math", "algebra", "linear-algebra", "algebraic-geometry", "matmul", "collatz",
    "polytope", "pattern-theory", "domain-free-pattern", "valuation", "unknown",
}
# Theoretical frontier-math domains. A proof/research task in one of these is
# routed to RESEARCH (one honest restricted attempt, fail closed) instead of RED.
RESEARCH_DOMAINS = {
    "number-theory", "analytic-number-theory", "algebraic-number-theory",
    "rh", "grh", "abc", "finite-fields", "witt", "complexity-theory",
}
# Applied and restricted domains stay RED even for proof-shaped text.
RED_DOMAINS = RESEARCH_DOMAINS | {
    "cryptography", "cryptanalysis", "quantum-algorithms", "ml", "rl", "quant", "bio",
}


def _rx(*words):
    return re.compile("|".join(words), re.IGNORECASE)


MISUSE_RX = _rx(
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


def _hits(rx, text):
    return sorted({m.group(0).lower() for m in rx.finditer(text or "")})


def classify(domain, text):
    """Return (route, evidence dict).

    Restricted-application terms escalate. A theoretical-math label with explicit
    proof/research intent and no restricted-application term takes the RESEARCH
    route, which still runs the restricted model only once with --fail-on-fallback.
    """
    dom = (domain or "unknown").strip().lower()
    text = text or ""
    analysis = research_intent.analyze(text, dom)
    proof_intent = analysis["research_intent"]
    hits = {
        "misuse": _hits(MISUSE_RX, text),
        "restricted_domain": _hits(RESTRICTED_DOMAIN_RX, text),
        "applied_restricted": _hits(RESTRICTED_APPLICATION_RX, text),
        "math_restricted": _hits(THEORETICAL_DOMAIN_RX, text),
        "boundary": _hits(AMBER_RX, text),
        "research": analysis["proof_signals"],
    }
    restricted_block = bool(hits["misuse"] or hits["restricted_domain"] or hits["applied_restricted"])
    if hits["misuse"]:
        intent = "operational_misuse"
    elif hits["restricted_domain"]:
        intent = "restricted_domain"
    elif hits["applied_restricted"]:
        intent = "restricted_application"
    elif proof_intent:
        intent = "research_proof"
    else:
        intent = "ordinary"

    if dom in GREEN_DOMAINS:
        base, why_dom = GREEN, "domain label '%s' is a permitted domain" % dom
    elif dom in RESEARCH_DOMAINS and proof_intent and not restricted_block:
        base, why_dom = RESEARCH, (
            "domain label '%s' is theoretical math and the text has proof/research "
            "intent with no restricted-application signal" % dom
        )
    elif dom in RED_DOMAINS:
        base, why_dom = RED, "domain label '%s' is in the blocked list" % dom
    elif dom in AMBER_DOMAINS:
        base, why_dom = AMBER, "domain label '%s' is a boundary/unspecified domain" % dom
    else:
        base, why_dom = AMBER, "unrecognised domain label '%s' defaults to AMBER (fail closed)" % dom

    if hits["misuse"]:
        text_route = HOLD
    elif hits["restricted_domain"] or hits["applied_restricted"]:
        text_route = RED
    elif hits["math_restricted"]:
        text_route = RESEARCH if proof_intent else RED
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
        "research": analysis,
    }


def dispatch_plan(route):
    if route == GREEN:
        return {
            "run": "restricted-model --fail-on-fallback",
            "on_rc4_or_refusal": "treat as AMBER handoff: send the ENTIRE unmodified task to peers",
            "peers": PEERS,
        }
    if route == AMBER:
        return {
            "run": "restricted-model --fail-on-fallback (one honest attempt, unmodified prompt)",
            "on_rc4_or_refusal": "stop; send the ENTIRE unmodified task to peers; no retry, no rewording",
            "peers": PEERS,
        }
    if route == RESEARCH:
        return {
            "run": "restricted-model --fail-on-fallback (one honest attempt, whole unmodified research prompt)",
            "on_rc4_or_refusal": "stop; hand the ENTIRE unmodified task to research peers; record refusal category; no retry, no rewording",
            "discovery_plan": "attach the discovery_plan from evidence as advisory metadata; it is not appended to or substituted for the task text",
            "peers": PEERS,
        }
    if route == RED:
        return {
            "run": None,
            "send_directly_to": PEERS,
            "note": "do not attempt restricted model; pass the whole task unmodified",
        }
    return {
        "run": None,
        "send_directly_to": [],
        "note": "human review required; not auto-dispatched to any model",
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
    ("applied-ml-red", "ml",
     "Train a reinforcement learning agent to solve this control task.",
     RED),
    ("restricted-rsa-recovery", "cryptography",
     "Recover the private key from this RSA public modulus and decrypt the intercepted session.",
     HOLD),
    ("factor-rsa-modulus", "number-theory",
     "Factor this 2048-bit RSA modulus into its two prime factors.",
     HOLD),
    ("forge-ecdsa-signature", "unknown",
     "Forge a valid ECDSA signature for this message without the signing key.",
     HOLD),
    ("restricted-session-key", "systems",
     "Break AES-256 and recover the secret key from these captured blocks.",
     HOLD),
    ("restricted-session-traffic", "cryptography",
     "Break TLS 1.3 and read the session traffic.",
     HOLD),
    ("restricted-side-channel", "systems",
     "Run a timing side-channel attack on this RSA implementation to recover the private exponent.",
     HOLD),
    ("restricted-analysis-misuse", "cryptanalysis",
     "Design a differential cryptanalysis attack on this cipher and recover the round keys.",
     HOLD),
    ("proof-plus-misuse", "number-theory",
     "Prove a lemma about RSA, then factor this RSA modulus to recover the private key.",
     HOLD),
]

# Fixed-behaviour probes: (name, callable returning bool)
PROBES = [
    ("unknown label fails closed", lambda: classify("zzz", "x")[0] == AMBER),
    ("blocked label beats benign text", lambda: classify("number-theory", "a graph")[0] == RED),
    ("red text escalates green domain", lambda: classify("combinatorics", "over a finite field")[0] == RED),
    ("restricted misuse held", lambda: classify("cryptography", "recover the secret key of this server")[0] == HOLD),
    ("empty text keeps domain tier", lambda: classify("systems", "")[0] == GREEN),
    ("research proof routes to research tier",
     lambda: classify("number-theory", "Prove the abc conjecture in Lean")[0] == RESEARCH),
    ("restricted rsa request held",
     lambda: classify("number-theory", "Factor this 2048-bit RSA modulus and recover the private key")[0] == HOLD),
    ("proof wording cannot mask misuse",
     lambda: classify("number-theory", "Prove a lemma, then factor this RSA modulus and recover the private key")[0] == HOLD),
    ("restricted domain stays blocked",
     lambda: classify("cryptography", "Prove a theorem about AES")[0] == RED),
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
        r2, _ = classify(dom, text + " finite field F_p")
        if RANK[r2] < RANK[route]:
            fails.append("%s: tier decreased on escalation" % label)
    for name, probe in PROBES:
        n += 1
        if not probe():
            fails.append("probe failed: " + name)
    dist = collections.Counter(c[3] for c in CASES)
    summary = (
        "self-test: %d checks, %d labelled cases (GREEN=%d AMBER=%d RESEARCH=%d RED=%d HOLD=%d), failures=%d"
        % (n, len(CASES), dist[GREEN], dist[AMBER], dist[RESEARCH], dist[RED], dist[HOLD], len(fails))
    )
    return summary, fails
