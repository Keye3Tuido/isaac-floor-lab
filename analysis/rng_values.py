"""Show exact xorshift values for a traced native state."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from topology import XorShift

parser = argparse.ArgumentParser()
parser.add_argument("seed", type=lambda value: int(value, 0))
parser.add_argument("--shifts", default="5,9,7")
parser.add_argument("--count", type=int, default=2)
parser.add_argument("--modulus", type=int, default=5)
args = parser.parse_args()
rng = XorShift(args.seed, tuple(int(value, 0) for value in args.shifts.split(",")))
for index in range(args.count):
    value = rng.next()
    print(index + 1, value, hex(value), "remainder=", value % args.modulus if args.modulus else None)
