import type { EngineResult, FloorRoom, GenerationConditions } from "../types/floor"

export const CURSES = [
  ["Darkness", 1], ["Labyrinth", 2], ["Lost", 4], ["Unknown", 8],
  ["Cursed", 16], ["Maze", 32], ["Blind", 64], ["Giant", 128],
] as const

const DEFAULT_PLAYER = {
  character_id: 0, items: {}, trinkets: {}, golden_trinket_counts: {}, active_item_id: 0,
  max_hearts: 6, red_hearts: 6, black_hearts: 0, soul_hearts: 0,
  coins: 5, keys: 0, bombs: 1, trinket_entries: [],
}

export const DEFAULT_CONDITIONS: GenerationConditions = {
  version: "repentance-plus", seed: "B911 99AC", stage: 1, stage_type: 0, floor_code: "1", difficulty: "normal", mode: 0,
  challenge_id: 0, level_curses: 0, game_curses: 0, game_flags: 0,
  players: [structuredClone(DEFAULT_PLAYER)], curse_mode: "auto",
  curse_gate_50: false, curse_gate_6d: false, curse_gate_2fc: 0, curse_roll_block: 0,
  shop_mode: "auto", shop_upgrade_mask: 0, victory_laps: 0, treasure_rooms_skipped: 0, treasure_rooms_visited: 0,
  planetarium_unlocked: true, planetarium_history_blocked: false,
  all_achievements: true, achievements: [], seed_effects: [],
  seen_bosses: [], temporary_bosses: [], pool_seeds: {},
  persistent_mode: 0, unlock_overrides_blocked: false,
  boss_gate_51: false, boss_gate_6e: false, boss_gate_8e: false,
}

export function stageName(stage: number, stageType: number): string {
  const names: Record<number, Record<number, string>> = {
    1: { 0: "Basement I", 1: "Cellar I", 2: "Burning Basement I", 4: "Downpour I", 5: "Dross I" },
    2: { 0: "Basement II", 1: "Cellar II", 2: "Burning Basement II", 4: "Downpour II", 5: "Dross II" },
    3: { 0: "Caves I", 1: "Catacombs I", 2: "Flooded Caves I", 4: "Mines I", 5: "Ashpit I" },
    4: { 0: "Caves II", 1: "Catacombs II", 2: "Flooded Caves II", 4: "Mines II", 5: "Ashpit II" },
    5: { 0: "Depths I", 1: "Necropolis I", 2: "Dank Depths I", 4: "Mausoleum I", 5: "Gehenna I" },
    6: { 0: "Depths II", 1: "Necropolis II", 2: "Dank Depths II", 4: "Mausoleum II", 5: "Gehenna II" },
    7: { 0: "Womb I", 1: "Utero I", 2: "Scarred Womb I", 4: "Corpse I" },
    8: { 0: "Womb II", 1: "Utero II", 2: "Scarred Womb II", 4: "Corpse II" },
    9: { 0: "Blue Womb" }, 10: { 0: "Sheol", 1: "Cathedral" },
    11: { 0: "Dark Room", 1: "Chest" }, 12: { 0: "The Void" }, 13: { 0: "Home" },
  }
  return names[stage]?.[stageType] ?? `内部楼层 ${stage} / 类型 ${stageType}`
}

export const KIND_LABELS: Record<string, string> = {
  normal: "普通", start: "出生", boss: "Boss", shop: "商店", treasure: "宝箱",
  curse: "咒诅", secret: "隐藏", super_secret: "超隐", ultra_secret: "究极隐藏",
  miniboss: "小 Boss", arcade: "街机", library: "图书馆", sacrifice: "献祭",
  challenge: "挑战", planetarium: "星象", dice: "骰子", bedroom: "卧室",
  quest_path: "任务路径", white_fire: "白火",
}

export function hex(value?: number, width = 8): string {
  return value === undefined ? "—" : `0x${(value >>> 0).toString(16).toUpperCase().padStart(width, "0")}`
}

export function attemptRooms(result: EngineResult, selected: number): FloorRoom[] {
  if (selected < 0 || selected >= result.attempts.length - 1) return result.topology.rooms
  const attempt = result.attempts[selected]
  return Array.isArray(attempt) ? attempt : attempt.rooms
}

export function firstDifference(native: EngineResult, independent: EngineResult) {
  const compare = (left?: FloorRoom, right?: FloorRoom) => !left || !right || [
    left.grid_index, left.shape, left.direction, left.parent_x, left.parent_y,
    left.distance, left.dead_end, left.required_doors, left.config?.stage,
    left.config?.type, left.config?.variant, left.config?.subtype, left.config?.doors,
  ].some((value, index) => value !== [
    right?.grid_index, right?.shape, right?.direction, right?.parent_x, right?.parent_y,
    right?.distance, right?.dead_end, right?.required_doors, right?.config?.stage,
    right?.config?.type, right?.config?.variant, right?.config?.subtype, right?.config?.doors,
  ][index])
  const groups = [
    [native.topology.rooms, independent.topology.rooms],
    [native.descriptor_rooms || native.rooms, independent.descriptor_rooms || independent.rooms],
  ]
  for (const [a, b] of groups) {
    for (let index = 0; index < Math.max(a.length, b.length); index++) {
      if (compare(a[index], b[index])) return { index, native: a[index], independent: b[index] }
    }
  }
  return null
}

export function parseIdCounts(text: string): Record<number, number> {
  const result: Record<number, number> = {}
  for (const token of text.split(/[,，\s]+/).filter(Boolean)) {
    const [id, count = "1"] = token.split(":")
    const numericId = Number(id)
    const numericCount = Number(count)
    if (!Number.isInteger(numericId) || numericId < 0 || !Number.isInteger(numericCount) || numericCount < 0) {
      throw new Error(`无效的 ID:数量 项「${token}」`)
    }
    result[numericId] = numericCount
  }
  return result
}

export function downloadJson(value: unknown, filename: string) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }))
  const anchor = document.createElement("a")
  anchor.href = url; anchor.download = filename; anchor.click()
  URL.revokeObjectURL(url)
}
