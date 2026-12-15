from seeds import (
    BOSS_POOL_SHIFTS, BOSS_SHIFTS, STAGE_SHIFTS,
    boss_pool_seed, seed_to_string, stage_seed, stage_seeds, string_to_seed,
)


def main():
    # Independently observed from 0x00a03cb0 and 0x00422600 in this binary.
    assert STAGE_SHIFTS == (3, 23, 25)
    assert BOSS_SHIFTS == (3, 13, 7)
    assert BOSS_POOL_SHIFTS == (2, 21, 9)
    assert stage_seeds(1)[:3] == [8388609, 1048577, 9568257]
    assert stage_seed(1, 1) == 1048577  # StageSeed[1], not StageSeed[0]
    assert stage_seed(1, 2) == 9568257
    assert boss_pool_seed(1, 1) == 0x4801641
    for value in (1, 2, 0x12345678, 0xFFFFFFFF, 0x0FEF7FFD):
        assert string_to_seed(seed_to_string(value)) == value
    for value in range(1, 1001):
        assert string_to_seed(seed_to_string(value)) == value
    print("seed codec, stage indices and boss-pool derivation: PASS")


if __name__ == "__main__":
    main()
