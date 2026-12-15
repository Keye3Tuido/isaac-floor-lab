"""Run, stage and boss-pool seeds reconstructed from the current local binary.

Relevant routines: 0x00a03ae0 (decode), 0x00a03cb0 (stage seeds),
0x00422600 (boss-pool seeds), and 0x0074c3f0/0x007487d0 (level RNG).
The shift triples are read from the executable, not borrowed from another game version.
"""
from __future__ import annotations

try:
    from .topology import XorShift
except ImportError:
    from topology import XorShift

ALPHABET = "ABCDEFGHJKLMNPQRSTWXYZ01234V6789"
STAGE_SHIFTS = (3, 23, 25)   # 0xb3ffd4 at 0x00a03cd4
BOSS_SHIFTS = (3, 13, 7)     # 0xb3ffc8 at 0x00422613
BOSS_POOL_SHIFTS = (2, 21, 9)  # 0xb3ff5c at 0x0042266c


def string_to_seed(text: str) -> int:
    """Decode an eight-character game seed, optionally in its spaced display form."""
    compact = text.replace(" ", "")
    if len(compact) != 8:
        raise ValueError("a game seed has eight characters")
    try:
        values = [ALPHABET.index(char) for char in compact]
    except ValueError as error:
        raise ValueError(f"invalid game-seed character: {error}") from error
    value = 0
    for digit in values[:6]:
        value = (value << 5) | digit
    value = ((value << 2) | (values[6] >> 3)) ^ 0x0FEF7FFD
    checksum = ((values[6] << 5) | values[7]) & 0xFF
    stream = value
    actual = 0
    while stream:
        actual = (actual + (stream & 0xFF)) & 0xFF
        stream >>= 5
        actual = ((actual << 1) | (actual >> 7)) & 0xFF
    if actual != checksum:
        raise ValueError("game-seed checksum mismatch")
    return value & 0xFFFFFFFF


def _checksum(value: int) -> int:
    actual = 0
    while value:
        actual = (actual + (value & 0xFF)) & 0xFF
        value >>= 5
        actual = ((actual << 1) | (actual >> 7)) & 0xFF
    return actual


def seed_to_string(seed: int, spaced: bool = True) -> str:
    """Inverse of 0x00a039e0's checksum-aware 32-bit encoding."""
    value = seed & 0xFFFFFFFF
    raw = value ^ 0x0FEF7FFD
    # 0x00a03a32..0x00a03a76: the six data digits use bit 27 downward,
    # with the sixth digit starting at bit 2 rather than at bit 0.
    digits = [(raw >> shift) & 0x1F for shift in (27, 22, 17, 12, 7, 2)]
    top = raw & 3
    check = _checksum(value)
    sixth = ((check >> 5) & 7) | (top << 3)
    seventh = check & 0x1F
    chars = "".join(ALPHABET[digit] for digit in digits)
    chars += ALPHABET[sixth] + ALPHABET[seventh]
    return chars[:4] + " " + chars[4:] if spaced else chars


def stage_seeds(run_seed: int) -> list[int]:
    """Fourteen stage seeds followed by the separate player-init seed."""
    rng = XorShift(run_seed, STAGE_SHIFTS)
    return [rng.next() for _ in range(15)]


def stage_seed(run_seed: int, stage: int, stage_type: int = 0) -> int:
    # 0x0073fc00 clamps the input to [0, 13] and reads the array directly.
    # Stage 0 is the null-stage slot; Basement I therefore uses StageSeed[1].
    index = stage + (1 if stage_type in (4, 5) else 0)
    index = min(13, max(0, index))
    return stage_seeds(run_seed)[index]


def boss_pool_seed(run_seed: int, room_config_stage: int) -> int:
    """Initial state of one of the 37 persistent boss-pool RNGs."""
    if not 0 <= room_config_stage < 37:
        raise ValueError("boss-pool index outside the binary's 37-entry table")
    rng = XorShift(run_seed, BOSS_SHIFTS)
    for _ in range(room_config_stage + 1):
        seed = rng.next()
    return seed


def boss_pool_rng(run_seed: int, room_config_stage: int) -> XorShift:
    return XorShift(boss_pool_seed(run_seed, room_config_stage), BOSS_POOL_SHIFTS)
