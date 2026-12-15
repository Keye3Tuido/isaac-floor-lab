import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import { Activity, AlertTriangle, CheckCircle2, Download, GitCompare, Network, Play } from "lucide-react"
import { ConditionPanel } from "./components/ConditionPanel"
import { FloorMap } from "./components/FloorMap"
import { GenerationTimeline } from "./components/GenerationTimeline"
import { Inspector } from "./components/Inspector"
import type { DerivedState, Engine, GenerationConditions, GenerationResponse, Verification } from "./types/floor"
import { DEFAULT_CONDITIONS, attemptRooms, downloadJson, firstDifference, hex, stageName } from "./lib/floor"
import "./App.css"

export default function App() {
  const [conditions, setConditions] = useState<GenerationConditions>(DEFAULT_CONDITIONS)
  const [response, setResponse] = useState<GenerationResponse | null>(null)
  const [derived, setDerived] = useState<DerivedState | null>(null)
  const [verification, setVerification] = useState<Verification | null>(null)
  const [shownEngine, setShownEngine] = useState<Engine>("independent")
  const [selectedAttempt, setSelectedAttempt] = useState(-1)
  const [selectedRoom, setSelectedRoom] = useState(0)
  const [showConnections, setShowConnections] = useState(true)
  const [showHidden, setShowHidden] = useState(true)
  const [descriptorMode, setDescriptorMode] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const requestId = useRef(0)
  const conditionsRef = useRef(conditions)
  conditionsRef.current = conditions

  const generate = useCallback(async () => {
    const id = ++requestId.current
    const body = JSON.stringify(conditions)
    setLoading(true); setError(""); setPlaying(false)
    try {
      const reply = await fetch("/api/generate", { method: "POST", headers: { "Content-Type": "application/json" }, body })
      const data = await reply.json() as GenerationResponse & { error?: string }
      if (!reply.ok || data.error) throw new Error(data.error || `生成接口返回 ${reply.status}`)
      if (id !== requestId.current || body !== JSON.stringify(conditionsRef.current)) return
      setResponse(data); setDerived(data.derived); setVerification(data.verification)
      setShownEngine("independent")
      setSelectedAttempt(Math.max(0, data.independent.attempts.length - 1)); setSelectedRoom(0)
    } catch (reason) {
      if (id === requestId.current && body === JSON.stringify(conditionsRef.current)) setError(reason instanceof Error ? reason.message : String(reason))
    } finally {
      if (id === requestId.current) setLoading(false)
    }
  }, [conditions])

  useEffect(() => {
    setResponse(null)
    setVerification(null)
    const timer = window.setTimeout(() => void generate(), 750)
    return () => window.clearTimeout(timer)
  }, [generate])

  useEffect(() => {
    const controller = new AbortController()
    const body = JSON.stringify(conditions)
    setDerived(null)
    const timer = window.setTimeout(async () => {
      try {
        const response = await fetch("/api/derive", { method: "POST", headers: { "Content-Type": "application/json" }, body, signal: controller.signal })
        const data = await response.json()
        if (data.error) throw new Error(data.error)
        if (body === JSON.stringify(conditionsRef.current)) setDerived(data)
      } catch (reason) {
        if (!controller.signal.aborted) setDerived(null)
      }
    }, 120)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [conditions])

  const result = response?.[shownEngine] || response?.independent || null
  const hasDescriptors = !!result && (result.descriptor_rooms?.length ?? 0) > result.topology.rooms.length
  const rooms = result && descriptorMode && hasDescriptors ? result.descriptor_rooms! : result ? attemptRooms(result, selectedAttempt) : []
  const difference = useMemo(() => response?.native ? firstDifference(response.native, response.independent) : null, [response])
  const seedText = response?.seed_text ?? derived?.seed_text ?? conditions.seed
  const stageSeed = response?.stage_seed ?? derived?.stage_seed

  useEffect(() => { setDescriptorMode(hasDescriptors) }, [response, shownEngine])
  useEffect(() => {
    if (!playing || !result || !result.attempts.length) return
    const timer = window.setInterval(() => {
      setSelectedAttempt(current => {
        if (current >= result.attempts.length - 1) { setPlaying(false); return current }
        return current + 1
      })
    }, 900)
    return () => window.clearInterval(timer)
  }, [playing, result])

  const switchEngine = (value: Engine) => {
    if (value === "native" && !response?.native) return
    setShownEngine(value)
    if (response?.[value]) setSelectedAttempt(response[value].attempts.length - 1)
    setSelectedRoom(0); setPlaying(false)
  }
  const selectAttempt = (index: number) => { setSelectedAttempt(index); setDescriptorMode(index < 0 && hasDescriptors) }
  const status = verification?.status === "matched" ? "NATIVE MATCH" : verification?.status === "mismatch" ? "DIFF FOUND" : verification?.status === "error" ? "VERIFY ERROR" : verification?.status === "unavailable" ? "NO NATIVE" : loading ? "VERIFYING" : result ? "GENERATED" : "STANDBY"

  return <div className="workbench">
    <header className="app-header">
      <div className="brand-block"><div className="brand-mark" aria-hidden="true"><Network size={22} /></div><div><h1>ISAAC FLOOR LAB</h1><p>独立生成 · 原生验证</p></div></div>
      <div className="seed-readout"><span>RUN SEED</span><strong>{seedText}</strong><code>{stageSeed !== undefined ? `STAGE ${hex(stageSeed)}` : " awaiting input"}</code></div>
      <div className="header-actions"><span className={`live-state ${loading ? "state-loading" : ""}`}><span className="live-dot" />{status}</span><button className="secondary-button" onClick={() => response && downloadJson(response, `floor-${seedText.replace(" ", "-")}.json`)} disabled={!response}><Download size={15} />导出轨迹</button><button className="primary-button" onClick={() => void generate()} disabled={loading}><Play size={15} />生成并验证</button></div>
    </header>
    <div className="status-strip"><span><Activity size={13} />{response?.native?.binary?.version || "Repentance+ · 待原生版本验证"}</span><span>{result?.coverage || "输入条件后自动执行生成与验证"}</span><span className="status-right">LOCAL / NO GAME PROCESS</span></div>
    <main className="workspace-grid">
      <ConditionPanel conditions={conditions} setConditions={setConditions} onGenerate={() => void generate()} loading={loading} error={error} derived={derived} verification={verification} />
      <section className="map-workspace">
        <div className="map-toolbar"><div className="map-title"><span className="section-label">FLOOR TOPOLOGY</span><h2>{response?.floor_name || stageName(conditions.stage, conditions.stage_type)}</h2></div>
          {hasDescriptors && <div className="engine-switch"><button className={!descriptorMode ? "switch-active" : ""} onClick={() => setDescriptorMode(false)}>主拓扑</button><button className={descriptorMode ? "switch-active" : ""} onClick={() => setDescriptorMode(true)}>完整描述符</button></div>}
          {response?.native && <div className="engine-switch"><button className={shownEngine === "independent" ? "switch-active" : ""} onClick={() => switchEngine("independent")}>独立生成</button><button className={shownEngine === "native" ? "switch-active" : ""} onClick={() => switchEngine("native")}>原生验证</button></div>}
          <label className="map-option"><input type="checkbox" checked={showConnections} onChange={event => setShowConnections(event.target.checked)} />连接</label><label className="map-option"><input type="checkbox" checked={showHidden} onChange={event => setShowHidden(event.target.checked)} />隐藏房</label>
        </div>
        <div className="map-metrics"><span><strong>{rooms.length}</strong> {descriptorMode && hasDescriptors ? "描述符" : "房间"}</span><span><strong>{rooms.filter(room => room.shape !== 1).length}</strong> 大房</span><span><strong>{result?.attempts.length ?? 0}</strong> 尝试</span><span><strong>{result?.rng_events.length ?? 0}</strong> RNG 写入</span></div>
        {verification && <div className={`difference-banner ${verification.status === "matched" ? "difference-none" : "difference-found"}`}>
          {verification.status === "matched" ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
          <span>{verification.status === "matched" ? "原生拓扑、描述符及每次尝试一致；不代表所有玩法条件均已覆盖。" : verification.status === "mismatch" ? "原生验证存在差异，请检查派生条件与调用记录。" : verification.reason || "原生验证不可用。"}</span>
          {difference && <GitCompare size={16} />}
        </div>}
        <div className={`map-content ${loading ? "map-loading" : ""}`} aria-busy={loading}>
          <FloorMap rooms={rooms} selected={selectedRoom} onSelect={setSelectedRoom} showConnections={showConnections} showHidden={showHidden} mode={response?.conditions.mode || 0} />
          {loading && <div className="loading-overlay"><span className="loading-ring" /><strong>独立生成中，随后执行原生验证</strong><span>派生条件会保留待验证标记</span></div>}
          {!loading && !result && <div className="loading-overlay"><strong>输入条件并生成楼层</strong><span>地图与执行轨迹将在这里展开</span></div>}
        </div>
        {result && <GenerationTimeline result={result} selected={selectedAttempt} onSelect={selectAttempt} playing={playing} onTogglePlay={() => { if (selectedAttempt >= result.attempts.length - 1) setSelectedAttempt(0); setPlaying(!playing) }} />}
      </section>
      {result ? <Inspector result={result} onLocateRoom={setSelectedRoom} /> : <aside className="inspector-panel inspector-empty"><Network size={28} /><h2>尚未生成轨迹</h2><p>函数调用、配置选择、随机流及状态替代将在这里显示。</p></aside>}
    </main>
    <footer className="app-footer"><span>原生执行仅用于本机副本的研究与差分验证</span>{response?.native?.binary && <code>SHA256 {response.native.binary.sha256.slice(0, 16)}…</code>}<span>地图优先 · 统计仅作验收</span></footer>
  </div>
}
