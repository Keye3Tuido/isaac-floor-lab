from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
from emulate_floor import FloorRuntime, NativeInput
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_ECX

runtime = FloorRuntime(NativeInput(run_seed=1, all_achievements=True), detailed=False, instruction_limit=5000000)
count = 0


def probe(uc, address, size, user):
    global count
    count += 1
    if count > 15:
        return
    eax = uc.reg_read(UC_X86_REG_EAX)
    ebp = uc.reg_read(UC_X86_REG_EBP)
    print({"iteration": count, "eax": hex(eax), "nil": runtime.uc.mem_read(eax + 0xD, 1)[0],
           "key": runtime.read32(eax + 0x10), "parent": hex(runtime.read32(eax + 8)),
           "left": hex(runtime.read32(eax)), "head": hex(runtime.read32(uc.reg_read(UC_X86_REG_ECX))),
           "return": hex(runtime.read32(ebp + 4))}, flush=True)
    if count == 15:
        raise RuntimeError("bounded node probe")


runtime.uc.hook_add(UC_HOOK_CODE, probe, begin=0x42AB93, end=0x42AB93)
try:
    runtime.generate()
except Exception as error:
    print(type(error).__name__, error, flush=True)
print("seed map pointer", hex(runtime.read32(runtime.game + 0x1BBD8)))
head = runtime.read32(runtime.game + 0x1BBD8)
print("head", hex(head), runtime.uc.mem_read(head, 0x20).hex())
