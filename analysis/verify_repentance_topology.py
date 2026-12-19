"""Differential checks for the independently located Repentance topology table."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_repentance_topology import RepentanceTopologyRuntime, ADDRESSES
from verify_binary_topology import python_result


def main():
    cases = []
    for seed in range(1, 41):
        cases.append((seed, 7, 5, 0x1FFF, False, False))
    for seed in range(1, 11):
        cases.append((seed, 20, 6, 0x1FFF, True, False))
        cases.append((seed, 20, 6, 0x1FFF, False, True))
    for seed in range(1, 6):
        cases.append((seed, 18, 6, 0x1FFF, True, True))
    for seed, shapes in ((1, 0x2), (2, 0x4), (3, 0x6), (0xFFFFFFFF, 0x1FFE)):
        cases.append((seed, 12, 5, shapes, False, False))
    rows = []
    for case in cases:
        seed, target, minimum, shapes, xl, void = case
        name = f"seed-{seed & 0xFFFFFFFF:08X}-target-{target}-shapes-{shapes:#x}-xl-{int(xl)}-void-{int(void)}"
        try:
            native = RepentanceTopologyRuntime().generate(seed, target, minimum, shapes, xl, void)
            independent = python_result(seed, target, minimum, shapes, xl, void)
            passed = (native["rng_after"] == independent["rng_after"]
                      and native["rooms"] == independent["rooms"]
                      and native["dead_ends"] == independent["dead_ends"])
            row = {"name": name, "passed": passed, "rooms": len(native["rooms"]),
                   "rng_after": native["rng_after"]}
            if not passed:
                row["native"] = native
                row["independent"] = independent
        except Exception as error:
            row = {"name": name, "passed": False, "error": f"{type(error).__name__}: {error}"}
        rows.append(row)
        print("OK" if row["passed"] else "FAIL", name, row.get("rooms", row.get("error")), flush=True)
    report = {
        "binary": "Repentance v1.7.9b.J835",
        "addresses": {name: f"0x{value:08X}" for name, value in ADDRESSES.items()},
        "passed": sum(row["passed"] for row in rows), "total": len(rows), "cases": rows,
    }
    (ROOT / "results" / "repentance_topology_verification.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    print(f"passed={report['passed']}/{report['total']}")
    return int(report["passed"] != report["total"])


if __name__ == "__main__":
    raise SystemExit(main())
