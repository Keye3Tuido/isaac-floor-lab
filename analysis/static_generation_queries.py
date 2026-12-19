"""Inventory potential native condition queries in recovered generator functions."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from config import native_exe
from catalog import load_catalog

QUERIES = {
    0x009D6060: "HasCollectible", 0x00778AD0: "PlayerHasCollectible",
    0x007798E0: "PlayerHasTrinket", 0x007799B0: "PlayerHasGoldenTrinket",
    0x004501C0: "AnyPlayerHasTrinket", 0x009D6A60: "GetAnyTrinketCount",
    0x009D6610: "PlayerWithActiveItem", 0x009D6690: "PlayerWithTrinket",
    0x007D42C0: "GetTrinketCount", 0x00423FF0: "GameStateFlag",
}
FUNCTIONS = {
    "WriteLayoutRoom": (0x00740430, 0x5D0),
    "SelectBossConfig": (0x00740A00, 0x2F0),
    "PlaceSpecialRooms": (0x00740CF0, 0x7AE0),
    "GenerateOrdinaryLayout": (0x007487D0, 0x2150),
    "GenerateGreedLayout": (0x0074B010, 0x2A40),
    "GenerateBlueWombAndHelpers": (0x007523E0, 0x3A80),
    "GenerateHome": (0x00755E60, 0x2A30),
    "GenerateChallengeFloor": (0x00758890, 0x1800),
    "SelectBoss": (0x004235D0, 0x400),
}


def main():
    data = native_exe().read_bytes()
    pe = pefile.PE(data=data, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    catalog = load_catalog()
    md = Cs(CS_ARCH_X86, CS_MODE_32)
    rows = []
    for function, (start, size) in FUNCTIONS.items():
        section = next(section for section in pe.sections
                       if base + section.VirtualAddress <= start < base + section.VirtualAddress + section.SizeOfRawData)
        offset = section.PointerToRawData + start - base - section.VirtualAddress
        recent = []
        for insn in md.disasm(data[offset:offset + size], start):
            recent.append(insn)
            if len(recent) > 12:
                del recent[0]
            if insn.mnemonic != "call" or not insn.op_str.startswith("0x"):
                continue
            target = int(insn.op_str, 16)
            kind = QUERIES.get(target)
            if not kind:
                continue
            ident = None
            for previous in reversed(recent[:-1]):
                if previous.mnemonic == "push":
                    try:
                        ident = int(previous.op_str, 0)
                        break
                    except ValueError:
                        break
            rows.append({"function": function, "site": f"0x{insn.address:08X}",
                         "kind": kind, "id": ident})
    for row in rows:
        ident = row["id"]
        group = "achievements" if row["kind"] == "AchievementRead" else "trinkets" if "Trinket" in row["kind"] else "collectibles"
        row["name"] = catalog.get(group, {}).get(str(ident), {}).get("name", "状态位" if row["kind"] == "GameStateFlag" else "未收录")
    (ROOT / "results" / "static_generation_queries.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    unique = {}
    for row in rows:
        unique.setdefault((row["kind"], row["id"], row["name"]), []).append(row["site"])
    for (kind, ident, name), sites in sorted(unique.items(), key=lambda item: (item[0][0], item[0][1] if item[0][1] is not None else -1)):
        print(kind, ident, name, ",".join(sites))


if __name__ == "__main__":
    main()
