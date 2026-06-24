const http = require("http");
const fs = require("fs");
const path = require("path");
const { exec } = require("child_process");

const ROOT = path.resolve(__dirname, "..");
const PROJECT_DIR = path.join(ROOT, "my-channel");
const CHEAT_DIR = path.join(ROOT, "cheat-on-content");
const TEMPLATES_DIR = path.join(CHEAT_DIR, "templates");
const RUBRICS_DIR = path.join(CHEAT_DIR, "starter-rubrics");
const STATE_PATH = path.join(PROJECT_DIR, ".cheat-state.json");
const RECORDS_PATH = path.join(PROJECT_DIR, "content-records.jsonl");
const PORT = 37891;

function nowIso() {
  const now = new Date();
  const local = new Date(now.getTime() + 8 * 60 * 60 * 1000);
  return local.toISOString().replace("Z", "+08:00");
}

function slug(text) {
  return (text || "untitled")
    .trim()
    .replace(/[\\/:*?"<>|\r\n\t]+/g, "")
    .replace(/\s+/g, "-")
    .slice(0, 32) || "untitled";
}

function stamp() {
  const d = new Date(Date.now() + 8 * 60 * 60 * 1000);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getUTCFullYear()}${pad(d.getUTCMonth() + 1)}${pad(d.getUTCDate())}_${pad(d.getUTCHours())}${pad(d.getUTCMinutes())}`;
}

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function copyIfMissing(src, dst) {
  if (!fs.existsSync(src) || fs.existsSync(dst)) return;
  ensureDir(path.dirname(dst));
  fs.copyFileSync(src, dst);
}

function defaultState() {
  return {
    schema_version: "1.4",
    skill_version: "1.0.0",
    rubric_version: "v0",
    account_name: "Codex 自救日记",
    positioning: "腰突在家休养，从零学习 Codex，记录一个普通人怎么用 AI 学技能、做项目、重新找方向。",
    content_form: "tutorial-builder",
    typical_duration_seconds: 30,
    target_publish_cadence_days: null,
    rubric_form_mismatch: true,
    benchmark_status: "pending",
    benchmark_name: null,
    benchmark_sample_count: 0,
    baseline_plays: null,
    calibration_samples: 0,
    data_collection: "manual",
    pool_status: "none",
    data_layer: "markdown",
    hooks_installed: false,
    enabled_trend_sources: ["manual-paste"],
    enabled_perf_adapters: [],
    last_bump_at: null,
    last_bump_self_audited: false,
    last_published_at: null,
    last_published_file: null,
    last_retro_at: null,
    last_trends_run_at: null,
    last_trends_added_count: 0,
    last_prediction_self_scored: false,
    last_self_scored_at: null,
    consecutive_directional_errors: [],
    pending_retros: [],
    shoots: [],
    in_progress_session: null,
    initialized_at: nowIso(),
  };
}

function readState() {
  if (!fs.existsSync(STATE_PATH)) return defaultState();
  try {
    return { ...defaultState(), ...JSON.parse(fs.readFileSync(STATE_PATH, "utf8")) };
  } catch {
    return defaultState();
  }
}

function writeState(state) {
  ensureDir(PROJECT_DIR);
  fs.writeFileSync(STATE_PATH, JSON.stringify(state, null, 2), "utf8");
}

function appendRecord(record) {
  ensureDir(PROJECT_DIR);
  fs.appendFileSync(RECORDS_PATH, JSON.stringify(record) + "\n", "utf8");
}

function readRecords() {
  if (!fs.existsSync(RECORDS_PATH)) return [];
  return fs.readFileSync(RECORDS_PATH, "utf8")
    .split(/\r?\n/)
    .filter(Boolean)
    .map((line) => {
      try { return JSON.parse(line); } catch { return null; }
    })
    .filter(Boolean);
}

function ensureProject() {
  ensureDir(PROJECT_DIR);
  for (const name of ["scripts", "predictions", "videos", "samples"]) {
    ensureDir(path.join(PROJECT_DIR, name));
    fs.closeSync(fs.openSync(path.join(PROJECT_DIR, name, ".gitkeep"), "a"));
  }

  const gitignore = path.join(PROJECT_DIR, ".gitignore");
  if (!fs.existsSync(gitignore) && fs.existsSync(path.join(TEMPLATES_DIR, "gitignore.template"))) {
    fs.copyFileSync(path.join(TEMPLATES_DIR, "gitignore.template"), gitignore);
  }
  const required = [".auth/", ".auth-xhs/", ".auth-linkedin/", ".cheat-secrets.json"];
  let current = fs.existsSync(gitignore) ? fs.readFileSync(gitignore, "utf8") : "";
  for (const line of required) {
    if (!current.includes(line)) current += `${current.endsWith("\n") || current.length === 0 ? "" : "\n"}${line}\n`;
  }
  fs.writeFileSync(gitignore, current, "utf8");

  copyIfMissing(path.join(RUBRICS_DIR, "tutorial-builder-zero.md"), path.join(PROJECT_DIR, "rubric_notes.md"));
  copyIfMissing(path.join(TEMPLATES_DIR, "rubric-memo.template.md"), path.join(PROJECT_DIR, "rubric-memo.md"));
  copyIfMissing(path.join(TEMPLATES_DIR, "script_patterns.template.md"), path.join(PROJECT_DIR, "script_patterns.md"));
  copyIfMissing(path.join(TEMPLATES_DIR, "audience.template.md"), path.join(PROJECT_DIR, "audience.md"));
  copyIfMissing(path.join(TEMPLATES_DIR, "workflow.template.md"), path.join(PROJECT_DIR, "WORKFLOW.md"));
  copyIfMissing(path.join(TEMPLATES_DIR, "status.template.md"), path.join(PROJECT_DIR, "STATUS.md"));
  copyIfMissing(path.join(TEMPLATES_DIR, "benchmark.template.md"), path.join(PROJECT_DIR, "benchmark.md"));

  if (!fs.existsSync(STATE_PATH)) writeState(defaultState());
}

function sendJson(res, data) {
  res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(data));
}

function readBody(req) {
  return new Promise((resolve) => {
    let body = "";
    req.on("data", (chunk) => body += chunk);
    req.on("end", () => {
      try { resolve(JSON.parse(body || "{}")); } catch { resolve({}); }
    });
  });
}

const html = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Codex 自救日记</title>
<style>
body{margin:0;background:#f6f2e8;color:#1f2623;font-family:"Microsoft YaHei UI",system-ui,sans-serif}
header{padding:22px 28px;border-bottom:1px solid #ded6c7;background:#fffaf0}
h1{margin:0;font-size:26px} .sub{color:#626861;margin-top:6px}
main{display:grid;grid-template-columns:220px 1fr;min-height:calc(100vh - 82px)}
nav{background:#ebe4d6;padding:16px;border-right:1px solid #d8cfbf}
button{border:1px solid #b9ad9b;background:#fffdf8;border-radius:6px;padding:10px 12px;cursor:pointer;font-size:15px}
nav button{display:block;width:100%;margin-bottom:8px;text-align:left}
nav button.active{background:#1f2623;color:white}
section{display:none;padding:22px;max-width:980px}
section.active{display:block}
.card{background:#fffdf8;border:1px solid #ded6c7;border-radius:8px;padding:18px;margin-bottom:14px}
label{display:block;margin:12px 0 5px;font-weight:600}
input,textarea{width:100%;box-sizing:border-box;border:1px solid #c9c0b2;border-radius:6px;padding:10px;font:15px "Microsoft YaHei UI",system-ui,sans-serif;background:white}
textarea{min-height:180px;resize:vertical}.row{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.hint{color:#626861}.ok{color:#256c3a;font-weight:700}.danger{color:#8a2c21}
pre{white-space:pre-wrap;font-family:inherit;line-height:1.65}
</style>
</head>
<body>
<header><h1>Codex 自救日记</h1><div class="sub">本地小软件：写稿、记录数据、复盘，数据一直存在电脑里。</div></header>
<main>
<nav>
<button data-tab="home" class="active">首页</button>
<button data-tab="script">写今日视频</button>
<button data-tab="publish">记录数据</button>
<button data-tab="retro">复盘</button>
<button data-tab="settings">设置</button>
</nav>
<div>
<section id="home" class="active"><div class="card"><h2>看板</h2><pre id="summary">加载中...</pre><button onclick="firstTopic()">今天发什么</button> <button onclick="openFolder()">打开数据文件夹</button></div></section>
<section id="script"><div class="card"><h2>写今日视频</h2><label>标题</label><input id="scriptTitle"><label>口播稿 / 想法</label><textarea id="scriptBody"></textarea><p><button onclick="saveScript()">保存到 scripts</button></p></div></section>
<section id="publish"><div class="card"><h2>记录发布数据</h2><div class="row"><div><label>视频标题</label><input id="pubTitle"></div><div><label>发布链接</label><input id="pubUrl"></div><div><label>平台</label><input id="pubPlatform"></div><div><label>播放</label><input id="pubViews"></div><div><label>点赞</label><input id="pubLikes"></div><div><label>评论</label><input id="pubComments"></div><div><label>收藏</label><input id="pubSaves"></div><div><label>转发</label><input id="pubShares"></div></div><label>评论 / 自己的感觉</label><textarea id="pubNotes"></textarea><p><button onclick="savePublish()">保存发布记录</button></p></div></section>
<section id="retro"><div class="card"><h2>复盘</h2><label>视频标题</label><input id="retroTitle"><label>复盘记录</label><textarea id="retroBody"></textarea><p><button onclick="saveRetro()">保存复盘</button></p></div></section>
<section id="settings"><div class="card"><h2>设置</h2><label>账号名</label><input id="accountName"><label>账号定位</label><textarea id="positioning"></textarea><p><button onclick="saveSettings()">保存设置</button></p></div></section>
</div>
</main>
<script>
let state={},records=[];
document.querySelectorAll("nav button").forEach(btn=>btn.onclick=()=>{document.querySelectorAll("nav button,section").forEach(x=>x.classList.remove("active"));btn.classList.add("active");document.getElementById(btn.dataset.tab).classList.add("active")});
async function api(path, data){const opt=data?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)}:{};const r=await fetch(path,opt);return r.json()}
async function refresh(){const d=await api("/api/state");state=d.state;records=d.records;const scripts=d.scripts||0;const pubs=records.filter(r=>r.type==="publish").length;const retros=records.filter(r=>r.type==="retro").length;summary.textContent=\`账号名：\${state.account_name}\\n定位：\${state.positioning}\\n\\n已保存脚本：\${scripts} 篇\\n发布记录：\${pubs} 条\\n复盘记录：\${retros} 条\\n校准样本：\${state.calibration_samples||0}\\n\\n今天建议：先发第一条开场视频，主题是「腰突在家没工作，我决定从零开始学 Codex」。\`;accountName.value=state.account_name||"";positioning.value=state.positioning||""}
function firstTopic(){document.querySelector('[data-tab="script"]').click();scriptTitle.value="腰突在家没工作，我决定从零开始学 Codex";scriptBody.value="我最近因为腰间盘突出，一直在老家休养，也暂时没有工作。\\n\\n这段时间我想了很多，不能一直躺着焦虑，所以我决定从今天开始学 Codex。\\n\\n我不是程序员，也不是大神，就是想看看一个普通人，能不能靠 AI 学会做项目、做内容，慢慢给自己找一条路。\\n\\n这个账号就叫《Codex 自救日记》。\\n\\n如果你也对 AI 感兴趣，或者也在低谷里想重新开始，可以一起看看我能走到哪一步。"}
async function saveScript(){await api("/api/script",{title:scriptTitle.value,body:scriptBody.value});alert("脚本已保存");refresh()}
async function savePublish(){await api("/api/publish",{title:pubTitle.value,url:pubUrl.value,platform:pubPlatform.value,views:pubViews.value,likes:pubLikes.value,comments:pubComments.value,saves:pubSaves.value,shares:pubShares.value,notes:pubNotes.value});alert("发布记录已保存");refresh()}
async function saveRetro(){await api("/api/retro",{title:retroTitle.value,body:retroBody.value});alert("复盘已保存");refresh()}
async function saveSettings(){await api("/api/settings",{account_name:accountName.value,positioning:positioning.value});alert("设置已保存");refresh()}
async function openFolder(){await api("/api/open-folder",{});}
refresh();
</script>
</body>
</html>`;

ensureProject();

const server = http.createServer(async (req, res) => {
  if (req.method === "GET" && req.url === "/") {
    res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    res.end(html);
    return;
  }
  if (req.method === "GET" && req.url === "/api/state") {
    const scripts = fs.existsSync(path.join(PROJECT_DIR, "scripts"))
      ? fs.readdirSync(path.join(PROJECT_DIR, "scripts")).filter((f) => f.endsWith(".md")).length
      : 0;
    sendJson(res, { state: readState(), records: readRecords(), scripts });
    return;
  }
  if (req.method === "POST" && req.url === "/api/script") {
    const body = await readBody(req);
    const title = body.title || "未命名视频";
    const file = path.join(PROJECT_DIR, "scripts", `${stamp()}_${slug(title)}.md`);
    fs.writeFileSync(file, `# ${title}\n\n${body.body || ""}\n`, "utf8");
    appendRecord({ type: "script", date: nowIso(), title, path: file });
    sendJson(res, { ok: true, file });
    return;
  }
  if (req.method === "POST" && req.url === "/api/publish") {
    const body = await readBody(req);
    const title = body.title || "未命名视频";
    const folder = path.join(PROJECT_DIR, "videos", `${stamp()}_${slug(title)}`);
    ensureDir(folder);
    const report = `# ${title}\n\n- 时间：${nowIso()}\n- 平台：${body.platform || ""}\n- 链接：${body.url || ""}\n- 播放：${body.views || ""}\n- 点赞：${body.likes || ""}\n- 评论：${body.comments || ""}\n- 收藏：${body.saves || ""}\n- 转发：${body.shares || ""}\n\n## 评论 / 感觉\n\n${body.notes || ""}\n`;
    fs.writeFileSync(path.join(folder, "report.md"), report, "utf8");
    appendRecord({ type: "publish", date: nowIso(), title, folder, data: body });
    const state = readState();
    state.last_published_at = nowIso();
    state.last_published_file = path.join(folder, "report.md");
    writeState(state);
    sendJson(res, { ok: true, folder });
    return;
  }
  if (req.method === "POST" && req.url === "/api/retro") {
    const body = await readBody(req);
    appendRecord({ type: "retro", date: nowIso(), title: body.title || "未命名视频", body: body.body || "" });
    const state = readState();
    state.last_retro_at = nowIso();
    state.calibration_samples = Number(state.calibration_samples || 0) + 1;
    writeState(state);
    sendJson(res, { ok: true });
    return;
  }
  if (req.method === "POST" && req.url === "/api/settings") {
    const body = await readBody(req);
    const state = readState();
    state.account_name = body.account_name || "Codex 自救日记";
    state.positioning = body.positioning || "";
    writeState(state);
    sendJson(res, { ok: true });
    return;
  }
  if (req.method === "POST" && req.url === "/api/open-folder") {
    exec(`start "" "${PROJECT_DIR}"`);
    sendJson(res, { ok: true });
    return;
  }
  res.writeHead(404);
  res.end("Not found");
});

server.listen(PORT, "127.0.0.1", () => {
  const url = `http://127.0.0.1:${PORT}`;
  console.log(`Codex 自救日记 is running: ${url}`);
  exec(`start "" "${url}"`);
});
