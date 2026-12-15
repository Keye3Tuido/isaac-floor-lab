import { useEffect, useState } from "react"
import type { CatalogData } from "../types/floor"

export function useCatalog() {
  const [catalog, setCatalog] = useState<CatalogData | null>(null)
  const [error, setError] = useState("")
  useEffect(() => {
    fetch("/api/catalog").then(async response => {
      const data = await response.json()
      if (!response.ok || data.error) throw new Error(data.error || "目录加载失败")
      setCatalog(data)
    }).catch(reason => setError(String(reason)))
  }, [])
  return { catalog, error }
}

export function GameIcon({ src, name, size = 24 }: { src?: string; name: string; size?: number }) {
  const [failed, setFailed] = useState(false)
  useEffect(() => setFailed(false), [src])
  if (!src || failed) return <span className="icon-missing" style={{ width: size, height: size }} title={`${name}：请配置原始图标`} aria-label={`${name}：图标未配置`}>—</span>
  return <img className="game-icon" src={src} width={size} height={size} title={name} alt={`${name} 游戏图标`} onError={() => setFailed(true)} />
}

const FRAMES: Record<string, [number, number]> = { heart: [64, 48], coin: [80, 48], key: [96, 48], bomb: [112, 48] }
export function ResourceIcon({ kind, size = 22 }: { kind: keyof typeof FRAMES; size?: number }) {
  const [x, y] = FRAMES[kind]
  return <svg className="minimap-room-icon" width={size} height={size} viewBox={`${x} ${y} 16 16`} aria-label={kind}>
    <image href="/minimap_icons.png" x="0" y="0" width="128" height="160" />
  </svg>
}
