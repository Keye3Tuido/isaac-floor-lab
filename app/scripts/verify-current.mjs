import { chromium } from "playwright"
import fs from "node:fs"
import path from "node:path"

const output = path.resolve(process.cwd(), "../results")
fs.mkdirSync(output, { recursive: true })
const browser = await chromium.launch({ executablePath: process.env.ISAAC_CHROMIUM_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", headless: true })
const page = await browser.newPage({ viewport: { width: 1440, height: 1050 } })
const assertions = [], errors = [], failed = [], requests = []
const check = (name, value) => { assertions.push({ name, passed: !!value }); if (!value) throw new Error(name) }
page.on("pageerror", error => errors.push(error.message))
page.on("console", message => { if (message.type() === "error") errors.push(message.text()) })
page.on("response", response => { if (response.status() >= 400) failed.push(`${response.status()} ${response.url()}`) })
page.on("request", request => { if (request.url().includes("/api/generate")) requests.push(JSON.parse(request.postData() || "{}")) })
const waitForCondition = async predicate => {
  for (let attempt = 0; attempt < 120; attempt++) {
    if (requests.some(predicate)) return
    await page.waitForTimeout(50)
  }
  throw new Error(`condition not sent: ${JSON.stringify(requests.at(-1))}`)
}

try {
  await page.goto(process.env.ISAAC_TEST_URL || "http://127.0.0.1:7100/", { waitUntil: "domcontentloaded", timeout: 60000 })
  await page.locator(".seed-effect").first().waitFor({ timeout: 60000 })
  await page.locator(".map-room").first().waitFor({ timeout: 180000 })
  check("workbench grid layout is loaded", await page.locator(".workspace-grid").evaluate(element => getComputedStyle(element).display === "grid"))
  check("map is visible", await page.locator("svg.floor-map").isVisible())
  check("rooms are within the desktop viewport", await page.locator(".map-room").first().evaluate(element => { const rect = element.getBoundingClientRect(); return rect.top >= 0 && rect.bottom <= innerHeight }))
  check("original minimap atlas loads", await page.locator("svg.floor-map image").first().evaluate(image => image.getAttribute("href") === "/minimap_icons.png"))
  check("five difficulty options", await page.locator("select").nth(2).locator("option").count() === 5)
  check("no generation engine selector", await page.getByText("执行引擎", { exact: true }).count() === 0)
  check("game minimap is SVG with original icons", await page.locator("svg.floor-map .minimap-room-icon").count() > 0)
  const floor = page.locator("select").nth(1)
  await floor.selectOption("2:1")
  await waitForCondition(request => request.stage === 2 && request.stage_type === 1)
  check("floor and variant change atomically", await floor.inputValue() === "2:1")
  await floor.selectOption("1:0")
  check("character name and icon", await page.locator(".player-card").first().locator(".game-icon").count() > 0)
  check("one initial player", await page.locator(".player-card").count() === 1)
  await page.getByRole("button", { name: "添加玩家", exact: true }).click()
  check("multiplayer card added", await page.locator(".player-card").count() === 2)
  await page.locator(".player-card").nth(1).locator("summary").click()
  await page.locator(".player-card").nth(1).getByRole("button", { name: "删除此玩家" }).click()
  check("multiplayer card removed", await page.locator(".player-card").count() === 1)

  await page.locator("summary").filter({ hasText: "成就与解锁" }).click()
  check("twenty achievements per page", await page.locator(".achievement-card").count() === 20)
  const first = await page.locator(".achievement-card").first().innerText()
  await page.getByRole("button", { name: "下一页", exact: true }).click()
  check("achievement pagination works", (await page.locator(".achievement-card").first().innerText()) !== first)
  check("achievement game icons load", await page.locator(".achievement-card .game-icon").count() > 0)
  await page.getByRole("button", { name: "全部关闭", exact: true }).click()
  await waitForCondition(request => request.all_achievements === false && request.achievements?.length === 0)
  check("achievement clear is atomic", true)
  check("no achievement selected after clear", await page.locator(".achievement-card input:checked").count() === 0)
  await page.getByRole("button", { name: "全部解锁", exact: true }).click()
  await waitForCondition(request => request.all_achievements === true && request.achievements?.length === 0)
  check("all achievements restored", await page.locator(".achievement-card input:not(:checked)").count() === 0)
  await page.locator("summary").filter({ hasText: "成就与解锁" }).click()

  await page.getByRole("textbox", { name: "检索彩蛋", exact: true }).fill("PTCH")
  await page.locator(".seed-effect").first().locator("input").check()
  await page.getByRole("textbox", { name: "检索彩蛋", exact: true }).fill("THEBLANK")
  await page.waitForFunction(() => document.querySelector(".seed-effect input")?.disabled, { timeout: 10000 })
  check("conflicting seed is disabled", await page.locator(".seed-effect").first().locator("input").isDisabled())
  await page.getByRole("textbox", { name: "检索彩蛋", exact: true }).fill("PTCH")
  await page.locator(".seed-effect").first().locator("input").uncheck()

  const itemInput = page.getByPlaceholder("输入 ID 或名称检索").first()
  await itemInput.fill("589")
  check("collectible name shown", (await page.locator(".inventory-editor .lookup-result").first().innerText()).includes("Luna"))
  check("collectible original icon shown", await page.locator(".inventory-editor .lookup-row .game-icon").first().getAttribute("src") === "/api/icon/collectibles/589")
  await page.getByRole("button", { name: "添加道具到玩家", exact: true }).click()
  check("collectible added to player", await page.locator(".inventory-chip").count() > 0)
  await page.getByPlaceholder("输入 ID 或名称检索").nth(1).fill("102")
  await page.getByRole("checkbox", { name: "吞下（不是获取历史）", exact: true }).check()
  await page.getByRole("button", { name: "添加饰品到玩家", exact: true }).click()
  check("swallowed trinket is explicit", (await page.locator(".inventory-chip").filter({ hasText: "102" }).innerText()).includes("吞下"))
  check("shop achievements use original icons", await page.locator(".inline-options .game-icon").count() === 4)

  await page.locator(".generate-button").waitFor({ state: "visible" })
  await page.waitForFunction(() => !document.querySelector(".generate-button")?.disabled, null, { timeout: 180000 })
  const pending = page.waitForResponse(response => {
    if (!response.url().includes("/api/generate") || response.request().method() !== "POST") return false
    const request = JSON.parse(response.request().postData() || "{}")
    return request.players?.[0]?.items?.["589"] === 1 && request.players?.[0]?.trinket_entries?.some(entry => entry.id === 102 && entry.swallowed)
  }, { timeout: 240000 })
  await page.locator(".generate-button").click()
  const response = await pending
  const result = await response.json()
  check("generation endpoint succeeds", response.status() === 200 && !result.error)
  check("independent generation is default", result.independent?.engine === "independent")
  check("native verification runs", result.verification?.status === "matched")
  check("curse native comparison shown", result.derived?.curses?.matched === true)
  check("shop native comparison shown", result.derived?.shop_comparison?.matched === true)
  check("shop achievements are derived automatically", result.derived?.shop?.mask === 15 && result.derived?.shop_comparison?.native_upgrade_mask === 15)
  check("swallowed trinket enters native validation", result.conditions?.players?.[0]?.swallowed_trinkets?.["102"] === 1)
  await page.screenshot({ path: path.join(output, "current-desktop.png"), fullPage: true })
  await page.setViewportSize({ width: 390, height: 844 })
  check("mobile has no horizontal overflow", await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await page.screenshot({ path: path.join(output, "current-mobile.png"), fullPage: true })
  check("no browser exceptions", errors.length === 0)
  check("no failed asset or API requests", failed.length === 0)
  fs.writeFileSync(path.join(output, "current-verification.json"), JSON.stringify({ assertions, errors, failed }, null, 2))
  console.log(JSON.stringify({ passed: assertions.length, errors, failed }, null, 2))
} catch (error) {
  await page.screenshot({ path: path.join(output, "current-failure.png"), fullPage: true })
  fs.writeFileSync(path.join(output, "current-verification.json"), JSON.stringify({ assertions, errors, failed, failure: String(error) }, null, 2))
  throw error
} finally {
  await browser.close()
}
