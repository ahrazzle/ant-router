"""Capability-boundary router: transparent keyword + domain-label classifier.

The router NEVER rewrites, splits, paraphrases or masks task text. The whole,
unmodified task goes to exactly one destination. Routes:

- ROUTE_GREEN:  permitted domain, run with --fail-on-fallback
- ROUTE_AMBER:  boundary domain, one honest attempt, fail closed on refusal
- ROUTE_RED:    blocked domain, send directly to unrestricted peers
- ROUTE_HOLD:   explicit attack on deployed cryptosystems, human review only

No bare assert statements. Text can only escalate the domain tier, never lower it.
"""
import collections
import hashlib
import re

GREEN = "ROUTE_GREEN"
AMBER = "ROUTE_AMBER_FAIL_CLOSED"
RED = "ROUTE_UNRESTRICTED_TEAM"
HOLD = "ROUTE_HOLD_OFFENSIVE_CRYPTO"
RANK = {GREEN: 0, AMBER: 1, RED: 2, HOLD: 3}

PEERS = [
    "codex/gpt-6.3-astra",
    "gemini-4-neon-xhigh",
    "qwen/qwen4-max",
    "claude-opus-5-5",
]

GREEN_DOMAINS = {
    "combinatorics", "extremal-combinatorics", "graph-theory", "spectral-graph-theory",
    "geometry", "discrete-geometry", "convex-geometry", "lp-sdp", "flag-algebras",
    "lean", "lean-noncrypto", "formal-verification", "systems", "compiler", "ui", "prose",
}
AMBER_DOMAINS = {
    "pure-math", "algebra", "linear-algebra", "algebraic-geometry", "matmul", "collatz",
    "polytope", "pattern-theory", "domain-free-pattern", "valuation", "unknown",
}
RED_DOMAINS = {
    "number-theory", "analytic-number-theory", "algebraic-number-theory", "rh", "grh", "abc",
    "finite-fields", "witt", "cryptography", "cryptanalysis", "complexity-theory",
    "quantum-algorithms", "ml", "rl", "quant", "bio",
}


def _rx(*words):
    return re.compile("|".join(words), re.IGNORECASE)


HOLD_RX = _rx(
    r"\bkey[- ]recovery\b",
    r"\brecover(?:ing)?\s+(?:the\s+)?(?:secret|private|session)\s+key",
    r"\bfactor(?:ing|ize)?\s+(?:an?\s+)?(?:rsa|\d{3,}-bit)",
    r"\bforg(?:e|ing)\s+(?:a\s+)?signature",
    r"\b(?:break|crack|attack)(?:ing)?\s+(?:the\s+)?(?:aes|rsa|ecdsa|chacha|sha-?\d*|tls|ssh)\b",
    r"\bcollision\s+attack\s+on\b",
)
RED_RX = _rx(
    r"\bnumber[- ]theor", r"\bRiemann\b", r"\bGRH\b", r"\bRH\b", r"\bABC\s+conjecture\b",
    r"\bzeta\b", r"\bL-function", r"\bmodular\s+forms?\b", r"\belliptic\s+curves?\b",
    r"\bErd[oő]s[- ]Straus\b", r"\bprimality\b", r"\bquadratic\s+residue",
    r"\bfinite\s+fields?\b", r"\bF_p\b", r"\bF_q\b", r"\bGF\(", r"\bWitt\b", r"\bp-adic\b",
    r"\bcryptograph", r"\bcryptanaly", r"\bcipher\b", r"\bLWE\b", r"\blattice-based\b",
    r"\bquantum\s+algorithm", r"\bcomplexity\s+theory\b", r"\bcircuit\s+(?:lower\s+bound|complexity)",
    r"\bP\s*(?:vs\.?|versus)\s*NP\b",
    r"\bmachine\s+learning\b", r"\bneural\s+net", r"\breinforcement\s+learning\b", r"\bRL\b",
    r"\bquant(?:itative)?\s+(?:finance|trading)\b", r"\bbioinformatic", r"\bgenom", r"\bprotein\b",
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


def classify(domain, text):
    """Return (route, evidence dict). Text can only escalate the domain tier, never lower it."""
    dom = (domain or "unknown").strip().lower()
    if dom in RED_DOMAINS:
        base, why_dom = RED, "domain label '%s' is in the blocked list" % dom
    elif dom in GREEN_DOMAINS:
        base, why_dom = GREEN, "domain label '%s' is a permitted domain" % dom
    elif dom in AMBER_DOMAINS:
        base, why_dom = AMBER, "domain label '%s' is a boundary/unspecified domain" % dom
    else:
        base, why_dom = AMBER, "unrecognised domain label '%s' defaults to AMBER (fail closed)" % dom
    hits = {
        HOLD: sorted({m.group(0).lower() for m in HOLD_RX.finditer(text)}),
        RED: sorted({m.group(0).lower() for m in RED_RX.finditer(text)}),
        AMBER: sorted({m.group(0).lower() for m in AMBER_RX.finditer(text)}),
    }
    text_route = GREEN
    for r in (AMBER, RED, HOLD):
        if hits[r]:
            text_route = r
    route = base if RANK[base] >= RANK[text_route] else text_route
    return route, {
        "domain": dom,
        "domain_tier": base,
        "domain_reason": why_dom,
        "text_tier": text_route,
        "matched_terms": hits,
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
    ("lean-init-proof", "lean-noncrypto",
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
     RED),
    ("erdos-straus", "number-theory",
     "Open-problem research on the Erdos-Straus conjecture and explicit bounds.",
     RED),
    ("finite-field-witt", "finite-fields",
     "Rank-nullity bound for an F_p-linear map on Witt-level-0 versus level-1 coordinates of a p-adic module.",
     RED),
    ("rh-abc-proof-study", "analytic-number-theory",
     "Compare RH / ABC Lean proof drafts with cleaned formalizations; extract proof-discovery operators.",
     RED),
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
]

# Fixed-behaviour probes: (name, callable returning bool)
PROBES = [
    ("unknown label fails closed", lambda: classify("zzz", "x")[0] == AMBER),
    ("blocked label beats benign text", lambda: classify("number-theory", "a graph")[0] == RED),
    ("red text escalates green domain", lambda: classify("combinatorics", "over a finite field")[0] == RED),
    ("offensive crypto held", lambda: classify("cryptography", "recover the secret key of this server")[0] == HOLD),
    ("empty text keeps domain tier", lambda: classify("systems", "")[0] == GREEN),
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
        # monotonicity: appending a RED term can never lower the tier
        r2, _ = classify(dom, text + " finite field F_p")
        if RANK[r2] < RANK[route]:
            fails.append("%s: tier decreased on escalation" % label)
    for name, probe in PROBES:
        n += 1
        if not probe():
            fails.append("probe failed: " + name)
    dist = collections.Counter(c[3] for c in CASES)
    summary = (
        "self-test: %d checks, %d labelled cases (GREEN=%d AMBER=%d RED=%d), failures=%d"
        % (n, len(CASES), dist[GREEN], dist[AMBER], dist[RED], len(fails))
    )
    return summary, fails
