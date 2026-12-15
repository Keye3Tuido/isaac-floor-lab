"""Inspect configuration seeds inside one captured quest-predecessor attempt."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    seed = int(sys.argv[1], 0) if len(sys.argv) > 1 else 3
    attempt = int(sys.argv[2], 0) if len(sys.argv) > 2 else 20
    data = json.loads((ROOT / "results" / f"quest-acceptance-{seed}.json").read_text(encoding="utf-8"))
    native = data.get("native_all_events", data["native_events"])
    native_returns = [index for index, event in enumerate(native)
                      if event["name"] == "PlaceSpecialRooms" and event["phase"] == "return"]
    begin = native_returns[attempt - 2] + 1 if attempt > 1 else 0
    end = native_returns[attempt - 1] + 1
    native_attempt = native[begin:end]
    independent = data["independent_events"]
    independent_returns = [index for index, event in enumerate(independent) if event["name"] == "post_topology_result"]
    begin = independent_returns[attempt - 2] + 1 if attempt > 1 else 0
    end = independent_returns[attempt - 1] + 1
    independent_attempt = independent[begin:end]
    output = {"seed": seed, "attempt": attempt,
              "native": [{key: event.get(key) for key in
                          ("sequence", "phase", "name", "args", "result", "room", "required_doors", "subtype")}
                         for event in native_attempt],
              "independent": independent_attempt}
    (ROOT / "results" / f"quest-acceptance-{seed}-attempt-{attempt}.json").write_text(json.dumps(output, indent=2), encoding="utf-8")
    summary = {"native": [{"name": event["name"], "seed": (event.get("args") or [None])[0],
                           "result": event.get("result"), "room": event.get("room")}
                          for event in output["native"] if "Config" in event["name"] or event["name"] == "SelectBoss"],
               "independent": [{"name": event["name"], "seed": event.get("seed"),
                                "type": event.get("type"), "config": event.get("config")}
                               for event in independent_attempt if event["name"] == "select_room_config"]}
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
