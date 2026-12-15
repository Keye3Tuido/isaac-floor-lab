"""Native debug-console stage identifiers, recovered from 0x00694c0b..0x00694d96.

The console consumes an optional a/b/c/d suffix. The type passed to the native
stage initializer is 1/2/4/5 respectively; the un-suffixed form is type 0.
Do not confuse the second type value with the historical internal experiment 3.
"""

SUFFIXES = ("", "a", "b", "c", "d")
TYPES = (0, 1, 2, 4, 5)
# Grammar is recovered from the console parser; these are the corresponding
# game-floor combinations. Other internal type values remain research inputs,
# not user-facing console floor names.
CONSOLE_TYPES = {
    **{stage: TYPES for stage in range(1, 7)},
    7: (0, 1, 2, 4), 8: (0, 1, 2, 4), 9: (0,),
    10: (0, 1), 11: (0, 1), 12: (0,), 13: (0,),
}


def console_stage(stage, stage_type):
    if stage_type not in CONSOLE_TYPES.get(stage, ()):
        return None
    return f"{stage}{SUFFIXES[TYPES.index(stage_type)]}"


def parse_console_stage(value):
    if not isinstance(value, str):
        raise ValueError("楼层编号必须是控制台格式，例如 1、1a、1b、1c 或 1d")
    text = value.strip().lower()
    if text.startswith("stage "):
        text = text[6:].strip()
    if not text or any(character.isspace() for character in text):
        raise ValueError(f"无效控制台楼层编号：{value!r}")
    suffix = text[-1:]
    if suffix in "abcd":
        text, suffix = text[:-1], suffix
    else:
        suffix = ""
    if not text.isdecimal():
        raise ValueError(f"无效控制台楼层编号：{value!r}。应使用 1–13，可加 a、b、c 或 d")
    stage = int(text)
    if not 1 <= stage <= 13:
        raise ValueError(f"控制台楼层必须位于 1–13：{value!r}")
    stage_type = TYPES[SUFFIXES.index(suffix)]
    if console_stage(stage, stage_type) is None:
        raise ValueError(f"控制台编号 {value!r} 没有对应的游戏楼层；请检查该层是否支持此后缀")
    return stage, stage_type
