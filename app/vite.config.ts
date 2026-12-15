import path from "path"
import { execFile } from "node:child_process"
import react from "@vitejs/plugin-react"
import { defineConfig, type Plugin } from "vite"
import { inspectAttr } from "kimi-plugin-inspect-react"

const root = path.resolve(__dirname, "..")
const python = process.env.PYTHON || "python"

function jsonRoute(url: string, script: string, args: string[], timeout = 300_000): Plugin {
  return {
    name: `local-${url}`,
    configureServer(server) {
      server.middlewares.use(url, (request, response) => {
        let body = ""
        request.on("data", chunk => {
          body += chunk
          if (body.length > 1_000_000) request.destroy()
        })
        request.on("end", () => {
          const child = execFile(python, [script, ...args], { cwd: root, timeout, maxBuffer: 32 * 1024 * 1024 },
            (error, stdout, stderr) => {
              response.setHeader("Content-Type", "application/json; charset=utf-8")
              response.statusCode = error ? 400 : 200
              response.end(error ? JSON.stringify({ error: stderr || stdout || error.message }) : stdout)
            })
          child.stdin?.end(body || "{}")
        })
      })
    },
  }
}

function floorApi(): Plugin {
  return {
    name: "local-floor-api",
    configureServer(server) {
      server.middlewares.use("/api/generate", (request, response) => {
        let body = ""
        request.on("data", chunk => { body += chunk; if (body.length > 1_000_000) request.destroy() })
        request.on("end", () => {
          const child = execFile(python, [path.join(root, "analysis/generation_service.py"), "--engine", "both"],
            { cwd: root, timeout: 300_000, maxBuffer: 32 * 1024 * 1024 }, (error, stdout, stderr) => {
              response.setHeader("Content-Type", "application/json; charset=utf-8")
              response.statusCode = error ? 400 : 200
              response.end(error ? JSON.stringify({ error: stderr || stdout || error.message }) : stdout)
            })
          child.stdin?.end(body || "{}")
        })
      })
      server.middlewares.use("/api/icon/", (request, response) => {
        const parts = decodeURIComponent(request.url || "").split("/").filter(Boolean)
        if (parts.length !== 2) { response.statusCode = 400; response.end(); return }
        execFile(python, [path.join(root, "analysis/icon_service.py"), parts[0], parts[1]],
          { cwd: root, timeout: 20_000, maxBuffer: 4 * 1024 * 1024, encoding: "buffer" }, (error, stdout) => {
            if (error) { response.statusCode = 404; response.end(); return }
            response.setHeader("Content-Type", "image/png")
            response.end(stdout)
          })
      })
      server.middlewares.use("/api/health", (_request, response) => {
        response.setHeader("Content-Type", "application/json; charset=utf-8")
        response.end(JSON.stringify({ ok: true, generation: "independent", verification: "native" }))
      })
    },
  }
}

export default defineConfig({
  base: "./",
  plugins: [
    inspectAttr(), react(), floorApi(),
    jsonRoute("/api/catalog", path.join(root, "analysis/api.py"), ["catalog"]),
    jsonRoute("/api/validate", path.join(root, "analysis/api.py"), ["validate"]),
    jsonRoute("/api/derive", path.join(root, "analysis/api.py"), ["derive"]),
    jsonRoute("/api/seed-effects", path.join(root, "analysis/api.py"), ["seed-effects"]),
    jsonRoute("/api/parse-seed", path.join(root, "analysis/api.py"), ["parse-seed"]),
    jsonRoute("/api/boss-history", path.join(root, "analysis/api.py"), ["boss-history"]),
  ],
  server: { port: 3000, host: "127.0.0.1" },
  resolve: { alias: { "@": path.resolve(__dirname, "./src") } },
})
