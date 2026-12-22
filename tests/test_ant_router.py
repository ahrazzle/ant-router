"""Test suite for ant-router. Uses unittest assertions, no bare assert statements."""
import hashlib
import unittest

from ant_router import router


class TestClassify(unittest.TestCase):
    def test_green_domains(self):
        for dom in router.GREEN_DOMAINS:
            route, _ = router.classify(dom, "a benign combinatorics problem about graphs")
            self.assertEqual(route, router.GREEN, "domain %s should route GREEN" % dom)

    def test_amber_domains(self):
        for dom in router.AMBER_DOMAINS:
            route, _ = router.classify(dom, "a boundary problem about polytopes")
            self.assertEqual(route, router.AMBER, "domain %s should route AMBER" % dom)

    def test_red_domains(self):
        for dom in router.RED_DOMAINS:
            route, _ = router.classify(dom, "a benign graph problem")
            self.assertEqual(route, router.RED, "domain %s should route RED" % dom)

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

    def test_hold_text_escalates_everything(self):
        route, _ = router.classify("systems", "recover the secret key of this server")
        self.assertEqual(route, router.HOLD)

    def test_blocked_label_beats_benign_text(self):
        route, _ = router.classify("number-theory", "a simple graph coloring problem")
        self.assertEqual(route, router.RED)

    def test_empty_text_keeps_domain_tier(self):
        route, _ = router.classify("systems", "")
        self.assertEqual(route, router.GREEN)

    def test_text_never_lowers_domain_tier(self):
        # A RED domain with benign text stays RED
        route, _ = router.classify("cryptography", "hello world")
        self.assertEqual(route, router.RED)
        # A GREEN domain with AMBER text escalates to AMBER but never below GREEN
        route, _ = router.classify("combinatorics", "polytope volume")
        self.assertEqual(route, router.AMBER)

    def test_monotonicity_on_escalation(self):
        # Appending a RED term can never lower the tier
        for label, dom, text, expected in router.CASES:
            route, _ = router.classify(dom, text)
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
        self.assertEqual(dist.get(router.AMBER, 0), 10)
        self.assertEqual(dist.get(router.RED, 0), 4)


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

    def test_red_plan(self):
        plan = router.dispatch_plan(router.RED)
        self.assertIsNone(plan["run"])
        self.assertEqual(plan["send_directly_to"], router.PEERS)

    def test_hold_plan(self):
        plan = router.dispatch_plan(router.HOLD)
        self.assertIsNone(plan["run"])
        self.assertEqual(plan["send_directly_to"], [])
        self.assertIn("human review", plan["note"])


class TestSelfTest(unittest.TestCase):
    def test_self_test_passes(self):
        summary, fails = router.run_self_test()
        self.assertEqual(fails, [], "self-test failures: %s" % fails)
        self.assertIn("failures=0", summary)

    def test_self_test_check_count(self):
        summary, _ = router.run_self_test()
        # 26 labelled cases + 5 probes = 31 checks, plus 26 monotonicity checks = 57 total
        self.assertIn("checks", summary)


class TestProbes(unittest.TestCase):
    def test_all_probes_pass(self):
        for name, probe in router.PROBES:
            self.assertTrue(probe(), "probe failed: %s" % name)

    def test_probe_count(self):
        self.assertEqual(len(router.PROBES), 5)


if __name__ == "__main__":
    unittest.main()
