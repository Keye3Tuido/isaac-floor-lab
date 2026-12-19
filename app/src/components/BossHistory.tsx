import { useCallback, useEffect, useRef, useState } from "react"
import { RotateCcw } from "lucide-react"
import type { BossHistoryResponse, GenerationConditions } from "../types/floor"
import { GameIcon } from "../lib/catalog"

interface Props {
  conditions: GenerationConditions
  patchMany: (values: Record<string, unknown>) => void
}

export function BossHistory({ conditions, patchMany }: Props) {
  const [data, setData] = useState<BossHistoryResponse | null>(null)
  const [selections, setSelections] = useState<Record<string, number[]>>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState("")
  const [reload, setReload] = useState(0)
  const conditionsRef = useRef(conditions)
  const patchRef = useRef(patchMany)
  conditionsRef.current = conditions
  patchRef.current = patchMany
  const commit = useCallback((history: Record<string, number[]>) => {
    const normalized = Object.fromEntries(Object.entries(history).map(([stage, ids]) => [stage, [...new Set(ids)].sort((a, b) => a - b)]))
    const seen = [...new Set(Object.values(normalized).flat())].sort((a, b) => a - b)
    setSelections(normalized)
    patchRef.current({ boss_history: normalized, seen_bosses: seen, temporary_bosses: [] })
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      setLoading(true)
      try {
        const response = await fetch("/api/boss-history", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(conditionsRef.current), signal: controller.signal,
        })
        const result = await response.json() as BossHistoryResponse & { error?: string }
        if (!response.ok || result.error) throw new Error(result.error || "Boss 历史推断失败")
        setData(result)
        setSelections(result.history)
        setError("")
        if (Object.keys(conditionsRef.current.boss_history || {}).length === 0) commit(result.history)
      } catch (reason) {
        if (!controller.signal.aborted) {
          setData(null)
          setError(reason instanceof Error ? reason.message : String(reason))
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false)
      }
    }, 250)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [conditions.seed, conditions.stage, conditions.stage_type, conditions.all_achievements,
      conditions.achievements, conditions.seed_effects, conditions.players.length,
      conditions.networked_run, conditions.daily_challenge_id, conditions.history_route, reload, commit])

  const selectedCount = Object.values(selections).reduce((sum, ids) => sum + ids.length, 0)
  return <details className="condition-section boss-history-section">
    <summary>逐层 Boss 历史 <small>{selectedCount} 个已见 · 不含当前层</small></summary>
    <div className="boss-history-tools">
      <button type="button" className="secondary-button" disabled={!data || loading} onClick={() => data && commit(data.default_history)}><RotateCcw size={13} />恢复默认推断</button>
      <button type="button" className="secondary-button" disabled={loading} onClick={() => { patchMany({ boss_history: undefined, seen_bosses: [], temporary_bosses: [] }); setReload(value => value + 1) }}>清除手动历史</button>
    </div>
    {loading && <small>正在按种子与当前分支推断…</small>}
    {error && <div className="form-error" role="alert">{error}</div>}
    {data?.floors.map(floor => {
      const selected = selections[String(floor.stage)] ?? floor.selected
      const selectedNames = floor.candidates.filter(candidate => selected.includes(candidate.id)).map(candidate => candidate.name)
      return <details className="boss-floor" key={`${floor.stage}:${floor.stage_type}`}>
        <summary><span className="mono">{floor.code}</span><span>{selectedNames.join("、") || "未选择 Boss"}</span><small>{floor.candidates.length} 种可能</small></summary>
        {floor.double_trouble_requires_selection && <small className="field-warning">默认结果为双人 Boss，请按实际遭遇多选。</small>}
        <div className="boss-candidate-grid">{floor.candidates.map(candidate => <label className={`boss-candidate ${selected.includes(candidate.id) ? "boss-candidate-selected" : ""}`} key={candidate.id}>
          <input type="checkbox" checked={selected.includes(candidate.id)} aria-label={`选择楼层 ${floor.code} Boss ${candidate.id} ${candidate.name}`} onChange={() => {
            const next = selected.includes(candidate.id) ? selected.filter(id => id !== candidate.id) : [...selected, candidate.id]
            commit({ ...selections, [String(floor.stage)]: next })
          }} />
          <GameIcon src={candidate.icon} name={candidate.name} size={48} />
          <span><strong>{candidate.name}</strong><small>ID {candidate.id}{floor.default_selected.includes(candidate.id) && " · 默认推断"}</small></span>
        </label>)}</div>
      </details>
    })}
    {data && <small className="condition-help">{data.assumption}</small>}
    {data && data.missing_icons.length > 0 && <small className="field-warning">以下 Boss ID 的原生肖像未配置：{data.missing_icons.join(", ")}</small>}
    {data && data.floors.length === 0 && <p className="condition-help">当前是第一层，没有更早的 Boss 历史。</p>}
  </details>
}
