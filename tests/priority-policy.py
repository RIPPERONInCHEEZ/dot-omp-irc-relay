#!/usr/bin/env python3
"""Offline tests for optional public priority policy; sends no notices."""
import importlib.util
import pathlib
import sys
import unittest

root = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("dotline_priority_fixture", root / "policy/priority.py")
policy = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = policy
spec.loader.exec_module(policy)
A, P = policy.Assessment, policy.Priority


class PriorityTest(unittest.TestCase):
    def test_valid_labels_and_project(self):
        for label in P:
            with self.subTest(label=label):
                raw = f"{label.value} | Local LLM Testing | Owner review on Tue."
                n = policy.parse_notice(raw)
                self.assertEqual((n.declared, n.project_hint, n.detail, n.text),
                                 (label, "Local LLM Testing", "Owner review on Tue.", raw))

    def test_detail_can_have_extra_delimiters(self):
        self.assertEqual(policy.parse_notice("UPDATE | Demo | build | completed").detail, "build | completed")

    def test_malformed_legacy_and_overlength_are_not_dropped(self):
        for raw in ("Demo: complete", "urgent | Demo | Complete", "HIGH | Demo | Complete",
                    "URGENT|Demo|Complete", "UPDATE |  | Complete", "ACTION | Demo  | Complete",
                    "UPDATE | Demo | ", "URGENT | Demo | First\nSecond", "UPDATE | Demo | café",
                    "URGENT | Demo | " + "X"*221, "ACTION | X/../../@ | Review",
                    "UPDATE | Demo | trailing "):
            with self.subTest(raw=raw):
                n = policy.parse_notice(raw)
                self.assertIsNone(n.declared)
                self.assertEqual(n.text, raw)

    def test_max_length_boundary(self):
        prefix = "UPDATE | Demo | "
        self.assertEqual(policy.parse_notice(prefix + "A" * (220 - len(prefix))).declared, P.UPDATE)
        self.assertIsNone(policy.parse_notice(prefix + "A" * (221 - len(prefix))).declared)

    def test_non_string_is_not_a_notice(self):
        with self.assertRaises(TypeError):
            policy.parse_notice({"priority": "URGENT"})

    def test_false_urgent_is_update(self):
        n = policy.parse_notice("URGENT | Demo | The routine report is ready.")
        self.assertEqual(n.declared, P.URGENT)
        self.assertEqual(policy.delivery_priority(A()), P.UPDATE)

    def test_action_tag_without_verified_action_stays_update(self):
        self.assertEqual(policy.parse_notice("ACTION | Demo | No action needed yet.").declared, P.ACTION)
        self.assertEqual(policy.delivery_priority(A()), P.UPDATE)

    def test_every_urgent_condition_bypasses(self):
        for flag in ("major_blocker", "credible_risk", "time_critical_decision"):
            with self.subTest(flag=flag):
                self.assertEqual(policy.delivery_priority(A(**{flag: True})), P.URGENT)

    def test_unlabeled_outage(self):
        n = policy.parse_notice("The only verified backup is unavailable.")
        self.assertIsNone(n.declared)
        self.assertEqual(policy.delivery_priority(A(credible_risk=True)), P.URGENT)

    def test_low_sender_hint_does_not_hide_urgent(self):
        self.assertEqual(policy.parse_notice("UPDATE | Demo | Serving has stopped.").declared, P.UPDATE)
        self.assertEqual(policy.delivery_priority(A(major_blocker=True)), P.URGENT)

    def test_action_and_urgent_precedence(self):
        self.assertEqual(policy.delivery_priority(A(actionable_by_owner=True)), P.ACTION)
        self.assertEqual(policy.delivery_priority(A(actionable_by_owner=True, time_critical_decision=True)), P.URGENT)

    def test_peer_string_not_boolean(self):
        for x in ("true", "false", 0, 1, ["validator"]):
            with self.subTest(x=x), self.assertRaises(TypeError):
                A(major_blocker=x)

    def test_no_routines_on_fast_wake(self):
        rows = [("a", A()), ("b", A(actionable_by_owner=True)),
                ("c", A(major_blocker=True)), ("d", A(credible_risk=True))]
        self.assertEqual(policy.plan_delivery(rows, fast_wake=True), (("c","d"), (), ()))
        self.assertEqual(policy.plan_delivery(rows, fast_wake=False), (("c","d"), ("b",), ("a",)))

    def test_urgent_after_burst(self):
        rows = [(str(i), A()) for i in range(40)] + [("risk", A(credible_risk=True))]
        self.assertEqual(policy.plan_delivery(rows, fast_wake=True), (("risk",), (), ()))
        self.assertEqual(len(policy.plan_delivery(rows, fast_wake=False)[2]), 40)

    def test_empty(self):
        self.assertEqual(policy.plan_delivery([], fast_wake=True), ((), (), ()))
        self.assertEqual(policy.plan_delivery([], fast_wake=False), ((), (), ()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
