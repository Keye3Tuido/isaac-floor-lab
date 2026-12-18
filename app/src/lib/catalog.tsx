import { useState } from "react"

export function GameIcon({ src, name, size = 24 }: { src?: string; name: string; size?: number }) {
  const [failedSrc, setFailedSrc] = useState<string | null>(null)
  if (!src || failedSrc === src) return <span className="icon-missing" style={{ width: size, height: size }} title={`${name}：请配置原始图标`} aria-label={`${name}：图标未配置`}>—</span>
  return <img className="game-icon" src={src} width={size} height={size} title={name} alt={`${name} 游戏图标`} onError={() => setFailedSrc(src)} />
}

const FRAMES: Record<string, [number, number]> = { heart: [64, 48], coin: [80, 48], key: [96, 48], bomb: [112, 48] }
export function ResourceIcon({ kind, size = 22 }: { kind: keyof typeof FRAMES; size?: number }) {
  const [x, y] = FRAMES[kind]
  return <svg className="minimap-room-icon" width={size} height={size} viewBox={`${x} ${y} 16 16`} aria-label={kind}>
    <image href="/minimap_icons.png" x="0" y="0" width="128" height="160" />
  </svg>
}

export function MiniBossIcon({ name, size = 20 }: { name: string; size?: number }) {
  return <svg className="minimap-room-icon" width={size} height={size} viewBox="0 16 16 16" role="img" aria-label={`${name} 原生小 Boss 地图图标`}>
    <image href="/minimap_icons.png" x="0" y="0" width="128" height="160" />
  </svg>
}

// Actual XCrop/YCrop pairs from hudstats2.anm2, in curses.xml order.
// These are not minimap room icons and are not eight horizontal frames.
const CURSE_FRAMES: Record<number, [number, number]> = {
  1: [16, 0], 2: [32, 0], 4: [0, 0], 8: [0, 16],
  16: [16, 16], 32: [32, 16], 64: [48, 0], 128: [48, 16],
}
export function CurseIcon({ bit, name, size = 20 }: { bit: number; name: string; size?: number }) {
  const [x, y] = CURSE_FRAMES[bit]
  return <svg className="curse-icon" width={size} height={size} viewBox={`${x} ${y} 16 16`} role="img" aria-label={`${name} 原生诅咒图标`} data-curse-bit={bit} data-frame={`${x},${y}`}>
    <image href="/hudstats2.png" x="0" y="0" width="64" height="64" />
  </svg>
}
