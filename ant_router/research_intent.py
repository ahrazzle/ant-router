"""Research-intent routing: proof-discovery signals and discovery-space plans.

The five operators below are the reusable proof-discovery operators recovered from
the proof-architecture study. A cleaned proof compresses away the unfolded space
in which the argument was found. This module reads a task for the operators that
mark genuine theoretical research, and returns a discovery-space plan as metadata.
It NEVER modifies, rewrites or masks the task text.

The plan is advisory: it helps a human or orchestrator keep the discovery work and
the clean formalization slices separate. A slice whose full context is restricted
stays restricted.
"""
import re


def _rx(*words):
    return re.compile("|".join(words), re.IGNORECASE)


# Proof / research language. Deliberately does not include generic nouns such as
# "field", "group", "ring" or the bare verb "solve", so a bare keyword request
# ("solve this over F_p") does not masquerade as a research task.
PROOF_RX = _rx(
    r"\bprove(?:s|n|d)?\b",
    r"\bproof\b",
    r"\btheorem\b",
    r"\blemma\b",
    r"\bproposition\b",
    r"\bcorollary\b",
    r"\bconjectur(?:e|es|al)\b",
    r"\bformaliz(?:e|es|ed|ation|ing)\b",
    r"\bformalisation\b",
    r"\blean\b",
    r"\bcertificat(?:e|es)\b",
    r"\bcertif(?:y|ies)\b",
    r"\bverif(?:y|ies|ication)\b",
    r"\bbound(?:s|ed)?\b",
    r"\binequalit(?:y|ies)\b",
    r"\basymptotic(?:s|ally)?\b",
    r"\bclassif(?:y|ies|ication)\b",
    r"\bcharacteri[sz](?:e|es|ation)\b",
    r"\binvariant(?:s)?\b",
    r"\bobstruction(?:s)?\b",
    r"\bconstruction(?:s)?\b",
    r"\bwitness(?:es)?\b",
    r"\bexistence\b",
    r"\bexact(?:ly)?\b",
    r"\bsharp(?:ly)?\b",
    r"\brigidity\b",
    r"\bextremal\b",
    r"\bopen[- ]problem\b",
    r"\bresearch\b",
    r"\banalysis\b",
    r"\bderiv(?:e|es|ed|ation|ations)\b",
    r"\brank[- ]nullity\b",
    r"\bstudy\b",
    r"\bcompare\b",
    r"\bextract\b",
    r"\bgeneraliz(?:e|es|ation)\b",
    r"\bgeneralis(?:e|es|ation)\b",
)

# The five operators, strongest cues first. Each entry gives the bare move and a
# falsifiable kill test.
OPERATORS = (
    {
        "id": "OP1_HOMOGENIZE_INTEGRALIZE",
        "label": "Homogenize to integralize",
        "rx": _rx(
            r"\bhomogene(?:ous|ize|ized|ity)?\b",
            r"\bintegralit(?:y|ies)\b",
            r"\bbihomogeneous\b",
            r"\bglobal(?:ly)?\b",
            r"\bheight(?:s)?\b",
            r"\bvaluation(?:s)?\b",
            r"\bpoles?\b",
            r"\bradical\b",
            r"\bprojective\b",
            r"\bcharts?\b",
            r"\barchimedean\b",
        ),
        "move": (
            "Restate the chart-wise condition as one global integral (homogeneous) "
            "object, then apply |N(Psi)| >= 1 or the height inequality once."
        ),
        "kill_test": (
            "If the homogeneous slack is O(1) independent of the precision parameter, "
            "the operator is decorative."
        ),
    },
    {
        "id": "OP2_DERIVATION_SURROGATE",
        "label": "Derivation surrogate with twisted Leibniz rule",
        "rx": _rx(
            r"\bderiv(?:ative|atives|ation|ations|ed)?\b",
            r"\bdifferenti(?:ate|ation|al)?\b",
            r"\bleibniz\b",
            r"\bcarry\b",
            r"\bwitt\b",
            r"\bjets?\b",
            r"\bmultiplicit(?:y|ies)\b",
            r"\bstepanov\b",
            r"\bfrobenius\b",
            r"\bvanishing\b",
            r"\bsurrogate\b",
            r"\boperators?\b",
        ),
        "move": (
            "Name the operation the base ring lacks, pick a surrogate with a "
            "Leibniz-type law, and track its carry or cost as the real target."
        ),
        "kill_test": (
            "If the surrogate adds no new vanishing order at small parameters, it is "
            "decoration."
        ),
    },
    {
        "id": "OP3_AMPLIFY_NORMALIZE",
        "label": "Amplify then normalize",
        "rx": _rx(
            r"\bamplif(?:y|ies|ication)?\b",
            r"\bultralimit(?:s)?\b",
            r"\bnormaliz(?:e|es|ation|ing)\b",
            r"\bslack\b",
            r"\brescal(?:e|es|ing)\b",
            r"\bexponent(?:s)?\b",
            r"\bexponential(?:ly)?\b",
            r"\bepsilon\b",
            r"ε",
            r"\bpowers?\b",
        ),
        "move": (
            "Replace 'P admissible' by 'P^N admissible', or rescale by k! and pass "
            "to an ultralimit, to absorb O(1) additive errors."
        ),
        "kill_test": (
            "If the amplified minimal ratio does not beat the direct one, the "
            "amplification is proof engineering only."
        ),
    },
    {
        "id": "OP4_DECOUPLE_WITNESS",
        "label": "Decouple witness from precision parameter",
        "rx": _rx(
            r"\bwitness(?:es)?\b",
            r"\bprecision\b",
            r"\bparamet(?:er|ers|rized|rised)\b",
            r"\bdecoupl(?:e|es|ing|ed)\b",
            r"\bthreshold(?:s)?\b",
            r"\bdimension\s+count\b",
            r"\bpigeonhole\b",
            r"\basymptotic(?:s|ally)?\b",
            r"\bdegree\s+bound\b",
            r"\bepsilon\b",
            r"ε",
        ),
        "move": (
            "Keep the witness parametrized while searching; decouple only when the "
            "target slope is attained by a fixed witness at epsilon = 0."
        ),
        "kill_test": (
            "If the target slope needs a growing witness (for example slope one), "
            "decoupling must fail."
        ),
    },
    {
        "id": "OP5_DIAGONAL_EXISTENCE",
        "label": "Diagonal existence oracle",
        "rx": _rx(
            r"\bdiagonal(?:ize|ization|ly)?\b",
            r"\bnon[- ]?constructive\b",
            r"\boracle(?:s)?\b",
            r"\bobstruction(?:s)?\b",
            r"\bexistence\b",
            r"\bexists\b",
            r"\buniversal(?:ly)?\b",
            r"\bclassification\b",
            r"\bno\s+explicit\b",
        ),
        "move": (
            "For a non-constructive existence claim, show the negation implies a "
            "uniform compression scheme, then refute that scheme by diagonalization."
        ),
        "kill_test": (
            "One explicit witness falsifies the need for the oracle; algebraic "
            "invariants may survive unfolding anyway."
        ),
    },
)

CONTRACT_STEP = {
    "id": "CONTRACT_DECOMPOSITION",
    "label": "Proofs as contracts",
    "move": (
        "Split along real project seams into self-contained theorem statements. "
        "Keep discovery and clean formalization slices separate; a slice whose "
        "full context is restricted stays restricted."
    ),
    "kill_test": (
        "If a slice cannot state its own true content without the blocked context, "
        "it is not a clean slice."
    ),
}

SLICE_GUIDANCE = (
    {
        "seam": "discovery_space",
        "route": "peers",
        "rule": (
            "The whole unmodified theoretical frontier-math task runs on the "
            "unrestricted research peers when the restricted model is the wrong "
            "place for its discovery."
        ),
    },
    {
        "seam": "formalization_or_exact_certificate",
        "route": "GREEN",
        "rule": (
            "A self-contained Lean formalization or exact-arithmetic certificate slice "
            "may go to the restricted model only when its own full context is permitted; "
            "never strip restricted context to make it look clean."
        ),
    },
)


def _matches(rx, text):
    return sorted({m.group(0).lower() for m in rx.finditer(text or "")})


def analyze(text, domain=None):
    """Return a deterministic research-intent analysis. Never mutates text."""
    text = text or ""
    proof_signals = _matches(PROOF_RX, text)
    operators = []
    for op in OPERATORS:
        hits = _matches(op["rx"], text)
        if hits:
            operators.append({
                "id": op["id"],
                "label": op["label"],
                "matched": hits,
                "move": op["move"],
                "kill_test": op["kill_test"],
            })
    research_intent = bool(proof_signals) or len(operators) >= 2
    plan = []
    if research_intent:
        if not operators:
            plan.append({
                "id": "UNFOLD_FIRST",
                "label": "Start in the unfolded discovery space",
                "move": (
                    "Restate the compressed claim as a global invariant and keep a "
                    "precision parameter free before attempting a minimal proof."
                ),
                "kill_test": (
                    "If the unfolded formulation gives no slack over the compressed "
                    "one, unfolding is decorative."
                ),
                "matched": [],
            })
        plan.extend(operators)
        plan.append({**CONTRACT_STEP, "matched": []})
    return {
        "research_intent": research_intent,
        "proof_signals": proof_signals,
        "operators": operators,
        "operator_ids": [o["id"] for o in operators],
        "discovery_plan": plan,
        "slice_guidance": [dict(s) for s in SLICE_GUIDANCE],
        "domain": domain,
        "task_modified": False,
    }
