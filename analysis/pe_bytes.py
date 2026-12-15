"""Read exact bytes from the analyzed PE at a virtual address."""
from pathlib import Path
import argparse
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "pylibs"))
import pefile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("address", type=lambda value: int(value, 0))
    parser.add_argument("size", type=lambda value: int(value, 0))
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT / "simulator"))
    from config import native_exe
    pe = pefile.PE(str(native_exe()), fast_load=True)
    data = pe.get_data(args.address - pe.OPTIONAL_HEADER.ImageBase, args.size)
    print("hex:", data.hex(" "))
    for offset in range(0, len(data) - 3, 4):
        value, = struct.unpack_from("<I", data, offset)
        signed, = struct.unpack_from("<i", data, offset)
        print(f"{args.address + offset:#010x}: u32={value} i32={signed} hex={value:#010x}")


if __name__ == "__main__":
    main()
