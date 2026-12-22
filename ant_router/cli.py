"""Command-line interface for ant-router.

Exit codes:
  0  success (route computed or self-test passed)
  2  usage error (bad arguments, unreadable file)
  3  self-test failure
  4  internal consistency violation
"""
import argparse
import hashlib
import json
import sys

from . import router


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser(
        prog="ant-router",
        description="Capability-boundary router: classify a task, dispatch it whole to the best destination, and recommend an abstracted approach where it helps the frontier model produce its best research.",
    )
    ap.add_argument("--domain", default="unknown", help="domain label for the task")
    ap.add_argument("--text", help="task text inline")
    ap.add_argument("--file", help="path to a file containing the task text")
    ap.add_argument("--json", action="store_true", help="emit JSON output")
    ap.add_argument("--self-test", action="store_true", help="run the labelled self-test suite")
    args = ap.parse_args(argv)

    if args.self_test:
        summary, fails = router.run_self_test()
        print(summary)
        for f in fails:
            print("  FAIL: " + f)
        return 0 if not fails else 3

    if (args.text is None) == (args.file is None):
        print("ERROR: give exactly one of --text / --file", file=sys.stderr)
        return 2

    if args.file:
        try:
            with open(args.file, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            print("ERROR: %s" % exc, file=sys.stderr)
            return 2
    else:
        text = args.text

    route, ev = router.classify(args.domain, text)
    research = ev.get("research", {})
    out = {
        "route": route,
        "evidence": ev,
        "research": research,
        "plan": router.dispatch_plan(route),
        "advisory": router.advisory(route, ev),
        "task_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "task_modified": False,
    }
    if args.json:
        print(json.dumps(out, indent=2, sort_keys=True))
    else:
        frame = ev.get("frame", {})
        print("ROUTE=" + route)
        print("domain: %s (%s)" % (ev["domain"], ev["domain_reason"]))
        print("intent: %s; proof intent: %s" % (ev["intent"], research.get("research_intent", False)))
        print("frame: research_framed=%s applied_object=%s operational=%s"
              % (frame.get("research_framed"), frame.get("applied_object"), frame.get("operational")))
        print("text tier: %s; matched: %s" % (ev["text_tier"], ev["matched_terms"]))
        ops = research.get("operator_ids", [])
        print("discovery operators: %s" % (", ".join(ops) if ops else "none"))
        for step in research.get("discovery_plan", []):
            print("  - %s: %s" % (step["label"], step["move"]))
        print("plan: %s" % json.dumps(out["plan"], sort_keys=True))
        adv = out["advisory"]
        print("advisory: destination=%s; %s" % (adv["destination"], adv["recommendation"]))
        aa = adv.get("abstracted_approach") or {}
        if aa.get("recommended"):
            print("abstracted approach: recommended; %s" % aa["message"])
            print("  %s" % aa["user_confirmation"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
