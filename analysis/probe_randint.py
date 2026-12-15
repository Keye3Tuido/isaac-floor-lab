"""Call the native bounded integer RNG with an exact input state."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from emulate_topology import Runtime
from unicorn.x86_const import UC_X86_REG_EAX


def main():
    seed = int(sys.argv[1], 0) if len(sys.argv) > 1 else 536586542
    bound = int(sys.argv[2], 0) if len(sys.argv) > 2 else 6
    runtime = Runtime()
    rng = runtime.alloc(0x10)
    for offset, value in ((0, seed), (4, 5), (8, 9), (12, 7)):
        runtime.write32(rng + offset, value)
    runtime.call(0x7F1480, rng, [bound])
    print({"seed_before": seed, "bound": bound,
           "result": runtime.uc.reg_read(UC_X86_REG_EAX),
           "seed_after": runtime.read32(rng)})


if __name__ == "__main__":
    main()
