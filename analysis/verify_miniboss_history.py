"""Differential checks for Game+0x26558 mini-boss history input/output."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline


def main():
    histories = [[], [7], [8], [9], [10], [12], [13], [14], [7, 9],
                 [7, 8, 9, 10, 12, 13], [7, 8, 9, 10, 12, 13, 14]]
    rows = []
    for seed in (1, 2):
        for history in histories:
            name = f"seed-{seed}/history-{history}"
            try:
                result = generate_pipeline({"seed": seed, "stage": 3, "stage_type": 0,
                                            "all_achievements": True,
                                            "seen_minibosses": history})
                comparison = result["derived"].get("miniboss_history", {})
                passed = (result["verification"]["status"] == "matched"
                          and comparison.get("matched", False))
                row = {"name": name, "passed": passed,
                       "verification": result["verification"],
                       "history_comparison": comparison}
            except Exception as error:
                row = {"name": name, "passed": False,
                       "error": f"{type(error).__name__}: {error}"}
            rows.append(row)
            print("OK" if row["passed"] else "FAIL", name,
                  row.get("history_comparison", row.get("error")), flush=True)
    report = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    (ROOT / "results" / "miniboss-history-verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{len(rows)}")
    return int(report["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
