import { useEffect, useMemo, useRef, useState } from "react"
import { Check, Copy, Play, Plus, RotateCcw, Search, Trash2, X } from "lucide-react"
import type { CatalogData, DerivedState, GenerationConditions, PlayerCondition, SeedEffectResponse, Verification } from "../types/floor"
import { CURSES, DEFAULT_CONDITIONS, hex } from "../lib/floor"
import { CurseIcon, GameIcon, MiniBossIcon, ResourceIcon } from "../lib/catalog"
import { useCatalog } from "../lib/useCatalog"
import { BossHistory } from "./BossHistory"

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
const MINIBOSS_HISTORY = [
  [7, "Super Sloth", 12], [8, "Super Lust", 11], [9, "Super Wrath", 9],
  [10, "Super Gluttony", 10], [12, "Super Envy", 13], [13, "Super Pride", 14],
  [14, "Ultra Pride", 32],
] as const

function ItemEditor({ catalog, player, kind, onChange }: { catalog: CatalogData; player: PlayerCondition; kind: "items" | "trinkets"; onChange: (player: PlayerCondition) => void }) {
  const isTrinket = kind === "trinkets"
  const group = isTrinket ? "trinkets" : "collectibles"
  const [id, setId] = useState("")
  const [count, setCount] = useState(1)
  const [golden, setGolden] = useState(0)
  const [swallowed, setSwallowed] = useState(false)
  const [historyTotal, setHistoryTotal] = useState(1)
  const [historyGolden, setHistoryGolden] = useState(0)
  const [query, setQuery] = useState("")
  const entry = catalog[group][id]
  const selectable = !!entry?.affects_generation && entry.selection !== "active"
  const suggestions = Object.values(catalog[group]).filter(item => !query || `${item.id} ${item.name}`.toLowerCase().includes(query.toLowerCase())).sort((a, b) => Number(!!b.affects_generation) - Number(!!a.affects_generation)).slice(0, 12)
  const validCount = isTrinket
    ? [count, golden].every(value => Number.isInteger(value) && value >= 0) && count + golden > 0
    : Number.isInteger(count) && count >= 1
  const overCapacity = isTrinket && !swallowed && count + golden > 2
  const validHistory = Number.isInteger(historyTotal) && Number.isInteger(historyGolden) && historyTotal > 0 && historyGolden >= 0 && historyGolden <= historyTotal
  const add = () => {
    if (!entry || !selectable || !validCount || overCapacity) return
    if (isTrinket) {
      const entries = [...(player.trinket_entries || []), { id: entry.id, normal: count, golden, swallowed }]
      onChange({ ...player, trinket_entries: entries })
    } else {
      onChange({ ...player, items: { ...player.items, [entry.id]: (player.items[entry.id] || 0) + count } })
    }
    setId(""); setQuery(""); setCount(1); setGolden(0); setSwallowed(false)
  }
  const addHistory = () => {
    if (!entry || !selectable || !isTrinket || !validHistory) return
    onChange({
      ...player,
      trinket_history: { ...(player.trinket_history || {}), [entry.id]: (player.trinket_history?.[entry.id] || 0) + historyTotal },
      golden_trinket_history: { ...(player.golden_trinket_history || {}), [entry.id]: (player.golden_trinket_history?.[entry.id] || 0) + historyGolden },
    })
    setId(""); setQuery(""); setHistoryTotal(1); setHistoryGolden(0)
  }
  return <div className="inventory-editor">
    <div className="lookup-row">
      <GameIcon src={entry?.icon} name={entry?.name || "未选择"} size={28} />
      <div className="lookup-fields">
        <label>{isTrinket ? "饰品 ID / 名称" : "道具 ID / 名称"}<input value={id || query} onChange={event => {
          const value = event.target.value
          if (/^\d+$/.test(value)) { setId(value); setQuery(value) } else { setId(""); setQuery(value) }
        }} placeholder="输入 ID 或名称检索" /></label>
        {id && <span className={`lookup-result ${selectable ? "valid" : "invalid"}`}>{entry ? !entry.affects_generation ? `${entry.id} · ${entry.name} · 不影响楼层生成` : entry.selection === "active" ? `${entry.id} · ${entry.name} · 影响生成，请在主动道具栏设置` : `${entry.id} · ${entry.name} · ${entry.generation_effect}` : "当前版本不存在此 ID"}</span>}
        {!id && query && <div className="suggestions">{suggestions.map(item => <button type="button" key={item.id} disabled={!item.affects_generation || item.selection === "active"} title={item.relevance_message} onClick={() => { setId(String(item.id)); setQuery(String(item.id)) }}>
          <GameIcon src={item.icon} name={item.name} size={20} /><span>{item.id} · {item.name}{!item.affects_generation && " · 不影响楼层生成"}</span>
        </button>)}</div>}
      </div>
    </div>
    <div className="item-count-row">
      <label>{isTrinket ? "普通数量" : "道具数量"}<input type="number" min={isTrinket ? 0 : 1} max="99" value={count} onChange={event => setCount(numberValue(event.target.value))} /></label>
      {isTrinket && <label>金色饰品数量<input type="number" min="0" max="99" value={golden} onChange={event => setGolden(numberValue(event.target.value))} /></label>}
      <button type="button" className="icon-button" onClick={add} disabled={!selectable || !validCount || overCapacity} title={`添加${isTrinket ? "饰品" : "道具"}到玩家`} aria-label={`添加${isTrinket ? "饰品" : "道具"}到玩家`}><Plus size={16} /></button>
    </div>
    {isTrinket && <label className="trinket-swallowed">吞下标记<select aria-label="吞下标记" value={swallowed ? "yes" : "no"} onChange={event => setSwallowed(event.target.value === "yes")}><option value="no">否 · 手持</option><option value="yes">是 · 吞下</option></select></label>}
    {overCapacity && <small className="field-warning" role="alert">手持总数最多两个；第二槽还需要对应解锁。吞下饰品不受这两个手持槽限制。</small>}
    <div className="inventory-chips">
      {isTrinket ? (player.trinket_entries || []).map((item, index) => {
        const data = catalog.trinkets[item.id]
        return <span className="inventory-chip" key={`${item.id}-${index}`}><GameIcon src={data?.icon} name={data?.name || "未知"} size={20} />
          {item.id} · {data?.name || "未知饰品"} · 普通 {item.normal}{item.golden > 0 && ` · 金色 ${item.golden}`}{item.swallowed && " · 吞下"}{!data?.affects_generation && " · 不影响楼层生成（初始状态保留）"}
          <button type="button" title="移除" aria-label="移除饰品" onClick={() => onChange({ ...player, trinket_entries: (player.trinket_entries || []).filter((_, i) => i !== index) })}>×</button>
        </span>
      }) : <>{Object.entries(player.innate_items || {}).map(([ident, amount]) => {
        const data = catalog.collectibles[ident]
        return <span className="inventory-chip innate-chip" key={`innate-${ident}`}><GameIcon src={data?.icon} name={data?.name || "未知"} size={20} />{ident} · {data?.name || "未知道具"} · 固有 × {amount}{!data?.affects_generation && " · 不影响楼层生成"}
          <button type="button" title="移除固有道具" aria-label="移除固有道具" onClick={() => { const innate_items = { ...player.innate_items }; delete innate_items[Number(ident)]; onChange({ ...player, innate_items }) }}>×</button>
        </span>
      })}{Object.entries(player.items).map(([ident, amount]) => {
        const data = catalog.collectibles[ident]
        return <span className="inventory-chip" key={ident}><GameIcon src={data?.icon} name={data?.name || "未知"} size={20} />{ident} · {data?.name || "未知道具"} × {amount}{!data?.affects_generation && " · 不影响楼层生成（初始状态保留）"}
          <button type="button" title="移除" aria-label="移除道具" onClick={() => { const items = { ...player.items }; delete items[Number(ident)]; onChange({ ...player, items }) }}>×</button>
        </span>
      })}</>}
    </div>
    {isTrinket && <details className="trinket-history"><summary>获取历史（高级） <small>与手持、吞下分开</small></summary>
      <p><small>沿用上方选中的饰品，但使用独立的历史数量。总记录数包含其中的金色记录。</small></p>
      <div className="item-count-row history-inputs"><label>历史总记录数<input type="number" min="1" max="99" value={historyTotal} onChange={event => setHistoryTotal(numberValue(event.target.value))} /></label><label>其中金色记录数<input type="number" min="0" max="99" value={historyGolden} onChange={event => setHistoryGolden(numberValue(event.target.value))} /></label></div>
      {!validHistory && <small className="field-warning">金色记录数不能超过历史总记录数。</small>}
      <button type="button" className="secondary-button" disabled={!selectable || !validHistory} onClick={addHistory}>记录饰品历史</button>
      <div className="inventory-chips">{Object.entries(player.trinket_history || {}).map(([ident, amount]) => {
        const data = catalog.trinkets[ident]
        const goldenAmount = player.golden_trinket_history?.[Number(ident)] || 0
        return <span className="inventory-chip history-chip" key={ident}><GameIcon src={data?.icon} name={data?.name || "未知"} size={20} />
          {ident} · {data?.name || "未知饰品"} · 历史 {amount}{goldenAmount > 0 && ` · 金色 ${goldenAmount}`}
          <button type="button" title="移除历史" aria-label="移除饰品历史" onClick={() => {
            const history = { ...(player.trinket_history || {}) }; const golden = { ...(player.golden_trinket_history || {}) }
            delete history[Number(ident)]; delete golden[Number(ident)]
            onChange({ ...player, trinket_history: history, golden_trinket_history: golden })
          }}>×</button>
        </span>
      })}</div>
    </details>}
    {isTrinket && <small>原生通用计数：手持金色每层额外 +1；吞下每个 +1，吞下槽没有金色位。金色获取历史另行计数，不能由“吞下”推断；个别饰品的特殊联动仍以验证范围为准。</small>}
  </div>
}

function Achievements({ catalog, conditions, patchMany }: { catalog: CatalogData; conditions: GenerationConditions; patchMany: (values: Record<string, unknown>) => void }) {
  const PAGE_SIZE = 50
  const dialog = useRef<HTMLDialogElement>(null)
  const [query, setQuery] = useState("")
  const [page, setPage] = useState(0)
  const all = useMemo(() => Object.values(catalog.achievements), [catalog])
  const relevant = useMemo(() => all.filter(item => item.affects_generation), [all])
  const allIds = useMemo(() => relevant.map(item => item.id), [relevant])
  const selected = new Set(conditions.all_achievements && conditions.achievements.length === 0 ? allIds : conditions.achievements)
  const filtered = (query ? all : relevant).filter(item => `${item.id} ${item.name}`.toLowerCase().includes(query.toLowerCase()))
  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const current = Math.min(page, pageCount - 1)
  useEffect(() => {
    if (conditions.all_achievements && conditions.achievements.length === 0 && allIds.length) {
      patchMany({ achievements: allIds, all_achievements: true })
    }
  }, [catalog, conditions.all_achievements, conditions.achievements.length, allIds, patchMany])
  const toggle = (id: number) => {
    if (!catalog.achievements[id]?.affects_generation) return
    const next = new Set(selected)
    if (next.has(id)) next.delete(id); else next.add(id)
    patchMany({ achievements: [...next].sort((a, b) => a - b), all_achievements: next.size === relevant.length })
  }
  return <details className="condition-section achievement-section">
    <summary>成就与解锁 <small>{selected.size} / {relevant.length} 个生成相关项已启用</small></summary>
    <p className="condition-help">默认启用全部生成相关成就。搜索其他成就时可查看“不影响楼层生成”，但不能启用。</p>
    <button type="button" className="secondary-button" onClick={() => dialog.current?.showModal()}>编辑成就</button>
    <dialog ref={dialog} className="achievement-dialog" aria-label="成就选择" onClick={event => { if (event.target === event.currentTarget) dialog.current?.close() }}>
      <section className="achievement-dialog-content">
        <header className="dialog-heading"><div><h2>成就与解锁</h2><span>{selected.size} / {relevant.length} 个生成相关项已启用</span></div><button type="button" className="icon-button" aria-label="关闭成就选择" title="关闭" onClick={() => dialog.current?.close()}><X size={20} /></button></header>
        <div className="achievement-tools"><label className="search-field"><Search size={14} /><input value={query} onChange={event => { setQuery(event.target.value); setPage(0) }} placeholder="按 ID 或名称检索" aria-label="检索成就" /></label><div className="inline-options"><button type="button" className="secondary-button" onClick={() => patchMany({ all_achievements: true, achievements: allIds })}>全部解锁</button><button type="button" className="secondary-button" onClick={() => patchMany({ all_achievements: false, achievements: [] })}>全部关闭</button></div></div>
        <div className="achievement-grid">{filtered.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE).map(item => <label className={`achievement-card ${selected.has(item.id) ? "achievement-selected" : ""} ${item.affects_generation ? "" : "achievement-disabled"}`} key={item.id}>
          <input type="checkbox" checked={selected.has(item.id)} disabled={!item.affects_generation} onChange={() => toggle(item.id)} aria-label={`启用成就 ${item.id} ${item.name}`} />
          <GameIcon src={item.icon} name={item.name} size={28} /><span><strong>#{item.id}</strong><span className="achievement-name">{item.name}</span><small>{item.generation_effect || "不影响楼层生成"}</small></span>
        </label>)}</div>
        {!filtered.length && <div className="empty-state">没有匹配的成就。</div>}
        <footer className="dialog-footer"><span aria-live="polite">{filtered.length} 项匹配 · 第 {current + 1} / {pageCount} 页 · 每页 {PAGE_SIZE} 个</span><div className="pagination"><button type="button" className="secondary-button" disabled={current === 0} onClick={() => setPage(current - 1)}>上一页</button><button type="button" className="secondary-button" disabled={current >= pageCount - 1} onClick={() => setPage(current + 1)}>下一页</button></div></footer>
      </section>
    </dialog>
  </details>
}

function SeedEffects({ conditions, patch }: { conditions: GenerationConditions; patch: (key: string, value: unknown) => void }) {
  const [data, setData] = useState<SeedEffectResponse | null>(null)
  const [query, setQuery] = useState("")
  const [code, setCode] = useState("")
  const [status, setStatus] = useState("正在执行原生组合检查…")
  const selected = conditions.seed_effects
  useEffect(() => {
    let active = true
    fetch("/api/seed-effects", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ selected }) })
      .then(async response => { const data = await response.json(); if (data.error) throw new Error(data.error); if (active) { setData(data); setStatus("") } })
      .catch(reason => { if (active) setStatus(String(reason)) })
    return () => { active = false }
  }, [selected])
  const toggle = (id: number) => {
    setStatus("正在执行原生组合检查…")
    patch("seed_effects", selected.includes(id) ? selected.filter(item => item !== id) : [...selected, id])
  }
  const addCode = async () => {
    const response = await fetch("/api/parse-seed", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code }) })
    const result = await response.json()
    if (!result.effect) { setStatus(`彩蛋名称无效：${code}`); return }
    if (!selected.includes(result.effect)) {
      setStatus("正在执行原生组合检查…")
      patch("seed_effects", [...selected, result.effect])
    } else setStatus("")
    setCode("")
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
  const [floorDraft, setFloorDraft] = useState({ code: "1", value: "1", error: "" })
  const [copied, setCopied] = useState(false)
  const patch = (key: string, value: unknown) => setConditions({ ...conditions, [key]: value })
  const patchMany = (values: Record<string, unknown>) => setConditions({ ...conditions, ...values })
  const patchPlayer = (index: number, player: PlayerCondition) => patch("players", conditions.players.map((old, i) => i === index ? player : old))
  const applyInitialCharacter = (index: number, player: PlayerCondition) => {
    const character = catalog?.players[player.character_id]
    if (!character?.initial) return
    patchPlayer(index, {
      ...player, character_id: character.id, ...character.initial,
      items: Object.fromEntries((character.starting_items || []).filter(id => id > 0).map(id => [id, 1])),
      innate_items: Object.fromEntries((character.starting_items || []).filter(id => id < 0).map(id => [-id, 1])),
      active_item_id: character.initial.active_item_id,
      trinket_entries: (character.starting_trinkets || []).map(id => ({ id, normal: 1, golden: 0, swallowed: false })),
      trinkets: {}, golden_trinket_counts: {}, held_golden_trinket_counts: {}, swallowed_trinkets: {},
      trinket_history: {}, golden_trinket_history: {}, base_trinket_slots: undefined, trinket_slots: undefined,
    })
  }
  const applyChallenge = (challengeId: number) => {
    const initialPlayer = catalog?.challenges[challengeId]?.initial_player
    patchMany({ difficulty: "challenge", challenge_id: challengeId,
      challenge_initial_applied: !!initialPlayer,
      players: initialPlayer ? [structuredClone(initialPlayer)] : conditions.players })
  }
  const updateChallenge = (value: string) => {
    const challengeId = numberValue(value)
    if (catalog?.challenges[challengeId]) applyChallenge(challengeId)
    else patchMany({ challenge_id: challengeId, challenge_initial_applied: false })
  }
  const updateDifficulty = (value: string) => {
    if (value === "challenge") {
      applyChallenge(catalog?.challenges[conditions.challenge_id] ? conditions.challenge_id : 1)
    } else {
      patchMany({ difficulty: value, challenge_id: 0, challenge_initial_applied: false })
    }
  }
  const floorOptions = useMemo(() => catalog?.floors.filter(floor => floor.console && floor.code) || [], [catalog])
  const currentFloorKey = `${conditions.stage}:${conditions.stage_type}`
  const currentFloor = catalog?.floors.find(floor => floor.key === currentFloorKey && floor.console)
  const currentFloorCode = currentFloor?.code || ""
  const floorInput = floorDraft.code === currentFloorCode ? floorDraft.value : currentFloorCode
  const floorInputError = floorDraft.code === currentFloorCode ? floorDraft.error : ""
  const generationSupported = !!currentFloor
  const canGenerate = generationSupported && !floorInputError
  const updateFloor = (value: string) => {
    const normalized = value.trim().toLowerCase().replace(/^stage\s+/, "")
    const selected = floorOptions.find(floor => floor.code === normalized)
    const message = selected ? "" : "没有匹配的控制台楼层编号，请使用 1–13，可加 a/b/c/d；部分楼层仅支持部分后缀"
    setFloorDraft({ code: selected?.code || currentFloorCode, value, error: message })
    if (selected) patchMany({ stage: selected.stage, stage_type: selected.stage_type, floor_code: selected.code })
  }
  const resetConditions = () => {
    setFloorDraft({ code: "1", value: "1", error: "" })
    setConditions(DEFAULT_CONDITIONS)
  }
  if (!catalog) return <aside className="condition-panel"><h2>运行条件</h2><p>{catalogError || "正在加载原生目录…"}</p></aside>
  return <aside className="condition-panel">
    <div className="panel-heading"><div><span className="section-label">RUN CONDITIONS</span><h2>运行条件</h2></div><button className="icon-button" title="恢复默认条件" aria-label="恢复默认条件" onClick={resetConditions}><RotateCcw size={16} /></button></div>
    <form onSubmit={event => { event.preventDefault(); if (canGenerate) onGenerate() }}>
      <label>游戏版本<select value={conditions.version} onChange={event => patch("version", event.target.value)}><option value="repentance-plus">Repentance+ · 当前二进制</option><option value="repentance" disabled>Repentance · 拓扑已验证，完整楼层待接入</option></select></label>
      <label className="field-block">普通生成种子 / 32 位数值<div className="seed-row"><input className="text-input mono" value={conditions.seed} onChange={event => patch("seed", event.target.value)} required spellCheck={false} /><button type="button" className="icon-button" aria-label="复制条件" title="复制条件" onClick={async () => { await navigator.clipboard.writeText(JSON.stringify(conditions, null, 2)); setCopied(true); setTimeout(() => setCopied(false), 1200) }}>{copied ? <Check size={16} /> : <Copy size={16} />}</button></div><small>{derived ? `规范形式 ${derived.seed_text} · 楼层种子 ${hex(derived.stage_seed)}` : "检查编码、校验位和数值范围"}</small></label>
      <div className="form-grid"><label>控制台楼层编号<input className="text-input mono" list="console-floor-codes" value={floorInput} onChange={event => updateFloor(event.target.value)} placeholder="例如 1、1a、1b" aria-label="控制台楼层编号" aria-invalid={!!floorInputError} aria-describedby="floor-input-status" autoComplete="off" spellCheck={false} required /></label>
        <label>难度<select aria-label="难度" value={conditions.difficulty} onChange={event => updateDifficulty(event.target.value)}><option value="normal">Normal</option><option value="hard">Hard</option><option value="greed">Greed</option><option value="greedier">Greedier</option><option value="challenge">Challenge</option></select></label></div>
      <datalist id="console-floor-codes">{floorOptions.map(floor => <option value={floor.code || ""} key={floor.key}>{floor.name}</option>)}</datalist>
      <small id="floor-input-status" className={floorInputError ? "field-warning" : "floor-name"}>{floorInputError || `${currentFloor?.name || "未知楼层"} · 使用原生控制台编号与后缀`}</small>
      {!generationSupported && <div className="form-error" role="alert">此楼层／模式的生成规则尚未完成，当前不能生成；不会用其他路径冒充结果。</div>}
      {conditions.difficulty === "challenge" && <div className="challenge-setup"><div className="lookup-row"><GameIcon src={catalog.challenges[conditions.challenge_id]?.icon} name="挑战图标" /><label>挑战编号<input aria-label="挑战编号" type="number" min="1" max="45" value={conditions.challenge_id} onChange={event => updateChallenge(event.target.value)} /></label><strong>{catalog.challenges[conditions.challenge_id]?.name || "编号不存在"}</strong></div>
        {catalog.challenges[conditions.challenge_id]?.initial_player && <><small>已按 players.xml 与 challenges.xml 应用初始角色、资源、普通／固有道具和饰品；手动修改可作为研究覆盖。</small><button type="button" className="secondary-button" onClick={() => applyChallenge(conditions.challenge_id)}>恢复挑战初始状态</button></>}</div>}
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
              <div className="lookup-row"><GameIcon src={catalog.collectibles[player.active_item_id]?.icon} name={catalog.collectibles[player.active_item_id]?.name || "无主动道具"} size={28} /><div className="lookup-fields"><label>生成相关主动道具<select aria-label="主动道具 ID" value={player.active_item_id} onChange={event => patchPlayer(index, { ...player, active_item_id: numberValue(event.target.value) })}><option value="0">0 · 无</option>{player.active_item_id !== 0 && player.active_item_id !== 33 && <option value={player.active_item_id} disabled>{player.active_item_id} · {catalog.collectibles[player.active_item_id]?.name || "未知"}（不影响楼层生成，初始状态保留）</option>}<option value="33">33 · The Bible</option></select></label><small className={player.active_item_id && !catalog.collectibles[player.active_item_id]?.affects_active_generation ? "lookup-result invalid" : "lookup-result"}>{player.active_item_id ? player.active_item_id === 33 ? catalog.collectibles[33]?.generation_effect : `${catalog.collectibles[player.active_item_id]?.name || "主动道具不存在"} · 主动槽本身不影响楼层生成` : "无主动道具；仅 Bible 的主动槽状态影响商店生成"}</small></div></div>
              <ItemEditor catalog={catalog} player={player} kind="items" onChange={value => patchPlayer(index, value)} />
              <ItemEditor catalog={catalog} player={player} kind="trinkets" onChange={value => patchPlayer(index, value)} />
              {index > 0 && <button type="button" className="secondary-button" onClick={() => patch("players", conditions.players.filter((_, i) => i !== index))}><Trash2 size={14} />删除此玩家</button>}
            </div>
          </details>
        })}
        {conditions.players.length < 4 && <button type="button" className="secondary-button" onClick={() => patch("players", [...conditions.players, structuredClone(conditions.players[conditions.players.length - 1])])}><Plus size={14} />添加玩家</button>}
      </details>
      <details className="condition-section" open><summary>诅咒与商店推导</summary>
        <label>诅咒模式<select aria-label="诅咒模式" value={conditions.curse_mode} onChange={event => patch("curse_mode", event.target.value)}><option value="auto">自动推演</option><option value="override">强制覆盖</option></select></label>
        {conditions.curse_mode === "override" && <div className="curse-grid">{CURSES.map(([name, bit]) => <label className="check-row" key={name}><input type="checkbox" checked={!!(conditions.level_curses & bit)} onChange={event => patch("level_curses", event.target.checked ? conditions.level_curses | bit : conditions.level_curses & ~bit)} /><CurseIcon bit={bit} name={name} /><span>{name}</span></label>)}</div>}
        {derived && <div className="derived-panel"><div className="derived-curse-heading"><strong>{derived.curse_mode === "auto" ? "自动推导诅咒" : "强制覆盖诅咒"} · 位掩码 {derived.curse_mask}</strong><div className="derived-curse-list">{CURSES.filter(([, bit]) => derived.curse_mask & bit).map(([name, bit]) => <span key={name}><CurseIcon bit={bit} name={name} />{name}</span>)}{derived.curse_mask === 0 && <span>无诅咒</span>}</div></div><small>{derived.curses ? `原生核对值 ${derived.curses.native} · ${derived.curses.matched ? "一致" : "不一致"}` : loading ? "正在执行原生核对，完成后更新" : "独立推导已更新，等待本次原生核对"}</small><span>有效商店升级位 {derived.shop.mask} · {`${derived.shop.coop + 1} 名玩家`}</span><small>{derived.shop_comparison ? `原生核对升级位 ${derived.shop_comparison.native_upgrade_mask} · 最终商店配置 ${derived.shop_comparison.native_subtypes.join(", ") || "无"} · ${derived.shop_comparison.matched ? "一致" : "存在差异"}` : "商店掩码与最终等级将在本次原生核对后显示"}</small></div>}
        <label>商店升级来源<select value={conditions.shop_mode || "auto"} onChange={event => patch("shop_mode", event.target.value)}><option value="auto">自动推导（成就 151–154 与特殊存档分支）</option><option value="override">强制覆盖（研究用）</option></select></label>
        <span className="field-label">{conditions.shop_mode === "override" ? "手动升级位" : "实时推导升级位（生成后显示原生核对）"}</span><div className="inline-options">{[0, 1, 2, 3].map(bit => <label className="check-row" key={bit}><input type="checkbox" disabled={conditions.shop_mode !== "override"} checked={!!((conditions.shop_mode === "override" ? conditions.shop_upgrade_mask : derived?.shop.mask || 0) & (1 << bit))} onChange={event => patch("shop_upgrade_mask", event.target.checked ? conditions.shop_upgrade_mask | (1 << bit) : conditions.shop_upgrade_mask & ~(1 << bit))} /><GameIcon src={catalog.achievements[151 + bit]?.icon} name={catalog.achievements[151 + bit]?.name || `商店升级 ${bit + 1}`} size={20} />Lv.{bit + 1}</label>)}</div>
        <details className="raw-state"><summary>诅咒规则明细</summary><p>默认概率为 Normal 1/80、Hard 1/40；后续档位会覆盖前档。成就状态由上方成就列表自动推导。</p>
          <div className="curse-rule"><GameIcon src={catalog.achievements[4]?.icon} name="子宫" size={24} /><span>子宫（成就 4）<small>已解锁时：Normal 1/30，Hard 1/20 · 当前{conditions.all_achievements || conditions.achievements.includes(4) ? "已解锁" : "未解锁"}</small></span></div>
          <div className="curse-rule"><GameIcon src={catalog.achievements[33]?.icon} name="一切都糟透了" size={24} /><span>一切都糟透了（成就 33）<small>Normal 1/10，Hard 1/6，并允许第一层判定 · 当前{conditions.all_achievements || conditions.achievements.includes(33) ? "已解锁" : "未解锁"}</small></span></div>
          <div className="curse-rule"><GameIcon src={catalog.achievements[383]?.icon} name="恶魔交易" size={24} /><span>恶魔交易<small>任意次数大于零时：Normal 1/5、Hard 1/3；额外本地玩家也进入这一档。</small></span></div>
          <label>恶魔交易次数<input type="number" min="0" step="1" value={conditions.curse_gate_2fc ?? derived?.devil_deal_count ?? ""} onChange={event => patch("curse_gate_2fc", event.target.value === "" ? undefined : numberValue(event.target.value))} /><small>留空按成就 142／376／383 推断最低值 20／25／50；输入真实存档计数可覆盖。</small></label>
          <label>每日挑战规则编号<input type="number" min="0" step="1" value={conditions.daily_challenge_id} onChange={event => patch("daily_challenge_id", numberValue(event.target.value))} /><small>0 表示非每日挑战。这是每日运行规则，不是普通挑战编号：18 禁止随机诅咒，37 附加 Lost、Unknown、Blind。</small></label>
        </details>
      </details>
      <details className="condition-section"><summary>历史、联机与任务状态</summary>
        <div className="form-grid"><label>已进入宝箱房<input type="number" min="0" value={conditions.treasure_rooms_visited} onChange={event => patch("treasure_rooms_visited", numberValue(event.target.value))} /></label><label>跳过宝箱房（门状态研究）<input type="number" min="0" value={conditions.treasure_rooms_skipped} onChange={event => patch("treasure_rooms_skipped", numberValue(event.target.value))} /></label><label>胜利圈数<input type="number" min="0" value={conditions.victory_laps} onChange={event => patch("victory_laps", numberValue(event.target.value))} /></label></div>
        <small className="condition-help">“已进入宝箱房”影响星象房概率；“跳过宝箱房”计数只在原生离屏门状态分支设置 +0x58 的 0x10 标记，不改变当前拓扑或房间配置，门状态尚未纳入地图差分。</small>
        <label className="check-row"><input type="checkbox" checked={conditions.book_picked_up} onChange={event => patch("book_picked_up", event.target.checked)} /><span>本局已拾取过书籍<small>原生 Game+0x26558 第 8 位；影响图书馆的补充放置判定，不等于持有某一本书。</small></span></label>
        <label className="check-row"><input type="checkbox" checked={conditions.planetarium_unlocked ?? (conditions.all_achievements || conditions.achievements.includes(406))} onChange={event => patch("planetarium_unlocked", event.target.checked)} />星象房已解锁（默认按成就 406 推导）</label>
        <label className="check-row"><input type="checkbox" checked={conditions.planetarium_history_blocked} onChange={event => patch("planetarium_history_blocked", event.target.checked)} />屏蔽星象房历史加成</label>
        <label className="check-row"><input type="checkbox" checked={conditions.strange_door_unlocked ?? (conditions.all_achievements || conditions.achievements.includes(635))} onChange={event => patch("strange_door_unlocked", event.target.checked)} /><GameIcon src={catalog.achievements[635]?.icon} name="奇异之门" size={24} /><span>奇异之门已解锁（成就 635）<small>影响 Depths II 的入口阻挡格和后半章 Fool Room 替换；挑战还需按挑战记录的角色类型判定。默认随成就推导。</small></span></label>
        <label className="check-row"><input type="checkbox" checked={conditions.forgotten_unlocked ?? (conditions.all_achievements || conditions.achievements.includes(390))} onChange={event => patch("forgotten_unlocked", event.target.checked)} /><GameIcon src={catalog.achievements[390]?.icon} name="被遗忘者" size={24} /><span>被遗忘者已解锁（成就 390）<small>影响 Dark Room 的 Grave Room：解锁后从原生 variant 3–9 池选择，未解锁时固定 variant 3。默认随成就推导。</small></span></label>
        <label className="check-row"><input type="checkbox" checked={conditions.networked_run} onChange={event => patch("networked_run", event.target.checked)} /><span>联机运行<small>启用联机状态与解锁覆盖规则；额外本地玩家仍单独计算，不与本地合作混淆。</small></span></label>
        <label className="check-row"><input type="checkbox" checked={conditions.quest_path} onChange={event => patch("quest_path", event.target.checked)} /><span>替代路线任务路径<small>仅控制原生 0x10000 这一位；不再要求输入十六进制状态位。</small></span></label>
        <details className="raw-state"><summary>此前楼层已生成的小 Boss</summary><p>原生在放置成功时写入 Game+0x26558，即使该次拓扑后来失败也保留。自动模式逐层重放放置事件；强制覆盖用于补充整局临时状态。</p>
          <label>小 Boss 历史来源<select aria-label="小 Boss 历史来源" value={conditions.miniboss_history_mode} onChange={event => patchMany({ miniboss_history_mode: event.target.value, ...(event.target.value === "auto" ? { seen_minibosses: [] } : {}) })}><option value="auto">自动重放历史路线</option><option value="override">强制覆盖历史位图</option></select></label>
          {conditions.miniboss_history_mode === "auto" ? <>
            <label>历史路线（控制台编号，空格分隔）<input key={`${conditions.stage}:${conditions.stage_type}:${conditions.history_route?.join(",") ?? derived?.miniboss_replay?.route?.join(",") ?? "pending"}`} className="text-input mono" defaultValue={(conditions.history_route ?? derived?.miniboss_replay?.route ?? []).join(" ")} placeholder="例如 1 2b 3b" onBlur={event => {
              const route = event.target.value.trim() ? event.target.value.trim().split(/[，,\s]+/).filter(Boolean) : []
              patchMany({ history_route: route, boss_history: undefined, seen_bosses: [], temporary_bosses: [] })
            }} /></label>
            <div className="boss-history-tools"><button type="button" className="secondary-button" onClick={() => patchMany({ history_route: undefined, boss_history: undefined, seen_bosses: [], temporary_bosses: [] })}>恢复默认路线推断</button><small>留空并应用表示此前没有经过任何楼层。</small></div>
            {derived?.miniboss_replay && <div className="miniboss-replay"><strong>进入本层的历史位图 0x{derived.miniboss_input.toString(16).toUpperCase()}</strong>{derived.miniboss_replay.floors.map(floor => <div className="curse-rule" key={`${floor.stage}:${floor.stage_type}`}><MiniBossIcon name={floor.names.join("、") || "无新增"} /><span><strong>{floor.code}</strong><small>{floor.names.length ? floor.names.map((name, index) => `${name}（subtype ${floor.subtypes[index]}）`).join("、") : "没有新增小 Boss 历史"} · 输出位图 0x{floor.output_mask.toString(16).toUpperCase()}</small></span></div>)}{derived.miniboss_replay.floors.length === 0 && <small>当前路线没有先前楼层，输入位图为 0。</small>}<small>{derived.miniboss_history_input ? `原生接收的输入位图 0x${derived.miniboss_history_input.native.toString(16).toUpperCase()} · ${derived.miniboss_history_input.matched ? "一致" : "不一致"}` : "输入位图将在本次原生核对后显示"}</small><small>{derived.miniboss_replay.assumption}</small></div>}
          </> : <div className="curse-grid">{MINIBOSS_HISTORY.map(([ident, name, bit]) => <label className="check-row" key={ident}><input type="checkbox" checked={conditions.seen_minibosses.includes(ident)} onChange={event => patch("seen_minibosses", event.target.checked ? [...conditions.seen_minibosses, ident] : conditions.seen_minibosses.filter(value => value !== ident))} /><MiniBossIcon name={name} /><span>{name}<small>配置 subtype {ident} · 历史位 {bit}</small></span></label>)}</div>}
          {derived?.miniboss_history && <small>本层生成后的历史状态：独立实现与原生{derived.miniboss_history.matched ? "一致" : "不一致"}。</small>}
        </details>
      </details>
      <BossHistory conditions={conditions} patchMany={patchMany} />
      {(error || verification?.reason) && <div className="form-error" role="alert">{error || verification?.reason}</div>}
      <button className="generate-button" type="submit" disabled={loading || !canGenerate}><Play size={17} />{loading ? "正在生成并验证…" : "生成并验证"}</button>
    </form>
    <details className="coverage-note"><summary>验证范围</summary><p>每次生成都会由独立实现计算地图，再自动执行原生核对，无需选择验证方式。普通楼层、Greed、Blue Womb、Home 与挑战按当前已验证分支提供；逐层临时状态、多人第二物品组、实体初始化和 Repentance 完整旧版仍不完整。恶魔／天使房 0x10 与离屏门 +0x58 状态尚未纳入通过条件，会以 untracked_flag_diff 等形式单独记录，不冒充完成。</p></details>
  </aside>
}
