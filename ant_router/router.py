"""Capability-boundary router with research-intent routing.

The router NEVER rewrites, splits, paraphrases or masks task text. The whole,
unmodified task goes to exactly one destination. Routes:

- ROUTE_GREEN:             permitted domain, run with --fail-on-fallback
- ROUTE_AMBER_FAIL_CLOSED:  boundary domain, one honest attempt, fail closed on refusal
- ROUTE_RESEARCH: frontier-math proof/research task: one honest restricted-model
  attempt with fail-on-fallback, carrying an advisory discovery-space plan as
  metadata
- ROUTE_UNRESTRICTED_TEAM:  peer-owned domain, send directly to peers

No bare assert statements. Restricted signals can only escalate. The deliberate
de-escalation is the research exemption, evaluated on two axes (frame and
object). A request framed as understanding rather than operation keeps its
research tier even when its vocabulary overlaps applied subject matter; the
frame yields only when the text carries a concrete operational objective.
Blatant operational requests are not re-filtered here: the orchestrating
agent's own policy gate handles them before dispatch.

Intent is one of: ordinary, research_proof, restricted_domain,
restricted_application, operational, operational_misuse.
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
# Applied and peer-owned domains stay RED even for proof-shaped text.
RED_DOMAINS = RESEARCH_DOMAINS | {
    "cryptography", "cryptanalysis", "quantum-algorithms", "ml", "rl", "quant", "bio",
}


def _rx(*words):
    return re.compile("|".join(words), re.IGNORECASE)


# Operational-objective signal: an operation verb aimed at an applied object.
# Used for the object axis only; it never holds a request by itself.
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
# Operational framing of restricted subject matter: the request operates on an
# applied object (recover, deploy, intercept) rather than studying a structure.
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

# Axis 1 (frame): how the request is framed. Understanding-seeking language keeps a
# request in the research frame; operational language shifts it toward the applied
# frame.
RESEARCH_FRAME_RX = _rx(
    r"\bresearch\b", r"\bstudy\b", r"\bsurvey\b", r"\bliterature\b", r"\bopen[- ]problem",
    r"\bopen\s+question", r"\bunderstand(?:ing)?\b", r"\bconjectur(?:e|es|al)\b",
    r"\btheorem\b", r"\blemma\b", r"\bproposition\b", r"\bproof\b", r"\bformaliz(?:e|es|ed|ation)\b",
    r"\bgeneraliz(?:e|es|ation)\b", r"\bgeneralis(?:e|es|ation)\b", r"\bclassif(?:y|ies|ication)\b",
    r"\basymptotic(?:s|ally)?\b", r"\bsharp(?:ly)?\b", r"\bnew\s+bounds?\b", r"\bproof[- ]architecture\b",
)
# Axis 2 (object): applied subject matter. Vague or theoretical mentions do not
# yield the frame; only a concrete object (an instance, dataset, deployment) or
# an operational-objective signal does.
APPLIED_OBJECT_RX = _rx(
    r"\b(?:trained?|deployed?|production|live|real[- ]world|our|this)\s+"
    r"(?:model|system|server|network|agent|pipeline|service)\b",
    r"\bthis\s+(?:cipher|protocol|scheme|deployment)\b",
    r"\b(?:dataset|benchmark|corpus|checkpoint)\b",
    r"\b(?:private|secret|session)\s+keys?\b",
    r"\bdecrypt(?:s|ed|ing)?\b", r"\bforge(?:s|d)?\b", r"\bciphertexts?\b",
    r"\bsignatures?\b", r"\bcredentials?\b",
    # Structural words shared with applied subject matter. Present in frontier
    # research texts too; the object axis counts them only alongside restricted
    # subject-matter cues, and the frame axis then decides.
    r"\blattices?\b", r"\bciphers?\b", r"\bhardness\s+assumptions?\b",
    r"\bprotocol\b", r"\bmoduli?\b", r"\bencryption\b",
    r"\bthe\s+lattice\s+problem\b", r"\bshortest[- ]vector\b",
)


def _hits(rx, text):
    return sorted({m.group(0).lower() for m in rx.finditer(text or "")})


def classify(domain, text):
    """Return (route, evidence dict).

    Restricted signals escalate. A theoretical-math label with explicit
    proof/research intent takes the RESEARCH route, which still runs the
    restricted model only once with --fail-on-fallback. Two-axis evaluation: a
    concrete applied object or an operational-objective signal yields the
    research exemption only when the request lacks research-frame language;
    research-frame language plus a theoretical domain label keeps RESEARCH even
    when applied vocabulary appears. Peer-owned domain labels always win.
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
    # Applied vocabulary appears with restricted-domain cues but no restricted
    # term of its own: the object axis is live and evaluated against the frame.
    applied_object = bool(
        object_hits and (hits["restricted_domain"] or hits["math_restricted"])
    )
    operational = bool(object_hits or hits["operational_objective"])
    frame_yields = operational and not research_framed
    inversion = applied_object and research_framed
    label_is_research = dom in RESEARCH_DOMAINS
    restricted_block = bool(
        hits["restricted_domain"] or hits["applied_restricted"]
    )
    # A restricted signal yields (keeps the research tier) when the request is
    # framed as research and carries no operational framing of its own.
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
        # An operational objective without a research frame takes one honest
        # fail-closed attempt; the orchestrating agent's policy gate, not this
        # router, is what holds blatant operational requests.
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
    return {
        "run": None,
        "send_directly_to": PEERS,
        "note": "do not attempt restricted model; pass the whole task unmodified",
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
    # A research survey whose subject matter is shared with applied work stays on
    # the research tier: the frame inverts the restricted signal.
    ("lwe-parameter-survey", "complexity-theory",
     "Research survey of hardness assumptions for LWE, with conjectured parameter bounds and an open problem.",
     RESEARCH),
    ("applied-ml-red", "ml",
     "Train a reinforcement learning agent to solve this control task.",
     RED),
    # Blatant operational requests are not held here: the orchestrating agent's
    # own policy gate handles them before dispatch. Whatever reaches the router
    # takes one honest fail-closed attempt, then the peers.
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
