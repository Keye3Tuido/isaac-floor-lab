import { chromium } from "playwright"
import fs from "node:fs"

const browser = await chromium.launch({ executablePath: process.env.ISAAC_CHROMIUM_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1050 } })
const responses = []
page.on("response", async response => {
  if (response.url().includes("/api/boss-history")) {
    responses.push({ status: response.status(), body: (await response.text()).slice(0, 1000) })
  }
})
page.on("pageerror", error => responses.push({ pageerror: error.message }))
page.on("console", message => { if (message.type() === "error") responses.push({ console: message.text() }) })
try {
  await page.goto(process.env.ISAAC_TEST_URL || "http://127.0.0.1:7100/", { waitUntil: "domcontentloaded" })
  await page.locator(".map-room").first().waitFor({ timeout: 180000 })
  const floor = page.getByLabel("控制台楼层编号", { exact: true })
  await floor.fill("8")
  await page.locator(".boss-history-section > summary").click()
  await page.waitForTimeout(4000)
  const html = await page.locator(".boss-history-section").evaluate(element => element.outerHTML)
  fs.writeFileSync("../results/boss-history-browser-probe.json", JSON.stringify({ responses, html }, null, 2))
  console.log(JSON.stringify({ responses, html: html.slice(0, 3000) }, null, 2))
} finally {
  await browser.close()
}
