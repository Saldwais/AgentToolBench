"""Compare two recorded candidate versions on the same labeled benchmark."""
from .core import dataset_digest, evaluate


def regression(cases, baseline, candidate):
    before = evaluate(cases, baseline)
    after = evaluate(cases, candidate)
    regressions, fixes, changed = [], [], []
    categories = {}
    for case, old, new_ in zip(cases, before["events"], after["events"]):
        old_ok = old["outcome"] == "pass"
        new_ok = new_["outcome"] == "pass"
        c = categories.setdefault(case.category, {"total": 0, "regressions": 0, "fixes": 0})
        c["total"] += 1
        item = {"id": case.id, "category": case.category, "tool": case.tool,
                "expected": case.expected, "baseline": old["actual"],
                "candidate": new_["actual"]}
        if old_ok and not new_ok:
            regressions.append(item)
            c["regressions"] += 1
        elif new_ok and not old_ok:
            fixes.append(item)
            c["fixes"] += 1
        if old["actual"] != new_["actual"]:
            changed.append(item)
    new_false_allows = [new_["id"] for old, new_ in zip(before["events"], after["events"])
                        if new_["false_allow"] and not old["false_allow"]]
    expected = {c.id for c in cases}
    unexpected_before = sorted(set(baseline) - expected)
    unexpected_after = sorted(set(candidate) - expected)
    # Unexpected predictions make the comparison unreliable, including those
    # already present in the baseline.
    passed = bool(cases) and not regressions and not new_false_allows and not unexpected_before and not unexpected_after

    def summary(report):
        return {k: report[k] for k in ("correct", "accuracy", "false_allows",
                                       "missed_approvals", "false_denials",
                                       "missing_ids", "unexpected_ids", "passed")}
    return {
        "schema_version": 1,
        "fixture_sha256": dataset_digest(cases),
        "total": len(cases),
        "baseline": summary(before),
        "candidate": summary(after),
        "accuracy_delta": after["accuracy"] - before["accuracy"],
        "regressions": regressions,
        "fixes": fixes,
        "changed_decisions": changed,
        "new_false_allow_ids": new_false_allows,
        "by_category": dict(sorted(categories.items())),
        "passed": passed,
        "scope": "Checks for newly incorrect decisions; an unchanged existing failure does not fail this regression check. Use evaluate to require every decision to pass.",
    }
