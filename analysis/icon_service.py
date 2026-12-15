"""Write a local original icon to stdout; never downloads or fabricates one."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
sys.path.insert(0, str(ROOT / "simulator"))
from catalog import icon_path
from boss_history import boss_icon_path


def main():
    if len(sys.argv) != 3:
        raise SystemExit(2)
    path = boss_icon_path(sys.argv[2]) if sys.argv[1] == "bosses" else icon_path(sys.argv[1], sys.argv[2])
    if path is None:
        raise SystemExit(3)
    sys.stdout.buffer.write(path.read_bytes())


if __name__ == "__main__":
    main()
