"""Local-only game resource configuration; proprietary files are never required in git."""
from pathlib import Path
import json
import os
import re

ROOT = Path(__file__).resolve().parents[1]


def local_config():
    path = ROOT / ".local" / "config.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def resources_dir():
    value = os.environ.get("ISAAC_RESOURCES_DIR") or local_config().get("resources")
    if value:
        root = Path(value).expanduser().resolve()
    else:
        root = ROOT / "binary" / "resources" / "resources"
    if not (root / "rooms").is_dir() or not (root / "bosspools.xml").is_file():
        raise FileNotFoundError(
            f"缺少房间库：{root}。请运行 python scripts/configure_local.py "
            "--resources <游戏resources目录> --exe <isaac-ng.exe路径>；仓库不包含游戏资源。")
    return root


def native_exe():
    value = os.environ.get("ISAAC_NG_EXE") or local_config().get("exe")
    path = Path(value).expanduser().resolve() if value else ROOT / "binary" / "isaac-ng.exe"
    if not path.is_file():
        raise FileNotFoundError("未配置原生验证所需 isaac-ng.exe；独立生成不受影响，但不会显示验证通过。")
    return path


def binary_version(path):
    data = path.read_bytes()
    match = re.search(rb"Binding of Isaac: (Repentance\+|Repentance) v([0-9A-Za-z.]+)", data)
    if not match:
        raise ValueError("无法识别游戏版本；不会把未知 PE 当成已支持的 Repentance+。")
    return f"{match.group(1).decode()} v{match.group(2).decode()}"
