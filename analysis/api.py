"""Small JSON CLI for catalog, derived conditions and native seed checks."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from catalog import load_catalog
from validation import floors, validate
from derived import derive_conditions
from seed_catalog import seed_catalog
from seed_effects import SeedEffectRuntime
from boss_history import build_boss_history


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("catalog", "validate", "derive", "seed-effects", "parse-seed", "boss-history"))
    args = parser.parse_args()
    try:
        if args.action == "catalog":
            result = {**load_catalog(), "floors": floors()}
        elif args.action == "seed-effects":
            request = json.load(sys.stdin)
            result = seed_catalog(request.get("selected", []))
        elif args.action == "parse-seed":
            request = json.load(sys.stdin)
            runtime = SeedEffectRuntime()
            code = request.get("code", "").strip().upper()
            effect = runtime.parse(code)
            normalized = code if " " in code or len(code) <= 4 else code[:4] + " " + code[4:]
            if not effect and normalized != code:
                effect = runtime.parse(normalized)
            result = {"code": normalized, "effect": effect}
        elif args.action == "boss-history":
            request = validate(json.load(sys.stdin))
            result = build_boss_history(request)
        else:
            request = json.load(sys.stdin)
            result = validate(request) if args.action == "validate" else derive_conditions(request)
        json.dump(result, sys.stdout)
    except Exception as error:
        json.dump({"error": str(error), "type": type(error).__name__}, sys.stdout)
        sys.exit(2)


if __name__ == "__main__":
    main()
