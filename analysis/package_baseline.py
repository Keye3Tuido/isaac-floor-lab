"""Package source, local disassembly evidence and observed results without game assets."""
from pathlib import Path
import hashlib
import json
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    exe = ROOT / "binary" / "isaac-ng.exe"
    binary = exe.read_bytes()
    version = re.search(rb"Binding of Isaac: Repentance\+ v1\.9\.7\.20\.J514", binary).group().decode()
    manifest = {
        "scope": "Current reverse-engineering baseline; not a complete floor-generator reproduction",
        "binary": {"version_string": version, "size": len(binary), "sha256": hashlib.sha256(binary).hexdigest().upper()},
        "independent_simulation": {
            "all_43_layers_N1": 215000,
            "stage1_seven_item_combinations_normal": 223405,
            "stage1_seven_item_combinations_XL": 35000,
            "total": 473405,
        },
        "not_fully_covered": [
            "Independent execution verification of the room-config weighted selector",
            "Complete special encounters, unlock, seen and run-persistent boss state",
            "Red-room expansion and all branch-route conversions",
            "All Void special rules, Blue Womb, Home, Greed, Challenge and Daily generators",
            "Seed-paired whole-map comparison against a running game",
            "Definition of the non-exclusive Door_* columns in the reference workbook",
        ],
    }
    (ROOT / "results" / "baseline_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    paths = set((ROOT / "simulator").glob("*.py"))
    paths.update((ROOT / "analysis").glob("*.txt"))
    paths.remove(ROOT / "analysis" / "bds_parsed.txt")
    for name in ("disasm.py", "pe_inspect.py", "xrefs.py", "call_xrefs.py", "emulate_topology.py",
                 "verify_binary_topology.py", "verify_binary_boss.py", "verify_boss_pools.py",
                 "direction_stats.py", "compare_bds.py", "summarize_results.py"):
        paths.add(ROOT / "analysis" / name)
    for pattern in ("binary_diff_m5_200.json", "binary_diff_m6_200.json", "binary_diff_xl_50.json",
                    "binary_diff_void_50.json", "binary_boss_diff_m6_30.json", "binary_boss_diff_xl_15.json",
                    "binary_boss_pool_diff.json",
                    "n_stage1_31915*", "xl_stage1_5000*", "all_layers_n1_5000_fixed*",
                    "example_floor.json", "baseline_manifest.json"):
        paths.update((ROOT / "results").glob(pattern))
    paths.update((ROOT / "reference" / name for name in ("bds_current.html", "bds_repplus_counts.json")))
    paths.add(ROOT / "requirements-reverse.txt")
    output = ROOT / "isaac_floor_reverse_baseline.zip"
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted(paths):
            relative = path.relative_to(ROOT)
            assert path.suffix.lower() not in {".exe", ".dll", ".stb", ".a", ".pdb"}
            assert not str(relative).startswith("binary/")
            archive.write(path, relative)
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        count = len(archive.infolist())
    print(f"{output.name}: {count} files, {output.stat().st_size} bytes; integrity PASS; no game assets")


if __name__ == "__main__":
    main()
