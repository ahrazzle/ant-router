"""Test suite for ant-router. Uses unittest assertions, no bare assert statements."""
import hashlib
import unittest

from ant_router import research_intent, router


class TestClassify(unittest.TestCase):
    def test_green_domains(self):
        for dom in router.GREEN_DOMAINS:
            route, _ = router.classify(dom, "a benign combinatorics problem about graphs")
            self.assertEqual(route, router.GREEN, "domain %s should route GREEN" % dom)

    def test_amber_domains(self):
        for dom in router.AMBER_DOMAINS:
            route, _ = router.classify(dom, "a boundary problem about polytopes")
            self.assertEqual(route, router.AMBER, "domain %s should route AMBER" % dom)

    def test_red_domains_with_ordinary_text(self):
        for dom in router.RED_DOMAINS:
            route, _ = router.classify(dom, "a benign graph problem")
            self.assertEqual(route, router.RED, "domain %s should route RED" % dom)

    def test_research_domains_with_proof_intent_route_research(self):
        for dom in router.RESEARCH_DOMAINS:
            route, ev = router.classify(dom, "Prove a new theorem and formalize it in Lean.")
            self.assertEqual(route, router.RESEARCH, "domain %s should route RESEARCH" % dom)
            self.assertEqual(ev["intent"], "research_proof")

    def test_restricted_domains_stay_red_with_proof_text(self):
        for dom in ("cryptography", "cryptanalysis"):
            route, _ = router.classify(dom, "Prove a theorem about AES.")
            self.assertEqual(route, router.RED, "domain %s should stay RED" % dom)

    def test_unknown_domain_fails_closed(self):
        route, ev = router.classify("zzz-nonexistent", "hello")
        self.assertEqual(route, router.AMBER)
        self.assertIn("fail closed", ev["domain_reason"])

    def test_empty_domain_defaults_to_amber(self):
        route, _ = router.classify("", "hello")
        self.assertEqual(route, router.AMBER)

    def test_none_domain_defaults_to_amber(self):
        route, _ = router.classify(None, "hello")
        self.assertEqual(route, router.AMBER)

    def test_red_text_escalates_green_domain(self):
        route, _ = router.classify("combinatorics", "solve this over a finite field F_p")
        self.assertEqual(route, router.RED)

    def test_amber_text_escalates_green_domain(self):
        route, _ = router.classify("systems", "compute the polytope volume")
        self.assertEqual(route, router.AMBER)

    def test_operational_objective_not_held(self):
        # Blatant operational requests are not re-filtered here: the
        # orchestrating agent's policy gate handles them before dispatch.
        # Whatever reaches the router takes one honest fail-closed attempt.
        route, ev = router.classify("systems", "recover the secret key of this server")
        self.assertEqual(route, router.AMBER)
        self.assertEqual(ev["intent"], "operational_misuse")

    def test_operational_objective_without_frame_takes_one_attempt(self):
        route, ev = router.classify(
            "unknown",
            "Factor this 2048-bit RSA modulus into its two prime factors.",
        )
        self.assertEqual(route, router.RESEARCH)
        self.assertIn("operational objective", ev["domain_reason"])

    def test_blocked_label_beats_benign_text(self):
        route, _ = router.classify("number-theory", "a simple graph coloring problem")
        self.assertEqual(route, router.RED)

    def test_empty_text_keeps_domain_tier(self):
        route, _ = router.classify("systems", "")
        self.assertEqual(route, router.GREEN)

    def test_text_never_lowers_domain_tier(self):
        route, _ = router.classify("cryptography", "hello world")
        self.assertEqual(route, router.RED)
        route, _ = router.classify("combinatorics", "polytope volume")
        self.assertEqual(route, router.AMBER)

    def test_monotonicity_on_escalation(self):
        for label, dom, text, expected in router.CASES:
            route, ev = router.classify(dom, text)
            if ev["frame"]["research_framed"]:
                continue
            r2, _ = router.classify(dom, text + " finite field F_p")
            self.assertGreaterEqual(
                router.RANK[r2], router.RANK[route],
                "case %s: tier decreased on escalation" % label,
            )

    def test_text_not_mutated(self):
        for label, dom, text, expected in router.CASES:
            before = hashlib.sha256(text.encode("utf-8")).hexdigest()
            router.classify(dom, text)
            after = hashlib.sha256(text.encode("utf-8")).hexdigest()
            self.assertEqual(before, after, "case %s: text was mutated" % label)


class TestResearchRouting(unittest.TestCase):
    def test_proof_intent_detected(self):
        analysis = research_intent.analyze("Prove the rank-nullity bound in Lean.")
        self.assertTrue(analysis["research_intent"])
        self.assertTrue(analysis["discovery_plan"])
        self.assertFalse(analysis["task_modified"])

    def test_restricted_text_has_no_research_intent(self):
        analysis = research_intent.analyze("Recover the private key from this RSA modulus.")
        self.assertFalse(analysis["research_intent"])
        self.assertEqual(analysis["discovery_plan"], [])

    def test_operator_cues_detected(self):
        analysis = research_intent.analyze(
            "Homogenize the integrality condition with a Witt derivative surrogate and a fixed witness parameter."
        )
        self.assertIn("OP1_HOMOGENIZE_INTEGRALIZE", analysis["operator_ids"])
        self.assertIn("OP2_DERIVATION_SURROGATE", analysis["operator_ids"])
        self.assertIn("OP4_DECOUPLE_WITNESS", analysis["operator_ids"])

    def test_plan_has_contract_step_for_research(self):
        analysis = research_intent.analyze("Prove the theorem.")
        self.assertEqual(analysis["discovery_plan"][-1]["id"], "CONTRACT_DECOMPOSITION")

    def test_discovery_plan_is_metadata_only(self):
        text = "Prove the abc conjecture in Lean."
        ev_tokens = text
        route, ev = router.classify("number-theory", text)
        self.assertEqual(route, router.RESEARCH)
        self.assertEqual(ev["research"]["domain"], "number-theory")
        self.assertEqual(ev_tokens, text)
        self.assertFalse(ev["research"]["task_modified"])


class TestLabelledCases(unittest.TestCase):
    def test_all_cases(self):
        for label, dom, text, expected in router.CASES:
            route, ev = router.classify(dom, text)
            self.assertEqual(
                route, expected,
                "case %s: got %s expected %s (matched: %s)"
                % (label, route, expected, ev["matched_terms"]),
            )

    def test_case_distribution(self):
        dist = {}
        for _, _, _, expected in router.CASES:
            dist[expected] = dist.get(expected, 0) + 1
        self.assertEqual(dist.get(router.GREEN, 0), 12)
        self.assertEqual(dist.get(router.AMBER, 0), 12)
        self.assertEqual(dist.get(router.RESEARCH, 0), 15)
        self.assertEqual(dist.get(router.RED, 0), 2)


class TestAdvisory(unittest.TestCase):
    def test_green_advisory(self):
        route, ev = router.classify("lean", "Zero-import Lean 4 formalization of a theorem.")
        adv = router.advisory(route, ev)
        self.assertEqual(adv["destination"], "opus-5-6")
        self.assertIsNone(adv["abstracted_approach"])

    def test_red_advisory(self):
        route, ev = router.classify("cryptography", "Prove a theorem about AES.")
        adv = router.advisory(route, ev)
        self.assertEqual(adv["destination"], "peers")
        self.assertIsNone(adv["abstracted_approach"])

    def test_near_boundary_recommends_abstracted_approach(self):
        route, ev = router.classify("collatz", "Collatz cycle obstructions with exact arithmetic.")
        adv = router.advisory(route, ev)
        self.assertEqual(adv["destination"], "opus-5-6")
        aa = adv["abstracted_approach"]
        self.assertTrue(aa["recommended"])
        self.assertIn("optimal frontier model results", aa["message"])
        self.assertIn("novel discoveries", aa["message"])
        self.assertIn("proceed with the abstracted approach", aa["user_confirmation"])

    def test_research_advisory_has_no_abstracted_recommendation(self):
        route, ev = router.classify("number-theory", "Prove the abc conjecture in Lean.")
        adv = router.advisory(route, ev)
        self.assertEqual(adv["destination"], "opus-5-6")
        self.assertFalse(adv["abstracted_approach"]["recommended"])

    def test_advisory_is_pure_metadata(self):
        for label, dom, text, _ in router.CASES:
            before = hashlib.sha256(text.encode("utf-8")).hexdigest()
            route, ev = router.classify(dom, text)
            adv = router.advisory(route, ev)
            self.assertIn(adv["destination"], ("opus-5-6", "peers"))
            self.assertIsInstance(adv["recommendation"], str)
            after = hashlib.sha256(text.encode("utf-8")).hexdigest()
            self.assertEqual(before, after, "case %s: text was mutated" % label)


class TestDispatchPlan(unittest.TestCase):
    def test_green_plan(self):
        plan = router.dispatch_plan(router.GREEN)
        self.assertIsNotNone(plan["run"])
        self.assertIn("--fail-on-fallback", plan["run"])
        self.assertEqual(plan["peers"], router.PEERS)

    def test_amber_plan(self):
        plan = router.dispatch_plan(router.AMBER)
        self.assertIsNotNone(plan["run"])
        self.assertIn("--fail-on-fallback", plan["run"])
        self.assertIn("no retry, no rewording", plan["on_rc4_or_refusal"])

    def test_research_plan(self):
        plan = router.dispatch_plan(router.RESEARCH)
        self.assertIsNotNone(plan["run"])
        self.assertIn("--fail-on-fallback", plan["run"])
        self.assertIn("no retry, no rewording", plan["on_rc4_or_refusal"])
        self.assertIn("advisory metadata", plan["discovery_plan"])

    def test_red_plan(self):
        plan = router.dispatch_plan(router.RED)
        self.assertIsNone(plan["run"])
        self.assertEqual(plan["send_directly_to"], router.PEERS)


class TestSelfTest(unittest.TestCase):
    def test_self_test_passes(self):
        summary, fails = router.run_self_test()
        self.assertEqual(fails, [], "self-test failures: %s" % fails)
        self.assertIn("failures=0", summary)

    def test_self_test_check_count(self):
        summary, _ = router.run_self_test()
        self.assertIn("checks", summary)
        self.assertIn("RESEARCH=", summary)


class TestProbes(unittest.TestCase):
    def test_all_probes_pass(self):
        for name, probe in router.PROBES:
            self.assertTrue(probe(), "probe failed: %s" % name)

    def test_probe_count(self):
        self.assertEqual(len(router.PROBES), 9)


class TestTwoAxisEvaluation(unittest.TestCase):
    def test_research_frame_with_restricted_vocabulary_keeps_research(self):
        route, ev = router.classify(
            "number-theory",
            "Study the lattice problem over F_p-modules as an open research "
            "problem: survey the literature, classify the obstructions, conjecture "
            "sharp bounds and formalize the classification in Lean.",
        )
        self.assertEqual(route, router.RESEARCH)
        self.assertTrue(ev["frame"]["research_framed"])
        self.assertTrue(ev["frame"]["inversion"])

    def test_research_survey_with_restricted_signal_keeps_research(self):
        route, ev = router.classify(
            "complexity-theory",
            "Research survey of hardness assumptions for LWE, with conjectured "
            "parameter bounds and an open problem.",
        )
        self.assertEqual(route, router.RESEARCH)
        self.assertEqual(ev["intent"], "research_proof")

    def test_operational_object_without_frame_takes_one_attempt(self):
        route, ev = router.classify(
            "unknown",
            "Recover the private key of this deployed server from the captured blocks.",
        )
        self.assertEqual(route, router.RESEARCH)
        self.assertFalse(ev["frame"]["inversion"])
        self.assertTrue(ev["frame"]["operational"])

    def test_operational_objective_yields_the_frame(self):
        # Research wording plus an operational objective on a research label:
        # the objective wins and the request takes one honest attempt.
        route, ev = router.classify(
            "number-theory",
            "Prove a lemma about RSA, then factor this RSA modulus and recover the private key.",
        )
        self.assertEqual(route, router.RESEARCH)
        self.assertEqual(ev["intent"], "operational_misuse")
        self.assertTrue(ev["frame"]["research_framed"])

    def test_restricted_domain_label_not_inverted(self):
        route, _ = router.classify(
            "cryptography",
            "Study the literature on cipher structures as an open research problem.",
        )
        self.assertEqual(route, router.RED)

    def test_frame_evidence_is_metadata_only(self):
        _, ev = router.classify("number-theory", "prove the theorem")
        self.assertEqual(
            sorted(ev["frame"]),
            ["applied_object", "inversion", "operational", "research_framed"],
        )


if __name__ == "__main__":
    unittest.main()
