export type Engine = "native" | "independent"

export interface RoomConfig {
  stage: number; index: number; type: number; variant: number; subtype: number; shape: number; doors: number; name?: string
}
export interface FloorRoom {
  index: number; x: number; y: number; grid_index: number; shape: number; direction: number
  parent_x: number; parent_y: number; distance: number; dead_end: boolean; invisible: boolean
  required_doors: number
  kind?: string; name?: string; flags?: number; quest_copy?: boolean; why?: string | null; config?: RoomConfig | null
}
export interface FloorCell { x: number; y: number; room: number }
export interface Topology { rooms: FloorRoom[]; cells: FloorCell[]; rng_after?: number }
export interface FloorEvent {
  sequence: number; phase?: "enter" | "return" | "probe"; name: string; address?: number; site?: number
  return_address?: number; ecx?: number; esp?: number; args?: number[]; result?: number
  parent_sequence?: number; room?: Record<string, unknown> | null; topology?: Topology
  [key: string]: unknown
}
export interface RngEvent { stream: string; address?: number; site?: number; before: number; after: number; event_index: number; call?: number }
export interface Substitution { name: string; address: number; query: unknown; result: unknown }
export interface EngineResult {
  engine: Engine; coverage: string; input?: { mode?: number; [key: string]: unknown }; generator_entry?: number
  run_seed?: number; seed_text?: string; stage_seed?: number; room_count: number; level_rng?: number
  level_curses?: number; shop_upgrade_mask?: number; shop_trace?: ShopTrace | null
  topology: Topology; rooms: FloorRoom[]; descriptor_rooms?: FloorRoom[]; attempts: Topology[] | FloorRoom[][]
  events: FloorEvent[]; rng_events: RngEvent[]; substitutions: Substitution[]
  binary?: { version: string; sha256: string }; error?: string
}
export interface ShopTrace { mask: number; a: number; b: number; coop: number; hard: boolean; base_level: number; rare_roll: number; selected_level: number }
export interface Verification {
  generation: string; native_role: string; status: "matched" | "mismatch" | "unavailable" | "error"; reason?: string
  comparison?: { match: boolean; descriptor_diff?: unknown; topology_diff?: unknown; attempt_diff?: unknown }
}
export interface DerivedState {
  seed_text: string; stage_seed: number; floor_name: string; curse_mode: string; curse_mask: number
  devil_deal_count: number; networked_run: boolean; daily_challenge_id: number
  curse_trace: { step: string; value?: number | number[]; remainder?: number; slot?: number }[]
  shop: { mask: number; coop: number; a: number; b: number }
  curses?: { independent: number; native: number; matched: boolean }
  miniboss_history?: { independent: number; native: number; matched: boolean }
  miniboss_input: number
  miniboss_history_input?: { independent: number; native: number; matched: boolean }
  miniboss_replay?: {
    mode: string; route: string[]; input_mask: number; seen_minibosses: number[]; assumption: string
    floors: { stage: number; stage_type: number; code: string; input_mask: number; output_mask: number; added_mask: number; subtypes: number[]; names: string[] }[]
  }
  shop_comparison?: { independent: ShopTrace | null; native_subtypes: number[]; native_upgrade_mask?: number; mask_matched?: boolean; matched: boolean }
}
export interface GenerationResponse {
  independent: EngineResult; native: EngineResult | null; verification: Verification; derived: DerivedState
  run_seed: number; seed_text: string; stage_seed: number; floor_name: string
  conditions: GenerationConditions & { mode: number }
}
export interface PlayerCondition {
  character_id: number; items: Record<number, number>; innate_items?: Record<number, number>; trinkets: Record<number, number>
  golden_trinket_counts: Record<number, number>; active_item_id: number
  held_golden_trinket_counts?: Record<number, number>; swallowed_trinkets?: Record<number, number>; trinket_history?: Record<number, number>; golden_trinket_history?: Record<number, number>
  max_hearts: number; red_hearts: number; black_hearts: number; soul_hearts: number
  coins: number; keys: number; bombs: number
  base_trinket_slots?: number[]; trinket_slots?: number[]
  trinket_entries?: { id: number; normal: number; golden: number; swallowed: boolean }[]
}
export interface GenerationConditions {
  version: string; seed: string; stage: number; stage_type: number; floor_code?: string; difficulty: string; mode: number
  challenge_id: number; level_curses: number; game_curses: number; game_flags: number
  players: PlayerCondition[]; curse_mode: string; curse_gate_50?: boolean; curse_gate_6d?: boolean
  curse_gate_2fc?: number; curse_roll_block?: number; shop_mode: string; shop_upgrade_mask: number
  victory_laps: number; treasure_rooms_skipped: number; treasure_rooms_visited: number
  planetarium_unlocked?: boolean; strange_door_unlocked?: boolean; forgotten_unlocked?: boolean; planetarium_history_blocked: boolean; book_picked_up: boolean
  all_achievements: boolean; achievements: number[]; seed_effects: number[]
  seen_bosses: number[]; temporary_bosses: number[]; seen_minibosses: number[]; pool_seeds?: Record<number, number>
  miniboss_history_mode: string; history_route?: string[]
  persistent_mode?: number; unlock_overrides_blocked?: boolean
  boss_gate_51?: boolean; boss_gate_6e?: boolean; boss_gate_8e?: boolean
  boss_history?: Record<string, number[]>; networked_run: boolean; daily_challenge_id: number; quest_path: boolean
  [key: string]: unknown
}
export interface CatalogEntry {
  id: number; name: string; icon?: string; gfx?: string; portrait?: string; kind?: string; standard?: boolean
  starting_items?: number[]; starting_trinkets?: number[]
  affects_generation?: boolean; generation_effect?: string; relevance_message?: string
  affects_active_generation?: boolean; selection?: string
  initial?: { max_hearts: number; red_hearts: number; soul_hearts: number; black_hearts: number; coins: number; keys: number; bombs: number; active_item_id: number }
  initial_player?: PlayerCondition
}
export interface CatalogData {
  collectibles: Record<string, CatalogEntry>; trinkets: Record<string, CatalogEntry>
  players: Record<string, CatalogEntry>; achievements: Record<string, CatalogEntry>
  challenges: Record<string, CatalogEntry>; floors: { key: string; stage: number; stage_type: number; name: string; code?: string | null; console: boolean }[]
}
export interface SeedEffect { id: number; code: string; name: string; implemented: boolean }
export interface SeedEffectResponse {
  effects: SeedEffect[]; selected: number[]; allowed: Record<string, boolean>
  banned_pairs: number[][]; selected_valid: boolean
  native: { version: string; functions: Record<string, string> }
}
export interface BossCandidate { id: number; name: string; icon?: string; entity: number; variant: number }
export interface BossFloor {
  stage: number; stage_type: number; code: string; candidates: BossCandidate[]
  selected: number[]; default_selected: number[]; manual: boolean; double_trouble_requires_selection: boolean
}
export interface BossHistoryResponse {
  floors: BossFloor[]; seen_bosses: number[]
  default_history: Record<string, number[]>; history: Record<string, number[]>
  assumption: string; missing_icons: number[]
}
