// 第 1 題：用無頭 Edge/Chrome 實際開啟報告並操作互動功能（不需安裝套件）
// 用法：node scripts/q1_browser_test.mjs <報告路徑> <截圖資料夾>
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
const port = 9333;
const proc = spawn(browser, ["--headless=new", `--remote-debugging-port=${port}`,
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "q1-"))}`, "--window-size=1200,900", "about:blank"], { stdio: "ignore" });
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

check("頁面載入", await js(`document.querySelectorAll("#summary tr").length`) === 17, "摘要表 16 欄加標題列");

await pointer('#summary button[data-key="miss"]', true);
await pointer('#summary button[data-key="miss"]', true);
const first = await js(`document.querySelector("#summary tr:nth-child(2) td").textContent`);
check("摘要表排序", first === "glucose", `依遺漏由大到小，第一列為 ${first}`);

await js(`(()=>{const s=document.querySelector("#var");s.value="sysBP";s.dispatchEvent(new Event("input"))})()`);
await pointer('rect[data-bin="3"]', false);
const tip = await js(`document.querySelector("#tip").textContent`);
check("切換欄位與滑鼠提示", tip.startsWith("sysBP"), tip.replaceAll("\n", "；"));
await shot("2_chart.png");

await js(`(()=>{const s=document.querySelector("#bins");s.value=10;s.dispatchEvent(new Event("input"))})()`);
const bins = await js(`document.querySelectorAll("rect[data-bin]").length`);
check("分箱滑桿", bins === 10, `分箱數 ${bins}`);
const sum = await js(`[...document.querySelectorAll("#distTable tr")].slice(1).reduce((a,r)=>a+ +r.children[1].textContent+ +r.children[3].textContent,0)`);
check("分箱筆數加總", sum === 4240, `sysBP 各箱合計 ${sum}`);
await js(`(()=>{const s=document.querySelector("#unit");s.value="n";s.dispatchEvent(new Event("input"))})()`);
check("縱軸切換", await js(`![...document.querySelectorAll("#distChart text")].some(t=>t.textContent.includes("%"))`), "改為筆數後座標不含 %");

// 與 Python 端的結果比對
const counts = await js(`Object.fromEntries([...document.querySelectorAll("#range tr.hit")].map(r=>[r.dataset.col,+r.children[5].textContent]))`);
const expected = { age: 0, cigsPerDay: 1, totChol: 4, sysBP: 1, diaBP: 9, BMI: 2, heartRate: 2, glucose: 22 };
check("範圍筆數與 Python 一致", JSON.stringify(counts) === JSON.stringify(expected), JSON.stringify(counts));

await pointer('#range tr[data-col="totChol"] td', true);
const listed = await js(`document.querySelectorAll("#rangeRows tr").length-1`);
check("點列查看超出範圍資料", listed === 4, `列出 ${listed} 筆`);
await shot("3_range.png");

await js(`(()=>{const i=document.querySelector('#range tr[data-col="totChol"] input[aria-label="totChol 上限"]');i.value=600;i.dispatchEvent(new Event("input"))})()`);
const changed = await js(`+document.querySelector('#range tr[data-col="totChol"]').children[5].textContent`);
check("修改門檻即時更新", changed === 1, `上限改 600 後 totChol 超出 ${changed} 筆`);
await pointer("#reset", true);
const back = await js(`+document.querySelector('#range tr[data-col="totChol"]').children[5].textContent`);
check("還原預設門檻", back === 4, `還原後 ${back} 筆`);

await pointer("#contra tr:nth-child(9) td", true);
const contra = await js(`document.querySelector("#contraRows p").textContent`);
check("點列查看矛盾資料", contra.includes("22 筆"), contra);
await shot("4_contra.png");

await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: "dark" }] });
await js(`document.querySelector("#missChart").scrollIntoView()`);
await shot("5_dark_missing.png");

check("無 JavaScript 錯誤", errors.length === 0, errors.join("；") || "0 個");
console.log(`瀏覽器：${browser}`);
console.log(`失敗項目數：${failed}`);
ws.close(); proc.kill();
process.exit(failed ? 1 : 0);
