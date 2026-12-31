// 第 4 題：用無頭 Edge/Chrome 實際開啟最終報告並操作互動功能（不需安裝套件）
// 用法：node scripts/q4_browser_test.mjs <報告路徑> <截圖資料夾>
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [report, shots] = process.argv.slice(2);
const browser = [
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
].find(existsSync);
const port = 9334;
const proc = spawn(browser, ["--headless=new", `--remote-debugging-port=${port}`,
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "q4-"))}`, "--window-size=1200,900", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));

let target;
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200);
  try { target = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page"); } catch {}
}
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener("open", r));
let id = 0; const waiting = new Map(), errors = [];
ws.addEventListener("message", e => {
  const m = JSON.parse(e.data);
  if (m.id) waiting.get(m.id)(m.result);
  if (m.method === "Runtime.exceptionThrown") errors.push(m.params.exceptionDetails.text);
  if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") errors.push("console.error");
});
const send = (method, params = {}) => new Promise(r => { waiting.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const js = async expression => (await send("Runtime.evaluate", { expression, returnByValue: true })).result.value;
async function pointer(selector, click) {
  const p = await js(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});e.scrollIntoView({block:"center"});const r=e.getBoundingClientRect();return {x:r.x+Math.min(r.width/2,60),y:r.y+r.height/2}})()`);
  await send("Input.dispatchMouseEvent", { type: "mouseMoved", ...p });
  if (click) for (const type of ["mousePressed", "mouseReleased"])
    await send("Input.dispatchMouseEvent", { type, ...p, button: "left", clickCount: 1 });
}
async function shot(name) {
  writeFileSync(join(shots, name), Buffer.from((await send("Page.captureScreenshot")).data, "base64"));
}

let failed = 0;
function check(name, ok, detail) { if (!ok) failed++; console.log(`${ok ? "通過" : "失敗"}｜${name}｜${detail}`); }

await send("Runtime.enable"); await send("Page.enable");
await send("Page.navigate", { url: pathToFileURL(resolve(report)).href });
await sleep(2000);
await shot("1_top.png");

const set = (sel, v) => js(`(()=>{const s=document.querySelector("${sel}");s.value="${v}";s.dispatchEvent(new Event("input"))})()`);
const txt = sel => js(`document.querySelector("${sel}").innerText`);
const binSum = () => js(`[...document.querySelectorAll("#F2 rect[data-bin]")].reduce((a,r)=>a+ +r.dataset.n,0)`);

check("六張圖都有畫出", await js(`document.querySelectorAll(".card .plot > svg").length`) === 6, "svg 6 個");
check("每張圖有看法、結論與 GitHub 連結", await js(`[1,2,3,4,5,6].every(i=>{const c=document.querySelector("#F"+i);return c.querySelectorAll(".note").length===2&&[...c.querySelectorAll(".src a")].length>0&&[...c.querySelectorAll(".src a")].every(a=>new RegExp("^https://github[.]com/w127vs/framingham-exam/blob/main/.+#L[0-9]+(-L[0-9]+)?$").test(a.href)&&a.textContent.includes("行"))})`), "F1–F6");
const tiles = await txt("#tiles");
check("摘要數字", ["4240", "644", "15.19%", "0.736", "0.702"].every(v => tiles.includes(v)), tiles.replace(/\s+/g, " "));

check("分布圖預設筆數（清理前 glucose）", await binSum() === 4240 - 388, `${await binSum()}`);
await set("#stage", "clean");
check("切換清理後", await binSum() === 4240 - 401, `${await binSum()}`);
await set("#col", "sysBP"); await set("#bins", "10");
check("切換欄位與分箱滑桿", await js(`document.querySelectorAll("#F2 rect[data-bin]").length`) === 10 && await binSum() === 4240, `10 箱，合計 ${await binSum()}`);
await pointer('#F2 rect[data-bin="3"]', false);
const tip = await txt("#tip");
check("滑鼠提示", tip.startsWith("sysBP"), tip.replaceAll("\n", "；"));
await set("#col", "male");
check("類別欄位不分箱", await js(`document.querySelectorAll("#F2 rect[data-bin]").length`) === 2 && await js(`document.querySelector("#bins").disabled`), "male 2 類");
await set("#col", "glucose"); await set("#bins", "30"); await set("#stage", "raw");

const cm = async () => (await txt("#cm")).replace(/\s+/g, " ");
let t = await cm();
check("ROC 預設閾值", ["0.151", "TP 80", "FN 49", "TN 487", "FP 232", "0.620", "0.677"].every(v => t.includes(v)), t);
await pointer("#thrHalf", true); t = await cm();
check("按鈕切到 0.5", ["TP 7", "FN 122", "TN 709", "FP 10", "0.054", "0.986"].every(v => t.includes(v)), t);
await set("#thr", "0.01"); t = await cm();
check("拖動閾值滑桿", t.includes("閾值 0.010") && !t.includes("TP 7 "), t);
await pointer("#thrMain", true); t = await cm();
check("按鈕回到事先決定的閾值", t.includes("TP 80") && t.includes("FP 232"), t);

const means = await js(`[...document.querySelectorAll("#F4 circle[data-mean]")].map(c=>(+c.dataset.mean).toFixed(6)).join()`);
check("各輪 CV AUC", means === "0.736001,0.734176,0.734923,0.728733,0.725058", means);
const clean = (await txt("#cleanTable")).replace(/\s+/g, " ");
check("清理比較表", clean.includes("3658 3646") && clean.includes("645 658"), clean);
const tt = (await txt("#s4 ~ .card")).replace(/\s+/g, " ");
check("test 表格", ["0.702", "0.653–0.749", "0.532–0.703", "0.644–0.713"].every(v => tt.includes(v)), tt);

for (const i of [1, 2, 3, 4, 5, 6]) {
  await js(`document.querySelector("#F${i}").scrollIntoView()`);
  await sleep(150); await shot(`F${i}.png`);
}
await js(`scrollTo(0,0)`); await shot("top.png");
await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "dark" }] });
await js(`document.querySelector("#F5").scrollIntoView()`); await sleep(200); await shot("dark_F5.png");
await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
await sleep(300);
const overflow = await js(`document.documentElement.scrollWidth - innerWidth`);
check("窄螢幕（390px）無整頁橫向捲動", overflow <= 0, `超出 ${overflow}px`);
await js(`scrollTo(0,0)`); await shot("mobile.png");

check("無 JavaScript 錯誤", errors.length === 0, errors.join("；") || "0 個");
console.log(`瀏覽器：${browser}`);
console.log(`失敗項目數：${failed}`);
ws.close(); proc.kill();
process.exit(failed ? 1 : 0);
