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
