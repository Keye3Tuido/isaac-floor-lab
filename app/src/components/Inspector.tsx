import { useMemo, useState } from "react"
import { ArrowUpRight, Search } from "lucide-react"
import type { EngineResult, FloorEvent, RngEvent, Substitution } from "../types/floor"
import { hex } from "../lib/floor"

type Tab = "events" | "rng" | "state"
type Inspectable = FloorEvent | RngEvent | Substitution

function isRngEvent(item: Inspectable): item is RngEvent {
  return "before" in item && typeof item.before === "number" && "after" in item && typeof item.after === "number"
}

interface Props {
  result: EngineResult
  onLocateRoom: (index: number) => void
}

export function Inspector({ result, onLocateRoom }: Props) {
  const [tab, setTab] = useState<Tab>("events")
  const [query, setQuery] = useState("")
  const [selected, setSelected] = useState<Inspectable | null>(null)
  const events = useMemo(() => result.events.filter(event => !query || JSON.stringify(event).toLowerCase().includes(query.toLowerCase())), [result, query])
  const rngEvents = useMemo(() => result.rng_events.filter(event => !query || JSON.stringify(event).toLowerCase().includes(query.toLowerCase())), [result, query])
  const substitutions = useMemo(() => result.substitutions.filter(event => !query || JSON.stringify(event).toLowerCase().includes(query.toLowerCase())), [result, query])
  const list: Inspectable[] = tab === "events" ? events.slice(-300).reverse() : tab === "rng" ? rngEvents.slice(-300).reverse() : substitutions.slice().reverse()
  const locate = (item: Inspectable) => {
    if (!("name" in item)) return
    const room = (item as FloorEvent).room as { x?: number; y?: number } | undefined
    if (!room) return
    const target = (result.descriptor_rooms || result.topology.rooms).find(candidate => candidate.x === room.x && candidate.y === room.y)
    if (target) onLocateRoom(target.index)
  }
  return <aside className="inspector-panel">
    <div className="panel-heading">
      <div><span className="section-label">NATIVE INSPECTOR</span><h2>生成检查器</h2></div>
      <span className="engine-badge">{result.engine === "native" ? "x86" : "PY"}</span>
    </div>
    <div className="inspector-tabs" role="tablist" aria-label="检查器类别">
      {([["events", "调用"], ["rng", "随机流"], ["state", "外部状态"]] as const).map(([value, label]) =>
        <button key={value} role="tab" aria-selected={tab === value} className={tab === value ? "tab-active" : ""} onClick={() => { setTab(value); setSelected(null) }}>{label}</button>)}
    </div>
    <label className="search-field"><Search size={14} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="地址、函数、种子或配置…" aria-label="筛选生成轨迹" /></label>
    <div className="inspector-content">
      <div className="event-list" aria-label={`${list.length} 条轨迹`}>
        {list.map((item, index) => {
          const isRng = isRngEvent(item)
          const name = isRng ? item.stream : item.name
          const phase = "phase" in item ? item.phase : isRng ? "write" : "query"
          return <button key={`${tab}-${index}`} className={`event-row ${selected === item ? "event-selected" : ""}`} onClick={() => setSelected(item)} onDoubleClick={() => locate(item)}>
            <span className={`event-phase phase-${phase}`}>{phase}</span>
            <span className="event-name">{name}</span>
            <span className="event-address">{hex("site" in item && typeof item.site === "number" ? item.site : "address" in item ? item.address : undefined)}</span>
            {"result" in item && item.result !== undefined && <span className="event-result">{typeof item.result === "number" ? hex(item.result) : String(item.result)}</span>}
            {isRng && <span className="event-result">{hex(item.after)}</span>}
          </button>
        })}
        {!list.length && <div className="empty-state">{tab === "rng" ? "当前没有随机流记录；请检查输入或切换引擎。" : "没有符合筛选条件的记录。"}</div>}
      </div>
      <section className={`event-detail ${selected ? "detail-visible" : ""}`} aria-live="polite">
        {selected ? <>
          <div className="detail-heading"><strong>{isRngEvent(selected) ? selected.stream : selected.name}</strong><button className="icon-button" onClick={() => locate(selected)} title="定位对应房间" aria-label="定位对应房间"><ArrowUpRight size={15} /></button></div>
          {isRngEvent(selected) && <div className="rng-change"><span>{hex(selected.before)}</span><span>→</span><strong>{hex(selected.after)}</strong></div>}
          {"return_address" in selected && selected.return_address !== undefined && <div className="detail-line"><span>返回地址</span><code>{hex(selected.return_address)}</code></div>}
          {"args" in selected && selected.args && <div className="detail-line"><span>实参</span><code>{selected.args.slice(0, 6).map(value => hex(value)).join("  ")}</code></div>}
          <details open><summary>原始记录</summary><pre>{JSON.stringify(selected, null, 2)}</pre></details>
        </> : <div className="detail-placeholder">选择一条记录查看参数、原生地址与返回值。双击可定位已写入的房间。</div>}
      </section>
    </div>
    <div className="inspector-footer">事件 {result.events.length} · RNG {result.rng_events.length} · 状态替代 {result.substitutions.length}</div>
  </aside>
}
