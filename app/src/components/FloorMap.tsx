import type { FloorRoom } from "../types/floor"
import { KIND_LABELS } from "../lib/floor"

const SHAPES: Record<number, [number, number][]> = {
  1: [[0, 0]], 2: [[0, 0]], 3: [[0, 0]], 4: [[0, 0], [0, 1]], 5: [[0, 0], [0, 1]],
  6: [[0, 0], [1, 0]], 7: [[0, 0], [1, 0]], 8: [[0, 0], [1, 0], [0, 1], [1, 1]],
  9: [[1, 0], [0, 1], [1, 1]], 10: [[0, 0], [0, 1], [1, 1]],
  11: [[0, 0], [1, 0], [1, 1]], 12: [[0, 0], [1, 0], [0, 1]],
}
const DIMENSIONS: Record<number, [number, number]> = {
  1: [1, 1], 2: [1, 1], 3: [1, 1], 4: [1, 2], 5: [1, 2], 6: [2, 1], 7: [2, 1],
  8: [2, 2], 9: [2, 2], 10: [2, 2], 11: [2, 2], 12: [2, 2],
}
// First-frame coordinates from the original minimap_icons.anm2.
const ICONS: Record<number, [number, number]> = {
  2: [0, 0], 7: [16, 0], 8: [32, 0], 12: [48, 0], 4: [64, 0],
  15: [80, 0], 14: [96, 0], 21: [112, 0], 6: [0, 16], 5: [16, 16],
  11: [32, 16], 17: [48, 16], 10: [64, 16], 13: [80, 16], 9: [96, 16],
  20: [112, 16], 18: [0, 32], 19: [16, 32], 24: [64, 32], 29: [0, 128],
}

function RoomIcon({ room, greed }: { room: FloorRoom; greed: boolean }) {
  let position = ICONS[room.config?.type ?? 1]
  if (room.why === "mirror" || room.why === "white_fire") position = [32, 144]
  if (room.why === "knife" || room.why === "quest_path") position = [48, 144]
  if (room.config?.type === 4 && greed) position = [48, 32]
  if (!position) return null
  return <svg className="minimap-room-icon" x={centerOf(room)[0] - 11} y={centerOf(room)[1] - 11}
    width="22" height="22" viewBox={`${position[0]} ${position[1]} 16 16`} aria-hidden="true">
    <image href="/minimap_icons.png" x="0" y="0" width="128" height="160" />
  </svg>
}

function centerOf(room: FloorRoom): [number, number] {
  const [width, height] = DIMENSIONS[room.shape] || [1, 1]
  return [(room.x + width / 2) * 50, (room.y + height / 2) * 50]
}

interface Props {
  rooms: FloorRoom[]
  selected: number
  onSelect: (index: number) => void
  showConnections: boolean
  showHidden: boolean
  mode?: number
}

export function FloorMap({ rooms, selected, onSelect, showConnections, showHidden, mode = 0 }: Props) {
  const visible = rooms.filter(room => showHidden || !room.invisible)
  const byIndex = new Map(rooms.map(room => [room.index, room]))
  const selectedRoom = byIndex.get(selected)
  return <div className="map-shell">
    <svg className="floor-map" viewBox="-32 -32 710 710" role="img" aria-label="游戏风格楼层小地图，点击房间查看详情">
      <defs>
        <pattern id="small-grid" width="50" height="50" patternUnits="userSpaceOnUse">
          <path d="M 50 0 L 0 0 0 50" fill="none" stroke="var(--map-grid)" strokeWidth="0.65" />
        </pattern>
      </defs>
      <rect x="0" y="0" width="650" height="650" fill="url(#small-grid)" />
      {Array.from({ length: 13 }, (_, index) => <g key={index} className="map-coordinate">
        <text x={index * 50 + 25} y="-9" textAnchor="middle">{index.toString(16).toUpperCase()}</text>
        <text x="-9" y={index * 50 + 29} textAnchor="end">{index.toString(16).toUpperCase()}</text>
      </g>)}
      {showConnections && visible.map(room => {
        const parent = byIndex.get(room.parent_x >= 0 ? rooms.findIndex(candidate => candidate.x === room.parent_x && candidate.y === room.parent_y) : -1)
        if (!parent || parent.index === room.index || (!showHidden && parent.invisible)) return null
        const [x1, y1] = centerOf(parent)
        const [x2, y2] = centerOf(room)
        return <line key={`link-${room.index}`} x1={x1} y1={y1} x2={x2} y2={y2} className="room-link" />
      })}
      {visible.map(room => {
        const kind = room.why === "quest_path" ? "quest_path" : room.grid_index === 84 && room.config?.type === 1 ? "start" : room.kind || "normal"
        return <g key={room.index} className={`map-room room-${kind} ${selected === room.index ? "room-selected" : ""} ${room.invisible ? "room-hidden" : ""} ${room.quest_copy ? "room-quest-copy" : ""}`}
          role="button" tabIndex={0} aria-label={`房间 ${room.index}，${KIND_LABELS[kind] || kind}，坐标 ${room.x}, ${room.y}`}
          onClick={() => onSelect(room.index)} onKeyDown={event => {
            if (event.key === "Enter" || event.key === " ") { event.preventDefault(); onSelect(room.index) }
          }}>
          {(SHAPES[room.shape] || SHAPES[1]).map(([dx, dy]) => <g key={`${dx}-${dy}`}>
            <rect x={(room.x + dx) * 50 + 3} y={(room.y + dy) * 50 + 3} width="44" height="44" rx="3" className="room-fill" />
            <rect x={(room.x + dx) * 50 + 3} y={(room.y + dy) * 50 + 3} width="44" height="44" rx="3" className="room-outline" />
          </g>)}
          <RoomIcon room={room} greed={mode >= 2} />
          {kind === "start" && <path className="player-marker" d={`M ${centerOf(room)[0]} ${centerOf(room)[1] - 8} l 7 15 -7 -3 -7 3 Z`} />}
          {room.dead_end && <circle cx={(room.x + (DIMENSIONS[room.shape]?.[0] || 1)) * 50 - 9} cy={room.y * 50 + 9} r="3" className="dead-end-dot" />}
        </g>
      })}
    </svg>
    <div className="map-selection" aria-live="polite">
      {selectedRoom ? <>
        <span className={`room-type room-type-${selectedRoom.kind || "normal"}`}>{KIND_LABELS[selectedRoom.why === "quest_path" ? "quest_path" : selectedRoom.kind || "normal"] || selectedRoom.kind}</span>
        <strong>#{selectedRoom.index}</strong><span>({selectedRoom.x}, {selectedRoom.y})</span>
        <span>房形 {selectedRoom.shape}</span><span>深度 {selectedRoom.distance}</span>
        {selectedRoom.config && <span>配置 {selectedRoom.config.stage}:{selectedRoom.config.variant} / 子类 {selectedRoom.config.subtype}</span>}
        {selectedRoom.quest_copy && <span>任务复制层</span>}
        {selectedRoom.why && <span>{selectedRoom.why}</span>}
        {selectedRoom.name && <span className="selection-name">{selectedRoom.name}</span>}
      </> : <span>选择一个房间，或从生成轨迹定位。</span>}
    </div>
  </div>
}
