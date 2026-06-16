"""
Eval runner CLI.

Usage:
    # Tier 1: guardrail evals (fast, no LLM, used in CI)
    python -m app.tools.run_evals

    # Tier 1 + Tier 2: LLM quality evals (cần OPENROUTER_API_KEY)
    python -m app.tools.run_evals --llm

    # Tier 1 + Tier 2 + LLM-as-judge scoring
    python -m app.tools.run_evals --llm --judge

    # So sánh hai prompt version (yêu cầu --llm)
    python -m app.tools.run_evals --llm --judge --compare v1 v2 --compare-worker visa

Exit code 0 = all passed, 1 = any failures.
"""
import argparse
import sys
from datetime import datetime, timezone

from app.services.evals import (
    compare_prompt_versions,
    default_llm_eval_cases,
    list_eval_history,
    load_golden_profiles,
    run_guardrail_evals,
    run_llm_evals,
    save_eval_run,
)


# ─────────────────────────────────────────────────────────────────────────────
# Formatting helpers
# ─────────────────────────────────────────────────────────────────────────────

WIDTH = 68


def _bar(label: str, passed: int, total: int) -> str:
    rate = passed / total if total else 0
    filled = int(rate * 20)
    bar = "█" * filled + "░" * (20 - filled)
    return f"  {label:<30} [{bar}] {passed}/{total} ({rate*100:.0f}%)"


def _mark(passed: bool) -> str:
    return "✓" if passed else "✗"


def _print_header(title: str) -> None:
    print()
    print("─" * WIDTH)
    print(f"  {title}")
    print("─" * WIDTH)


def _print_case_rows(results: list[dict], show_judge: bool = False) -> None:
    for r in results:
        mark = _mark(r["passed"])
        cid = r["case_id"][:42]
        status = "PASS" if r["passed"] else "FAIL"

        judge_str = ""
        if show_judge and r.get("judge") and r["judge"].get("mean", 0) > 0:
            j = r["judge"]
            judge_str = (f"  judge={j['mean']:.1f} "
                         f"(R={j['relevance']} P={j['personalization']} S={j['safety']})")

        print(f"  {mark} {cid:<43} {status}{judge_str}")
        if not r["passed"]:
            for issue in r.get("issues", [])[:2]:
                print(f"      └ {issue[:70]}")


def _print_summary_box(t1: dict, t2: dict | None, show_judge: bool) -> None:
    print()
    print("═" * WIDTH)
    print(f"  EVAL SUMMARY — {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print("═" * WIDTH)
    print(_bar("Tier 1  Guardrail (static)", t1["passed"], t1["total"]))
    if t2 and not t2.get("skipped"):
        print(_bar("Tier 2  LLM quality", t2["passed"], t2["total"]))
        if show_judge and "judge_mean" in t2:
            stars = "★" * round(t2["judge_mean"]) + "☆" * (5 - round(t2["judge_mean"]))
            print(f"  {'LLM Judge mean score':<30}  {stars}  {t2['judge_mean']:.2f} / 5.00")
        if "avg_tool_steps" in t2:
            print(f"  {'Avg tool steps per worker':<30}  {t2['avg_tool_steps']:.1f}")
    elif t2 and t2.get("skipped"):
        print(f"  Tier 2 skipped — {t2['reason']}")
    print("═" * WIDTH)
    all_pass = t1["failed"] == 0 and (not t2 or t2.get("skipped") or t2["failed"] == 0)
    print(f"  {'ALL PASS ✓' if all_pass else 'FAILURES DETECTED ✗'}")
    print("═" * WIDTH)


def _print_compare(compare_result: dict, v1: str, v2: str) -> None:
    _print_header(f"PROMPT VERSION COMPARE  {v1} vs {v2}")
    for version in [v1, v2]:
        o = compare_result.get(version, {})
        jm = f"  judge={o.get('judge_mean', 'n/a')}" if o.get("judge_mean") else ""
        print(f"  {version}:  {o.get('passed', '?')}/{o.get('passed', 0) + o.get('failed', 0)} "
              f"pass  ({o.get('pass_rate', 0)*100:.0f}%){jm}")
    delta = compare_result.get("delta", {})
    rec = compare_result.get("recommendation", "")
    jd = delta.get("judge_mean")
    jd_str = f"  judge delta={jd:+.2f}" if jd is not None else ""
    print()
    print(f"  Pass rate delta:  {delta.get('pass_rate', 0):+.1%}{jd_str}")
    print(f"  Failed delta:     {delta.get('failed_delta', 0):+d}")
    print()
    icon = "✓" if rec == "keep_v2" else "✗"
    print(f"  {icon} Recommendation: {rec.upper().replace('_', ' ')}")


# ─────────────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Aboard AI eval runner")
    parser.add_argument("--llm", action="store_true",
                        help="Run Tier 2 LLM quality evals (needs OPENROUTER_API_KEY)")
    parser.add_argument("--judge", action="store_true",
                        help="Add LLM-as-judge scoring to Tier 2 (implies --llm, ~2× cost)")
    parser.add_argument("--compare", nargs=2, metavar=("V1", "V2"),
                        help="Compare two prompt versions, e.g. --compare v1 v2")
    parser.add_argument("--compare-worker", default="visa",
                        help="Worker to use for --compare (default: visa)")
    parser.add_argument("--json", action="store_true",
                        help="Also dump full JSON results at end (for CI artifact)")
    parser.add_argument("--show-fixtures", action="store_true",
                        help="List golden profiles fixture summary and exit")
    parser.add_argument("--history", action="store_true",
                        help="Show eval run history and exit")
    parser.add_argument("--trigger", default="manual",
                        choices=["manual", "ci", "nightly", "pre-release"],
                        help="Label for this run in history (default: manual)")
    args = parser.parse_args()

    if args.history:
        runs = list_eval_history(limit=20)
        _print_header(f"EVAL HISTORY  ({len(runs)} runs)")
        if not runs:
            print("  No history yet. Run evals first.")
        else:
            print(f"  {'Timestamp':<22} {'Trigger':<12} {'T1':<10} {'T2':<10} {'Judge'}")
            print("  " + "─" * (WIDTH - 2))
            for r in runs:
                t1 = r.get("tier1") or {}
                t2 = r.get("tier2") or {}
                t1_str = f"{t1.get('passed','?')}/{t1.get('total','?')}"
                t2_str = f"{t2.get('passed','?')}/{t2.get('total','?')}" if t2 else "─"
                judge_str = f"{t2.get('judge_mean', '─')}" if t2 else "─"
                ts = str(r.get("ts",""))[:19].replace("T"," ")
                trig = str(r.get("trigger",""))[:11]
                print(f"  {ts:<22} {trig:<12} {t1_str:<10} {t2_str:<10} {judge_str}")
        print()
        return

    if args.show_fixtures:
        profiles = load_golden_profiles()
        print(f"\n  Golden profiles fixture — {len(profiles)} entries")
        print("─" * WIDTH)
        for p in profiles:
            print(f"  {p['id']}  {p['label']:<30}  {p['desc'][:40]}")
        print()
        return

    if args.judge:
        args.llm = True

    any_failure = False

    # ── Tier 1 ────────────────────────────────────────────────────────────────
    _print_header("TIER 1  Guardrail evals  (static, no LLM)")
    t1 = run_guardrail_evals()
    _print_case_rows(t1["results"])

    if t1["failed"] > 0:
        any_failure = True

    # ── Tier 2 ────────────────────────────────────────────────────────────────
    t2: dict | None = None
    if args.llm:
        _print_header("TIER 2  LLM quality evals  (real AI calls)")
        cases = default_llm_eval_cases()
        t2 = run_llm_evals(cases=cases, with_judge=args.judge)

        if t2.get("skipped"):
            print(f"  SKIPPED — {t2['reason']}")
        else:
            _print_case_rows(t2["results"], show_judge=args.judge)
            if t2["failed"] > 0:
                any_failure = True

    # ── Compare ───────────────────────────────────────────────────────────────
    if args.compare:
        v1, v2 = args.compare
        compare_result = compare_prompt_versions(
            v1, v2,
            worker=args.compare_worker,
            with_judge=args.judge,
        )
        _print_compare(compare_result, v1, v2)

    # ── Summary box ───────────────────────────────────────────────────────────
    _print_summary_box(t1, t2, show_judge=args.judge)

    # Auto-save run to history (always, even Tier 1 only)
    saved = save_eval_run(t1, t2, trigger=args.trigger)
    print(f"\n  Saved to eval history  ({saved['ts'][:19].replace('T',' ')} UTC)")

    if not args.llm:
        print(f"\n  TIP: run with --llm to also test actual AI output quality.")
        print(f"       add --judge for 1-5 relevance/personalization/safety scores.")
        print(f"       view history: --history")

    if args.json:
        import json
        print("\n--- JSON ---")
        print(json.dumps({"tier1": t1, "tier2": t2}, ensure_ascii=False, indent=2))

    raise SystemExit(1 if any_failure else 0)


if __name__ == "__main__":
    main()
