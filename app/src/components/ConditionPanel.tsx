import { useEffect, useMemo, useState } from "react"
import { Check, Copy, Play, Plus, RotateCcw, Search, Trash2 } from "lucide-react"
import type { CatalogData, DerivedState, GenerationConditions, PlayerCondition, SeedEffectResponse, Verification } from "../types/floor"
import { CURSES, DEFAULT_CONDITIONS, hex } from "../lib/floor"
import { GameIcon, ResourceIcon, useCatalog } from "../lib/catalog"

interface Props {
  conditions: GenerationConditions
  setConditions: (conditions: GenerationConditions) => void
  onGenerate: () => void
  loading: boolean
  error: string
  derived?: DerivedState | null
  verification?: Verification | null
}

const numberValue = (value: string) => value === "" ? 0 : Number(value)

function ItemEditor({ catalog, player, kind, onChange }: { catalog: CatalogData; player: PlayerCondition; kind: "items" | "trinkets"; onChange: (player: PlayerCondition) => void }) {
  const isTrinket = kind === "trinkets"
  const group = isTrinket ? "trinkets" : "collectibles"
  const [id, setId] = useState("")
  const [count, setCount] = useState(1)
  const [golden, setGolden] = useState(0)
  const [swallowed, setSwallowed] = useState(false)
  const [query, setQuery] = useState("")
  const entry = catalog[group][id]
  const suggestions = Object.values(catalog[group]).filter(item => !query || `${item.id} ${item.name}`.toLowerCase().includes(query.toLowerCase())).slice(0, 12)
  const validCount = isTrinket ? count >= 0 && golden >= 0 && count + golden > 0 : count >= 1
  const add = () => {
    if (!entry || !validCount) return
    if (isTrinket) {
      const entries = [...(player.trinket_entries || []), { id: entry.id, normal: count, golden, swallowed }]
      onChange({ ...player, trinket_entries: entries })
    } else {
      onChange({ ...player, items: { ...player.items, [entry.id]: (player.items[entry.id] || 0) + count } })
    }
    setId(""); setQuery(""); setCount(1); setGolden(0); setSwallowed(false)
  }
  const addHistory = () => {
    if (!entry || !isTrinket || count + golden <= 0 || golden > count) return
    onChange({
      ...player,
      trinket_history: { ...(player.trinket_history || {}), [entry.id]: (player.trinket_history?.[entry.id] || 0) + count },
      golden_trinket_history: { ...(player.golden_trinket_history || {}), [entry.id]: (player.golden_trinket_history?.[entry.id] || 0) + golden },
    })
    setId(""); setQuery(""); setCount(1); setGolden(0); setSwallowed(false)
  }
  return <div className="inventory-editor">
    <div className="lookup-row">
      <GameIcon src={entry?.icon} name={entry?.name || "未选择"} size={28} />
      <div className="lookup-fields">
        <label>{isTrinket ? "饰品 ID / 名称" : "道具 ID / 名称"}<input value={id || query} onChange={event => {
          const value = event.target.value
          if (/^\d+$/.test(value)) { setId(value); setQuery(value) } else { setId(""); setQuery(value) }
        }} placeholder="输入 ID 或名称检索" /></label>
        {id && <span className={`lookup-result ${entry ? "valid" : "invalid"}`}>{entry ? `${entry.id} · ${entry.name}` : "当前版本不存在此 ID"}</span>}
        {!id && query && <div className="suggestions">{suggestions.map(item => <button type="button" key={item.id} onClick={() => { setId(String(item.id)); setQuery(String(item.id)) }}>
          <GameIcon src={item.icon} name={item.name} size={20} /><span>{item.id} · {item.name}</span>
        </button>)}</div>}
      </div>
    </div>
    <div className="item-count-row">
      <label>普通数量<input type="number" min={isTrinket ? 0 : 1} max="99" value={count} onChange={event => setCount(numberValue(event.target.value))} /></label>
      {isTrinket && <label>金色数量<input type="number" min="0" max="99" value={golden} onChange={event => setGolden(numberValue(event.target.value))} /></label>}
      <button type="button" className="icon-button" onClick={add} disabled={!entry || !validCount} title={`添加${isTrinket ? "饰品" : "道具"}到玩家`} aria-label={`添加${isTrinket ? "饰品" : "道具"}到玩家`}><Plus size={16} /></button>
    </div>
    {isTrinket && <label className="check-row"><input type="checkbox" checked={swallowed} onChange={event => setSwallowed(event.target.checked)} /><span>吞下（不是获取历史）</span></label>}
    <div className="inventory-chips">
      {isTrinket ? (player.trinket_entries || []).map((item, index) => {
        const data = catalog.trinkets[item.id]
        return <span className="inventory-chip" key={`${item.id}-${index}`}><GameIcon src={data?.icon} name={data?.name || "未知"} size={20} />
          {item.id} · 普通 {item.normal}{item.golden > 0 && ` · 金色 ${item.golden}`}{item.swallowed && " · 吞下"}
          <button type="button" title="移除" aria-label="移除饰品" onClick={() => onChange({ ...player, trinket_entries: (player.trinket_entries || []).filter((_, i) => i !== index) })}>×</button>
        </span>
      }) : Object.entries(player.items).map(([ident, amount]) => {
        const data = catalog.collectibles[ident]
        return <span className="inventory-chip" key={ident}><GameIcon src={data?.icon} name={data?.name || "未知"} size={20} />{ident} × {amount}
          <button type="button" title="移除" aria-label="移除道具" onClick={() => { const items = { ...player.items }; delete items[Number(ident)]; onChange({ ...player, items }) }}>×</button>
        </span>
      })}
    </div>
    {isTrinket && <details className="trinket-history"><summary>获取历史（可选） <small>与手持、吞下分开</small></summary>
      <p><small>用上方选择的饰品和数量添加历史；金色数量不能超过总记录数。</small></p>
      <button type="button" className="secondary-button" disabled={!entry || count + golden <= 0 || golden > count} onClick={addHistory}>记录饰品历史</button>
      <div className="inventory-chips">{Object.entries(player.trinket_history || {}).map(([ident, amount]) => {
        const data = catalog.trinkets[ident]
        const goldenAmount = player.golden_trinket_history?.[Number(ident)] || 0
        return <span className="inventory-chip history-chip" key={ident}><GameIcon src={data?.icon} name={data?.name || "未知"} size={20} />
          {ident} · 历史 {amount}{goldenAmount > 0 && ` · 金色 ${goldenAmount}`}
          <button type="button" title="移除历史" aria-label="移除饰品历史" onClick={() => {
            const history = { ...(player.trinket_history || {}) }; const golden = { ...(player.golden_trinket_history || {}) }
            delete history[Number(ident)]; delete golden[Number(ident)]
            onChange({ ...player, trinket_history: history, golden_trinket_history: golden })
          }}>×</button>
        </span>
      })}</div>
    </details>}
    {isTrinket && <small>手持金色每层额外 +1；吞下每个 +1，吞下槽无金色标记。获取历史的金色记录是独立输入，不能由“吞下”推断。</small>}
  </div>
}

function Achievements({ catalog, conditions, patchMany }: { catalog: CatalogData; conditions: GenerationConditions; patchMany: (values: Record<string, unknown>) => void }) {
  const [query, setQuery] = useState("")
  const [page, setPage] = useState(0)
  const all = useMemo(() => Object.values(catalog.achievements), [catalog])
  const allIds = useMemo(() => all.map(item => item.id), [all])
  const selected = new Set(conditions.all_achievements && conditions.achievements.length === 0 ? allIds : conditions.achievements)
  const filtered = all.filter(item => `${item.id} ${item.name}`.toLowerCase().includes(query.toLowerCase()))
  const pageCount = Math.max(1, Math.ceil(filtered.length / 20))
  const current = Math.min(page, pageCount - 1)
  useEffect(() => {
    if (conditions.all_achievements && conditions.achievements.length === 0 && allIds.length) {
      patchMany({ achievements: allIds, all_achievements: true })
    }
  }, [catalog, conditions.all_achievements, conditions.achievements.length, allIds, patchMany])
  const toggle = (id: number) => {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id); else next.add(id)
    patchMany({ achievements: [...next].sort((a, b) => a - b), all_achievements: next.size === all.length })
  }
  return <details className="condition-section">
    <summary>成就与解锁 <small>{selected.size} / {all.length} 已启用</small></summary>
    <label className="search-field"><Search size={14} /><input value={query} onChange={event => { setQuery(event.target.value); setPage(0) }} placeholder="检索全部成就" aria-label="检索成就" /></label>
    <div className="inline-options">
      <button type="button" className="secondary-button" onClick={() => patchMany({ all_achievements: true, achievements: allIds })}>全部解锁</button>
      <button type="button" className="secondary-button" onClick={() => patchMany({ all_achievements: false, achievements: [] })}>全部关闭</button>
      <span>{filtered.length} 项匹配 · 第 {current + 1} / {pageCount} 页</span>
    </div>
    <div className="achievement-grid">{filtered.slice(current * 20, current * 20 + 20).map(item => <label className={`achievement-card ${selected.has(item.id) ? "achievement-selected" : ""}`} key={item.id}>
      <input type="checkbox" checked={selected.has(item.id)} onChange={() => toggle(item.id)} aria-label={`启用成就 ${item.id} ${item.name}`} />
      <GameIcon src={item.icon} name={item.name} size={24} /><span><strong>{item.id}</strong>{item.name}</span>
    </label>)}</div>
    {!filtered.length && <div className="empty-state">没有匹配的成就。</div>}
    <div className="pagination"><button type="button" disabled={current === 0} onClick={() => setPage(current - 1)}>上一页</button><button type="button" disabled={current >= pageCount - 1} onClick={() => setPage(current + 1)}>下一页</button></div>
  </details>
}

function SeedEffects({ conditions, patch }: { conditions: GenerationConditions; patch: (key: string, value: unknown) => void }) {
  const [data, setData] = useState<SeedEffectResponse | null>(null)
  const [query, setQuery] = useState("")
  const [code, setCode] = useState("")
  const [status, setStatus] = useState("")
  const selected = conditions.seed_effects
  useEffect(() => {
    let active = true
    setStatus("正在执行原生组合检查…")
    fetch("/api/seed-effects", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ selected }) })
      .then(async response => { const data = await response.json(); if (data.error) throw new Error(data.error); if (active) { setData(data); setStatus("") } })
      .catch(reason => { if (active) setStatus(String(reason)) })
    return () => { active = false }
  }, [selected])
  const toggle = (id: number) => patch("seed_effects", selected.includes(id) ? selected.filter(item => item !== id) : [...selected, id])
  const addCode = async () => {
    const response = await fetch("/api/parse-seed", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code }) })
    const result = await response.json()
    if (!result.effect) { setStatus(`彩蛋名称无效：${code}`); return }
    if (!selected.includes(result.effect)) patch("seed_effects", [...selected, result.effect])
    setCode(""); setStatus("")
  }
  return <details className="condition-section" open>
    <summary>彩蛋特殊规则 <small>{selected.length} 个已选 · 不覆盖普通种子</small></summary>
    <div className="seed-code-row"><input value={code} onChange={event => setCode(event.target.value.toUpperCase())} placeholder="例如 BASE MENT" aria-label="彩蛋名称" /><button type="button" className="secondary-button" onClick={() => void addCode()}>解析并添加</button></div>
    <label className="search-field"><Search size={14} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="检索彩蛋名称或效果" aria-label="检索彩蛋" /></label>
    {status && <small className="form-error">{status}</small>}
    <div className="seed-effect-list">{data?.effects.filter(effect => {
      const searchable = `${effect.code} ${effect.code.replaceAll(" ", "")} ${effect.name} ${effect.id}`.toLowerCase()
      return searchable.includes(query.toLowerCase().replaceAll(" ", ""))
    }).map(effect => {
      const enabled = effect.implemented && (selected.includes(effect.id) || data.allowed[effect.id] !== false)
      return <label className={`seed-effect ${enabled ? "" : "seed-disabled"}`} key={effect.id} title={enabled ? effect.code : "与当前彩蛋组合冲突或未实现"}>
        <input type="checkbox" checked={selected.includes(effect.id)} disabled={!enabled} onChange={() => toggle(effect.id)} />
        <span className="mono">{effect.code}</span><small>#{effect.id} · {effect.name}</small>
      </label>
    })}</div>
    {data && <small>{data.native.version} · {data.selected_valid ? "当前组合通过原生检查" : "当前组合存在冲突"}</small>}
  </details>
}

export function ConditionPanel({ conditions, setConditions, onGenerate, loading, error, derived, verification }: Props) {
  const { catalog, error: catalogError } = useCatalog()
  const [floorQuery, setFloorQuery] = useState("")
  const [copied, setCopied] = useState(false)
  const patch = (key: string, value: unknown) => setConditions({ ...conditions, [key]: value })
  const patchMany = (values: Record<string, unknown>) => setConditions({ ...conditions, ...values })
  const patchPlayer = (index: number, player: PlayerCondition) => patch("players", conditions.players.map((old, i) => i === index ? player : old))
  const applyInitialCharacter = (index: number, player: PlayerCondition) => {
    const character = catalog?.players[player.character_id]
    if (!character?.initial) return
    patchPlayer(index, {
      ...player, character_id: character.id, ...character.initial,
      items: Object.fromEntries((character.starting_items || []).map(id => [id, 1])),
      active_item_id: character.initial.active_item_id,
      trinket_entries: (character.starting_trinkets || []).map(id => ({ id, normal: 1, golden: 0, swallowed: false })),
      trinkets: {}, golden_trinket_counts: {}, held_golden_trinket_counts: {}, swallowed_trinkets: {},
      trinket_history: {}, golden_trinket_history: {}, base_trinket_slots: undefined, trinket_slots: undefined,
    })
  }
  const floorOptions = useMemo(() => catalog?.floors.filter(floor => `${floor.key} ${floor.name}`.toLowerCase().includes(floorQuery.toLowerCase())) || [], [catalog, floorQuery])
  const currentFloorKey = `${conditions.stage}:${conditions.stage_type}`
  const currentFloor = catalog?.floors.find(floor => floor.key === currentFloorKey)
  const floorChoices = currentFloor && !floorOptions.some(floor => floor.key === currentFloorKey) ? [currentFloor, ...floorOptions] : floorOptions
  const generationSupported = !["greed", "greedier", "challenge"].includes(conditions.difficulty) && ![9, 13].includes(conditions.stage)
  const canGenerate = generationSupported && floorOptions.length > 0
  if (!catalog) return <aside className="condition-panel"><h2>运行条件</h2><p>{catalogError || "正在加载原生目录…"}</p></aside>
  return <aside className="condition-panel">
    <div className="panel-heading"><div><span className="section-label">RUN CONDITIONS</span><h2>运行条件</h2></div><button className="icon-button" title="恢复默认条件" aria-label="恢复默认条件" onClick={() => setConditions(DEFAULT_CONDITIONS)}><RotateCcw size={16} /></button></div>
    <form onSubmit={event => { event.preventDefault(); onGenerate() }}>
      <label>游戏版本<select value={conditions.version} onChange={event => patch("version", event.target.value)}><option value="repentance-plus">Repentance+ · 当前二进制</option><option value="repentance" disabled>Repentance · 地址表待逆向</option></select></label>
      <label className="field-block">普通生成种子 / 32 位数值<div className="seed-row"><input className="text-input mono" value={conditions.seed} onChange={event => patch("seed", event.target.value)} required spellCheck={false} /><button type="button" className="icon-button" aria-label="复制条件" title="复制条件" onClick={async () => { await navigator.clipboard.writeText(JSON.stringify(conditions, null, 2)); setCopied(true); setTimeout(() => setCopied(false), 1200) }}>{copied ? <Check size={16} /> : <Copy size={16} />}</button></div><small>{derived ? `规范形式 ${derived.seed_text} · 楼层种子 ${hex(derived.stage_seed)}` : "检查编码、校验位和数值范围"}</small></label>
      <label className="search-field"><Search size={14} /><input value={floorQuery} onChange={event => setFloorQuery(event.target.value)} placeholder="搜索楼层名称或内部 ID" aria-label="搜索楼层" /></label>
      {floorQuery && <small>{floorOptions.length ? `${floorOptions.length} 个匹配楼层` : "没有匹配楼层，请检查名称或内部 ID"}</small>}
      <div className="form-grid"><label>楼层<select value={currentFloorKey} onChange={event => { const [stage, stage_type] = event.target.value.split(":").map(Number); patchMany({ stage, stage_type }) }}>{floorChoices.map(floor => <option value={floor.key} key={floor.key}>{floor.key} · {floor.name}</option>)}</select></label>
        <label>难度<select value={conditions.difficulty} onChange={event => patch("difficulty", event.target.value)}><option value="normal">Normal</option><option value="hard">Hard</option><option value="greed">Greed</option><option value="greedier">Greedier</option><option value="challenge">Challenge</option></select></label></div>
      {!generationSupported && <div className="form-error" role="alert">此楼层／模式的生成规则尚未完成，当前不能生成；不会用其他路径冒充结果。</div>}
      {conditions.difficulty === "challenge" && <div className="lookup-row"><GameIcon src={catalog.challenges[conditions.challenge_id]?.icon} name="挑战图标" /><label>挑战编号<input type="number" min="1" max="45" value={conditions.challenge_id} onChange={event => patch("challenge_id", numberValue(event.target.value))} /></label><strong>{catalog.challenges[conditions.challenge_id]?.name || "编号不存在"}</strong></div>}
      <SeedEffects conditions={conditions} patch={patch} />
      <Achievements catalog={catalog} conditions={conditions} patchMany={patchMany} />
      <details className="condition-section" open><summary>玩家与角色 <small>{conditions.players.length} 人 · 可分别设置</small></summary>
        {conditions.players.map((player, index) => {
          const character = catalog.players[player.character_id]
          return <details className="player-card" key={index} open={index === 0}><summary><GameIcon src={character?.icon} name={character?.name || "未知角色"} size={28} />玩家 {index + 1} · {character?.name || "未知角色"}</summary>
            <div className="player-card-body">
              <label>角色 ID<input type="number" min="0" max="40" value={player.character_id} onChange={event => patchPlayer(index, { ...player, character_id: numberValue(event.target.value) })} /></label>
              <small>{character ? `${character.id} · ${character.name}${character.standard ? " · 常规角色" : " · 额外形态"}` : "角色 ID 不存在"}</small>
              {character?.initial && <button type="button" className="secondary-button" title="以角色配置覆盖当前资源与物品，不包含成就额外补发" onClick={() => applyInitialCharacter(index, player)}>应用角色初始状态</button>}
              <div className="resource-grid">{([["max_hearts", "最大红心", "heart"], ["red_hearts", "当前红心", "heart"], ["black_hearts", "黑心", "heart"], ["soul_hearts", "魂心", "heart"], ["coins", "金币", "coin"], ["keys", "钥匙", "key"], ["bombs", "炸弹", "bomb"]] as const).map(([key, label, icon]) => <label key={key}><span><ResourceIcon kind={icon} size={18} />{label}</span><input type="number" min="0" max={key.includes("heart") ? 24 : 99} value={player[key]} onChange={event => patchPlayer(index, { ...player, [key]: numberValue(event.target.value) })} /></label>)}</div>
              <div className="lookup-row"><GameIcon src={catalog.collectibles[player.active_item_id]?.icon} name={catalog.collectibles[player.active_item_id]?.name || "无主动道具"} size={28} /><div className="lookup-fields"><label>主动道具 ID<input type="number" min="0" value={player.active_item_id} onChange={event => patchPlayer(index, { ...player, active_item_id: numberValue(event.target.value) })} /></label><small className={player.active_item_id && !catalog.collectibles[player.active_item_id] ? "lookup-result invalid" : "lookup-result"}>{player.active_item_id ? catalog.collectibles[player.active_item_id]?.name || "主动道具不存在" : "无主动道具"}</small></div></div>
              <ItemEditor catalog={catalog} player={player} kind="items" onChange={value => patchPlayer(index, value)} />
              <ItemEditor catalog={catalog} player={player} kind="trinkets" onChange={value => patchPlayer(index, value)} />
              {index > 0 && <button type="button" className="secondary-button" onClick={() => patch("players", conditions.players.filter((_, i) => i !== index))}><Trash2 size={14} />删除此玩家</button>}
            </div>
          </details>
        })}
        {conditions.players.length < 4 && <button type="button" className="secondary-button" onClick={() => patch("players", [...conditions.players, structuredClone(conditions.players[conditions.players.length - 1])])}><Plus size={14} />添加玩家</button>}
      </details>
      <details className="condition-section" open><summary>诅咒与商店推导</summary>
        <label>诅咒模式<select value={conditions.curse_mode} onChange={event => patch("curse_mode", event.target.value)}><option value="auto">自动推演</option><option value="override">强制覆盖</option></select></label>
        {conditions.curse_mode === "override" && <div className="curse-grid">{CURSES.map(([name, bit]) => <label className="check-row" key={name}><input type="checkbox" checked={!!(conditions.level_curses & bit)} onChange={event => patch("level_curses", event.target.checked ? conditions.level_curses | bit : conditions.level_curses & ~bit)} /><svg className="minimap-room-icon" width="20" height="20" viewBox="64 16 16 16" aria-label={`${name} 原生咒诅房图标`}><image href="/minimap_icons.png" x="0" y="0" width="128" height="160" /></svg><span>{name}</span></label>)}</div>}
        {derived && <div className="derived-panel"><strong>诅咒：{derived.curse_mask}（{CURSES.filter(([, bit]) => derived.curse_mask & bit).map(([name]) => name).join(" + ") || "无"}）</strong><small>{derived.curses ? `核对值 ${derived.curses.native} · ${derived.curses.matched ? "一致" : "不一致"}` : loading ? "正在核对，完成后更新" : "等待本次核对"}</small><span>升级位 {derived.shop.mask} · A={derived.shop.a}，B={derived.shop.b} · {`${derived.shop.coop + 1} 名玩家`}</span><small>{derived.shop_comparison ? `核对升级位 ${derived.shop_comparison.native_upgrade_mask} · 商店配置 ${derived.shop_comparison.native_subtypes.join(", ") || "无"} · ${derived.shop_comparison.matched ? "一致" : "存在差异"}` : "商店掩码与最终等级将在本次核对后显示"}</small></div>}
        <label>商店升级来源<select value={conditions.shop_mode || "auto"} onChange={event => patch("shop_mode", event.target.value)}><option value="auto">自动推导（成就 151–154 与存档状态）</option><option value="override">强制覆盖（研究用）</option></select></label>
        <span className="field-label">{conditions.shop_mode === "override" ? "手动升级位" : "推导升级位（本次核对后更新）"}</span><div className="inline-options">{[0, 1, 2, 3].map(bit => <label className="check-row" key={bit}><input type="checkbox" disabled={conditions.shop_mode !== "override"} checked={!!((conditions.shop_mode === "override" ? conditions.shop_upgrade_mask : derived?.shop.mask || 0) & (1 << bit))} onChange={event => patch("shop_upgrade_mask", event.target.checked ? conditions.shop_upgrade_mask | (1 << bit) : conditions.shop_upgrade_mask & ~(1 << bit))} /><GameIcon src={catalog.achievements[151 + bit]?.icon} name={catalog.achievements[151 + bit]?.name || `商店升级 ${bit + 1}`} size={20} />Lv.{bit + 1}</label>)}</div>
        <div className="form-grid"><label>原始门槛 0x50<input type="checkbox" checked={conditions.curse_gate_50} onChange={event => patch("curse_gate_50", event.target.checked)} /></label><label>原始门槛 0x6D<input type="checkbox" checked={conditions.curse_gate_6d} onChange={event => patch("curse_gate_6d", event.target.checked)} /></label><label>状态 0x2FC<input type="number" min="0" value={conditions.curse_gate_2fc} onChange={event => patch("curse_gate_2fc", numberValue(event.target.value))} /></label><label>特殊分支 0x26ADC<input type="number" min="0" value={conditions.curse_roll_block} onChange={event => patch("curse_roll_block", numberValue(event.target.value))} /></label></div>
      </details>
      <details className="condition-section"><summary>历史、Boss 与高级状态</summary>
        <div className="form-grid"><label>已进入宝箱房<input type="number" min="0" value={conditions.treasure_rooms_visited} onChange={event => patch("treasure_rooms_visited", numberValue(event.target.value))} /></label><label>跳过宝箱房<input type="number" min="0" value={conditions.treasure_rooms_skipped} onChange={event => patch("treasure_rooms_skipped", numberValue(event.target.value))} /></label><label>胜利圈数<input type="number" min="0" value={conditions.victory_laps} onChange={event => patch("victory_laps", numberValue(event.target.value))} /></label><label>持久模式<input type="number" min="0" value={conditions.persistent_mode} onChange={event => patch("persistent_mode", numberValue(event.target.value))} /></label></div>
        <label className="check-row"><input type="checkbox" checked={conditions.planetarium_unlocked} onChange={event => patch("planetarium_unlocked", event.target.checked)} />天文房已解锁</label>
        <label className="check-row"><input type="checkbox" checked={conditions.planetarium_history_blocked} onChange={event => patch("planetarium_history_blocked", event.target.checked)} />屏蔽天文房历史加成</label>
        {(["boss_gate_51", "boss_gate_6e", "boss_gate_8e", "unlock_overrides_blocked"] as const).map(key => <label className="check-row" key={key}><input type="checkbox" checked={conditions[key]} onChange={event => patch(key, event.target.checked)} />{key}</label>)}
        <label className="field-block">游戏状态位（十六进制）<input className="text-input mono" value={`0x${conditions.game_flags.toString(16).toUpperCase()}`} onChange={event => { const value = event.target.value.replace(/^0x/i, ""); if (/^[0-9a-f]*$/i.test(value)) patch("game_flags", parseInt(value || "0", 16) >>> 0) }} /></label>
        <label className="field-block">已见 Boss ID<input className="text-input mono" value={conditions.seen_bosses.join(",")} onChange={event => patch("seen_bosses", event.target.value.split(/[,\s]+/).filter(Boolean).map(Number))} /></label>
        <label className="field-block">本局临时 Boss ID<input className="text-input mono" value={conditions.temporary_bosses.join(",")} onChange={event => patch("temporary_bosses", event.target.value.split(/[,\s]+/).filter(Boolean).map(Number))} /></label>
        <label className="field-block">Boss 池 RNG 覆盖<small>池编号:32 位状态，逗号分隔</small><input className="text-input mono" value={Object.entries(conditions.pool_seeds).map(([id, seed]) => `${id}:${seed}`).join(",")} onChange={event => { const entries = event.target.value.split(/[,\s]+/).filter(Boolean).map(token => token.split(":").map(Number)); patch("pool_seeds", Object.fromEntries(entries)) }} /></label>
      </details>
      {(error || verification?.reason) && <div className="form-error" role="alert">{error || verification?.reason}</div>}
      <button className="generate-button" type="submit" disabled={loading || !canGenerate}><Play size={17} />{loading ? "正在生成并验证…" : "生成并验证"}</button>
    </form>
    <details className="coverage-note"><summary>验证范围</summary><p>每次生成都会自动完成校验。当前支持已验证的普通路径；Greed、Home、全部挑战、完整整局历史及部分彩蛋的非地图规则不宣称完整覆盖。无法完成验证或存在差异时会明确显示。</p></details>
  </aside>
}
