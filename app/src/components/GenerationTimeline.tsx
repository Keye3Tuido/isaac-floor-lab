import { Pause, Play, StepBack, StepForward } from "lucide-react"
import type { EngineResult } from "../types/floor"

interface Props {
  result: EngineResult
  selected: number
  onSelect: (index: number) => void
  playing: boolean
  onTogglePlay: () => void
}

export function GenerationTimeline({ result, selected, onSelect, playing, onTogglePlay }: Props) {
  const accepted = result.events.filter(event => event.name === "PlaceSpecialRooms" && event.phase === "return")
  const count = result.attempts.length
  return <section className="timeline-panel" aria-label="生成过程时间轴">
    <div className="timeline-header">
      <div><span className="section-label">GENERATION TIMELINE</span><strong>生成尝试</strong></div>
      <div className="transport-controls">
        <button className="icon-button" onClick={() => onSelect(Math.max(0, selected - 1))} disabled={!count || selected <= 0} aria-label="上一次尝试"><StepBack size={16} /></button>
        <button className="icon-button primary-icon" onClick={onTogglePlay} disabled={!count} aria-label={playing ? "暂停生成过程" : "播放生成过程"}>{playing ? <Pause size={16} /> : <Play size={16} />}</button>
        <button className="icon-button" onClick={() => onSelect(Math.min(count - 1, selected + 1))} disabled={!count || selected >= count - 1} aria-label="下一次尝试"><StepForward size={16} /></button>
      </div>
      <span className="timeline-count">{count ? selected + 1 : 0} / {count}</span>
    </div>
    <div className="timeline-track">
      {result.attempts.map((attempt, index) => {
        const rooms = Array.isArray(attempt) ? attempt : attempt.rooms
        const large = rooms.filter(room => room.shape !== 1).length
        const deadEnds = rooms.filter(room => room.dead_end).length
        const isAccepted = result.engine === "independent" ? index === count - 1 : accepted[index]?.result !== 0
        return <button key={index} className={`attempt ${index === selected ? "attempt-active" : ""}`} onClick={() => onSelect(index)}>
          <span className="attempt-number">TRY {String(index + 1).padStart(2, "0")}</span>
          <span className={`attempt-status ${isAccepted ? "status-ok" : "status-retry"}`}>{isAccepted ? "接受" : "重试"}</span>
          <span>{rooms.length} 房间</span><span>{large} 大房</span><span>{deadEnds} 末端</span>
        </button>
      })}
      {!count && <div className="empty-state">尚无生成尝试。</div>}
    </div>
    <div className="timeline-footer">
      <span>点击尝试切换地图</span><span>原生函数与配置调用在右侧检查器中展开</span>
    </div>
  </section>
}
