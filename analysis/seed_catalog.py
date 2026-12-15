"""Candidate Easter-egg names verified one by one through original x86 parsing."""
from seed_effects import SeedEffectRuntime
from config import binary_version, native_exe
from catalog import load_catalog

# These are lookup candidates, not the algorithm. Original parsing decides acceptance.
CANDIDATES = [
    ("SL0W4ME2", 1, "Movement tempo"), ("HARTBEAT", 2, "Health tempo"),
    ("CAM0K1DD", 3, "Camouflage player"), ("CAM0F0ES", 4, "Camouflage enemies"),
    ("CAM0DR0P", 5, "Camouflage pickups"), ("WH0AWHAT", 6, "Camouflage everything"),
    ("FARTSNDS", 7, "Farty sounds"), ("B00BT00B", 8, "Cathode rays"),
    ("DYSLEX1A", 9, "Dyslexia"), ("KEEPTRAK", 10, "No HUD"),
    ("KEEPAWAY", 11, "Tricky pickups"), ("DRAWKCAB", 12, "Reversed controls"),
    ("CHAMP10N", 13, "Champion enemies"), ("1MN0B0DY", 14, "Invisible player"),
    ("BL1NDEYE", 15, "Invisible enemies"), ("BASEMENT", 16, "Infinite basements"),
    ("C0CKFGHT", 17, "Charmed enemies"), ("C0NFETT1", 18, "Confused enemies"),
    ("FEARM1NT", 19, "Scared enemies"), ("FRA1DN0T", 20, "Skittish enemies"),
    ("CLSTRPH0", 21, "Asocial enemies"), ("BL0000DY", 23, "Extra gore"),
    ("BRWNSNKE", 24, "Poopy trail"), ("PAC1F1SM", 25, "Pacifism"),
    ("D0NTST0P", 26, "Don't stop moving"), ("THEGH0ST", 27, "Damage on a timer"),
    ("30M1N1TS", 28, "30 minute limit"), ("MED1C1NE", 29, "Mystery pills"),
    ("FACED0WN", 30, "Mystery cards"), ("C0MEBACK", 32, "Enemies respawn"),
    ("FREE2PAY", 33, "F2P version"), ("T0PHEAVY", 35, "Big head mode"),
    ("T1NYD0ME", 36, "Tiny head mode"), ("PTCHBLCK", 37, "Black body"),
    ("TEARGL0W", 38, "Glowing tears"), ("ANDANTE", 41, "Downtempo"),
    ("LARGHET0", 42, "Downtempo--"), ("ALLEGR0", 43, "Uptempo"),
    ("PREST0", 44, "Uptempo++"), ("THEBLANK", 46, "The blank"),
    ("HARDHARD", 47, "Full heart damage"), ("BRTLB0NS", 48, "Twelve heart damage"),
    ("1CESKATE", 52, "Ice physics"), ("KAPPA", 53, "Grayscale"),
    ("H0H0H0H0", 54, "Christmas"), ("K1DSM0DE", 55, "Kids co-op mode"),
    ("DARKNESS", 56, "Permanent darkness"), ("LABYRNTH", 57, "Permanent labyrinth"),
    ("L0ST", 58, "Permanent lost"), ("VNKN0WN", 59, "Permanent unknown"),
    ("MAZE", 60, "Permanent maze"), ("BL1ND", 61, "Permanent blind"),
    ("CVRS ED", 62, "Permanent cursed"), ("N1TEL1TE", 63, "Darkness immunity"),
    ("THREAD", 64, "Labyrinth immunity"), ("F0VND", 65, "Lost immunity"),
    ("N0W1KN0W", 66, "Unknown immunity"), ("PATHF1ND", 67, "Maze immunity"),
    ("BRA1LLE", 68, "Blind immunity"), ("BLCKCNDL", 70, "Total curse immunity"),
    ("N0RETVRN", 71, "Point of no return"), ("G0NES00N", 72, "Pickups time out"),
    ("ALM1GHTY", 73, "Dog mode"), ("BRAVERY", 74, "Bravery"),
    ("C0WRD1CE", 75, "Cowardice"), ("AX1SALGN", 76, "Axis aligned controls"),
    ("SVPERH0T", 77, "SuperHot"), ("M0DESEVN", 78, "Retro vision"),
    ("GFVELLLL", 79, "G Fuel"), ("V1CEBSMT", 80, "Crime mode"),
]


def seed_catalog(selected=()):
    runtime = SeedEffectRuntime()
    effects = []
    for code, expected, description in CANDIDATES:
        display = code if " " in code or len(code) <= 4 else code[:4] + " " + code[4:]
        actual = runtime.parse(display)
        if actual != expected:
            raise ValueError(f"原生彩蛋目录不一致：{display} expected={expected}, native={actual}")
        effects.append({"code": display, "id": expected, "name": description, "implemented": True})
    known = {entry["id"] for entry in effects}
    for ident, node in load_catalog().get("seed_effects", {}).items():
        if int(ident) not in known:
            effects.append({"code": f"SEED_{ident}", "id": int(ident), "name": "未实现占位", "implemented": False})
    effects.sort(key=lambda entry: entry["id"])
    selected = list(dict.fromkeys(selected))
    implemented = {entry["id"] for entry in effects if entry["implemented"]}
    accepted = []
    selected_valid = True
    for ident in selected:
        if ident not in implemented or not runtime.can_add(accepted, ident):
            selected_valid = False
        accepted.append(ident)
    # CanAddSeedEffect also rejects a duplicate of an existing element. That is
    # not a conflict in the already-selected set; expose existing items as
    # removable and test only genuinely new candidates against the native set.
    allowed = {str(candidate): candidate in selected or runtime.can_add(selected, candidate)
               for candidate in range(1, 81)}
    banned = [(first, second) for first in selected for second in selected if first < second and runtime.banned(first, second)]
    return {"effects": effects, "selected": selected, "allowed": allowed,
            "banned_pairs": banned, "selected_valid": selected_valid and not banned,
            "native": {"version": binary_version(native_exe()), "functions": {"parse": "0xA02190", "banned": "0xA01EF0", "can_add": "0xA02020"}},
            "candidate_source": "https://bindingofisaacrebirth.wiki.gg/wiki/Seeds"}
