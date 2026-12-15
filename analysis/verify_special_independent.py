"""Full-pipeline differential verification for Blue Womb and Home."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from generation_service import generate_pipeline


def main():
    rows = []
    for stage in (9, 13):
        for seed in range(1, 21):
            try:
                result = generate_pipeline({"seed": seed, "stage": stage, "stage_type": 0,
                                            "all_achievements": True})
                row = {"stage": stage, "seed": seed,
                       "verification": result["verification"]["status"],
                       "native_rng": result["native"]["level_rng"],
                       "independent_rng": result["independent"]["topology"]["rng_after"],
                       "shop_comparison": result["derived"].get("shop_comparison")}
                row["passed"] = (row["verification"] == "matched"
                                 and row["native_rng"] == row["independent_rng"]
                                 and row["shop_comparison"]["matched"]
                                 and result["derived"]["curses"]["matched"])
            except Exception as error:
                row = {"stage": stage, "seed": seed, "passed": False,
                       "error": f"{type(error).__name__}: {error}"}
            rows.append(row)
            if not row["passed"]:
                print("FAIL", row, flush=True)
            elif seed % 5 == 0 or seed == 1:
                print("OK", stage, seed, row["native_rng"], flush=True)
    output = {"passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows}
    (ROOT / "results" / "special-independent-verification.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"passed={output['passed']}/{len(rows)}")
    return int(output["passed"] != len(rows))


if __name__ == "__main__":
    raise SystemExit(main())
