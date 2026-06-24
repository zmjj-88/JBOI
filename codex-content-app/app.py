import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk


ROOT = Path(__file__).resolve().parents[1]
PROJECT_DIR = ROOT / "my-channel"
CHEAT_DIR = ROOT / "cheat-on-content"
TEMPLATES_DIR = CHEAT_DIR / "templates"
RUBRICS_DIR = CHEAT_DIR / "starter-rubrics"
STATE_PATH = PROJECT_DIR / ".cheat-state.json"
RECORDS_PATH = PROJECT_DIR / "content-records.jsonl"
LOCAL_TZ = timezone(timedelta(hours=8))


def now_local():
    return datetime.now(LOCAL_TZ)


def iso_now():
    return now_local().isoformat(timespec="seconds")


def safe_slug(text):
    text = text.strip()
    if not text:
        return "untitled"
    text = re.sub(r"[\\/:*?\"<>|\r\n\t]+", "", text)
    text = re.sub(r"\s+", "-", text)
    return text[:32] or "untitled"


def read_text(path):
    return path.read_text(encoding="utf-8")


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def copy_if_missing(src, dst):
    if dst.exists():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return True


def append_jsonl(path, item):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")


def load_jsonl(path):
    if not path.exists():
        return []
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            items.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return items


def default_state():
    return {
        "schema_version": "1.4",
        "skill_version": "1.0.0",
        "rubric_version": "v0",
        "account_name": "Codex 自救日记",
        "positioning": "腰突在家休养，从零学习 Codex，记录一个普通人怎么用 AI 学技能、做项目、重新找方向。",
        "content_form": "tutorial-builder",
        "typical_duration_seconds": 30,
        "target_publish_cadence_days": None,
        "rubric_form_mismatch": True,
        "benchmark_status": "pending",
        "benchmark_name": None,
        "benchmark_sample_count": 0,
        "baseline_plays": None,
        "calibration_samples": 0,
        "data_collection": "manual",
        "pool_status": "none",
        "data_layer": "markdown",
        "hooks_installed": False,
        "enabled_trend_sources": ["manual-paste"],
        "enabled_perf_adapters": [],
        "last_bump_at": None,
        "last_bump_self_audited": False,
        "last_published_at": None,
        "last_published_file": None,
        "last_retro_at": None,
        "last_trends_run_at": None,
        "last_trends_added_count": 0,
        "last_prediction_self_scored": False,
        "last_self_scored_at": None,
        "consecutive_directional_errors": [],
        "pending_retros": [],
        "shoots": [],
        "in_progress_session": None,
        "initialized_at": iso_now(),
    }


def load_state():
    if not STATE_PATH.exists():
        return default_state()
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        data = {}
    state = default_state()
    state.update(data)
    return state


def save_state(state):
    PROJECT_DIR.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def ensure_project():
    PROJECT_DIR.mkdir(parents=True, exist_ok=True)
    for name in ["scripts", "predictions", "videos", "samples"]:
        directory = PROJECT_DIR / name
        directory.mkdir(exist_ok=True)
        (directory / ".gitkeep").touch(exist_ok=True)

    gitignore = PROJECT_DIR / ".gitignore"
    required = [".auth/", ".auth-xhs/", ".auth-linkedin/", ".cheat-secrets.json"]
    if not gitignore.exists() and (TEMPLATES_DIR / "gitignore.template").exists():
        shutil.copyfile(TEMPLATES_DIR / "gitignore.template", gitignore)
    existing = gitignore.read_text(encoding="utf-8") if gitignore.exists() else ""
    with gitignore.open("a", encoding="utf-8") as f:
        for line in required:
            if line not in existing:
                f.write(("\n" if existing and not existing.endswith("\n") else "") + line + "\n")
                existing += line + "\n"

    copies = [
        (RUBRICS_DIR / "tutorial-builder-zero.md", PROJECT_DIR / "rubric_notes.md"),
        (TEMPLATES_DIR / "rubric-memo.template.md", PROJECT_DIR / "rubric-memo.md"),
        (TEMPLATES_DIR / "script_patterns.template.md", PROJECT_DIR / "script_patterns.md"),
        (TEMPLATES_DIR / "audience.template.md", PROJECT_DIR / "audience.md"),
        (TEMPLATES_DIR / "workflow.template.md", PROJECT_DIR / "WORKFLOW.md"),
        (TEMPLATES_DIR / "status.template.md", PROJECT_DIR / "STATUS.md"),
        (TEMPLATES_DIR / "benchmark.template.md", PROJECT_DIR / "benchmark.md"),
    ]
    for src, dst in copies:
        if src.exists():
            copy_if_missing(src, dst)

    if not STATE_PATH.exists():
        save_state(default_state())


class CodexContentApp(tk.Tk):
    def __init__(self):
        super().__init__()
        ensure_project()
        self.state_data = load_state()
        self.title("Codex 自救日记")
        self.geometry("980x680")
        self.minsize(860, 560)

        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.style.configure("TFrame", background="#f7f5ef")
        self.style.configure("TLabel", background="#f7f5ef", foreground="#222222", font=("Microsoft YaHei UI", 10))
        self.style.configure("Title.TLabel", font=("Microsoft YaHei UI", 18, "bold"))
        self.style.configure("Hint.TLabel", foreground="#5f625f")
        self.style.configure("TButton", font=("Microsoft YaHei UI", 10))
        self.style.configure("TNotebook", background="#f7f5ef")
        self.style.configure("TNotebook.Tab", font=("Microsoft YaHei UI", 10), padding=(12, 8))

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=14, pady=14)

        self.dashboard_tab = ttk.Frame(self.notebook)
        self.script_tab = ttk.Frame(self.notebook)
        self.publish_tab = ttk.Frame(self.notebook)
        self.retro_tab = ttk.Frame(self.notebook)
        self.settings_tab = ttk.Frame(self.notebook)

        self.notebook.add(self.dashboard_tab, text="首页")
        self.notebook.add(self.script_tab, text="写今日视频")
        self.notebook.add(self.publish_tab, text="记录数据")
        self.notebook.add(self.retro_tab, text="复盘")
        self.notebook.add(self.settings_tab, text="设置")

        self.build_dashboard()
        self.build_script_tab()
        self.build_publish_tab()
        self.build_retro_tab()
        self.build_settings_tab()
        self.refresh_all()

    def add_title(self, parent, text):
        ttk.Label(parent, text=text, style="Title.TLabel").pack(anchor="w", pady=(6, 4))

    def build_dashboard(self):
        self.add_title(self.dashboard_tab, "Codex 自救日记")
        ttk.Label(
            self.dashboard_tab,
            text="记录你的选题、脚本、发布数据和复盘。关掉软件没关系，数据都存在 my-channel 文件夹里。",
            style="Hint.TLabel",
        ).pack(anchor="w", pady=(0, 12))

        self.summary = tk.Text(self.dashboard_tab, height=12, wrap="word", font=("Microsoft YaHei UI", 11))
        self.summary.pack(fill="x", pady=(0, 12))
        self.summary.configure(state="disabled")

        buttons = ttk.Frame(self.dashboard_tab)
        buttons.pack(fill="x", pady=6)
        ttk.Button(buttons, text="打开数据文件夹", command=self.open_project).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="刷新", command=self.refresh_all).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="今天发什么", command=self.fill_first_topic).pack(side="left")

        ttk.Label(self.dashboard_tab, text=f"数据位置：{PROJECT_DIR}", style="Hint.TLabel").pack(anchor="w", pady=(18, 0))

    def build_script_tab(self):
        self.add_title(self.script_tab, "写今日视频")
        ttk.Label(self.script_tab, text="先写一个能发出去的短稿，不追求完美。", style="Hint.TLabel").pack(anchor="w")

        form = ttk.Frame(self.script_tab)
        form.pack(fill="both", expand=True, pady=12)
        ttk.Label(form, text="标题").pack(anchor="w")
        self.script_title = ttk.Entry(form)
        self.script_title.pack(fill="x", pady=(2, 10))

        ttk.Label(form, text="口播稿 / 想法").pack(anchor="w")
        self.script_body = tk.Text(form, height=20, wrap="word", font=("Microsoft YaHei UI", 11))
        self.script_body.pack(fill="both", expand=True, pady=(2, 10))

        ttk.Button(form, text="保存到 scripts", command=self.save_script).pack(anchor="e")

    def build_publish_tab(self):
        self.add_title(self.publish_tab, "记录发布数据")
        ttk.Label(self.publish_tab, text="视频发出去后，把播放、点赞、评论这些数字记下来。", style="Hint.TLabel").pack(anchor="w")

        grid = ttk.Frame(self.publish_tab)
        grid.pack(fill="x", pady=12)
        labels = ["视频标题", "发布链接", "平台", "播放", "点赞", "评论", "收藏", "转发"]
        self.publish_entries = {}
        for i, label in enumerate(labels):
            ttk.Label(grid, text=label).grid(row=i // 2, column=(i % 2) * 2, sticky="w", padx=(0, 8), pady=5)
            entry = ttk.Entry(grid)
            entry.grid(row=i // 2, column=(i % 2) * 2 + 1, sticky="ew", padx=(0, 18), pady=5)
            self.publish_entries[label] = entry
        grid.columnconfigure(1, weight=1)
        grid.columnconfigure(3, weight=1)

        ttk.Label(self.publish_tab, text="评论 / 自己的感觉").pack(anchor="w")
        self.publish_notes = tk.Text(self.publish_tab, height=12, wrap="word", font=("Microsoft YaHei UI", 11))
        self.publish_notes.pack(fill="both", expand=True, pady=(2, 10))
        ttk.Button(self.publish_tab, text="保存发布记录", command=self.save_publish_record).pack(anchor="e")

    def build_retro_tab(self):
        self.add_title(self.retro_tab, "复盘")
        ttk.Label(self.retro_tab, text="选一条已发布内容，写下它为什么好/不好。", style="Hint.TLabel").pack(anchor="w")

        row = ttk.Frame(self.retro_tab)
        row.pack(fill="x", pady=12)
        self.retro_choice = ttk.Combobox(row, state="readonly")
        self.retro_choice.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(row, text="刷新列表", command=self.refresh_retro_choices).pack(side="left")

        ttk.Label(self.retro_tab, text="复盘记录").pack(anchor="w")
        self.retro_body = tk.Text(self.retro_tab, height=18, wrap="word", font=("Microsoft YaHei UI", 11))
        self.retro_body.pack(fill="both", expand=True, pady=(2, 10))
        ttk.Button(self.retro_tab, text="保存复盘", command=self.save_retro).pack(anchor="e")

    def build_settings_tab(self):
        self.add_title(self.settings_tab, "设置")
        ttk.Label(self.settings_tab, text="这些信息会写进 .cheat-state.json。", style="Hint.TLabel").pack(anchor="w")

        ttk.Label(self.settings_tab, text="账号名").pack(anchor="w", pady=(14, 2))
        self.account_name = ttk.Entry(self.settings_tab)
        self.account_name.pack(fill="x")

        ttk.Label(self.settings_tab, text="账号定位").pack(anchor="w", pady=(14, 2))
        self.positioning = tk.Text(self.settings_tab, height=6, wrap="word", font=("Microsoft YaHei UI", 11))
        self.positioning.pack(fill="x")

        ttk.Button(self.settings_tab, text="保存设置", command=self.save_settings).pack(anchor="e", pady=12)

    def refresh_all(self):
        self.state_data = load_state()
        records = load_jsonl(RECORDS_PATH)
        published = [r for r in records if r.get("type") == "publish"]
        retros = [r for r in records if r.get("type") == "retro"]
        text = (
            f"账号名：{self.state_data.get('account_name', 'Codex 自救日记')}\n"
            f"定位：{self.state_data.get('positioning', '')}\n\n"
            f"内容方向：学习 Codex / 工具教学 / 普通人实践记录\n"
            f"已保存脚本：{len(list((PROJECT_DIR / 'scripts').glob('*.md')))} 篇\n"
            f"发布记录：{len(published)} 条\n"
            f"复盘记录：{len(retros)} 条\n"
            f"校准样本：{self.state_data.get('calibration_samples', 0)}\n\n"
            "今天建议：先发第一条开场视频，主题是「腰突在家没工作，我决定从零开始学 Codex」。"
        )
        self.summary.configure(state="normal")
        self.summary.delete("1.0", "end")
        self.summary.insert("1.0", text)
        self.summary.configure(state="disabled")

        self.account_name.delete(0, "end")
        self.account_name.insert(0, self.state_data.get("account_name", "Codex 自救日记"))
        self.positioning.delete("1.0", "end")
        self.positioning.insert("1.0", self.state_data.get("positioning", ""))
        self.refresh_retro_choices()

    def refresh_retro_choices(self):
        records = [r for r in load_jsonl(RECORDS_PATH) if r.get("type") == "publish"]
        labels = [f"{r.get('date', '')} | {r.get('title', '未命名')}" for r in records]
        self.retro_choice["values"] = labels
        if labels and not self.retro_choice.get():
            self.retro_choice.current(len(labels) - 1)

    def open_project(self):
        try:
            os.startfile(str(PROJECT_DIR))
        except OSError as exc:
            messagebox.showerror("打不开文件夹", str(exc))

    def fill_first_topic(self):
        self.notebook.select(self.script_tab)
        self.script_title.delete(0, "end")
        self.script_title.insert(0, "腰突在家没工作，我决定从零开始学 Codex")
        self.script_body.delete("1.0", "end")
        self.script_body.insert(
            "1.0",
            "我最近因为腰间盘突出，一直在老家休养，也暂时没有工作。\n\n"
            "这段时间我想了很多，不能一直躺着焦虑，所以我决定从今天开始学 Codex。\n\n"
            "我不是程序员，也不是大神，就是想看看一个普通人，能不能靠 AI 学会做项目、做内容，慢慢给自己找一条路。\n\n"
            "这个账号就叫《Codex 自救日记》。\n\n"
            "如果你也对 AI 感兴趣，或者也在低谷里想重新开始，可以一起看看我能走到哪一步。\n",
        )

    def save_script(self):
        title = self.script_title.get().strip()
        body = self.script_body.get("1.0", "end").strip()
        if not title or not body:
            messagebox.showwarning("还没写完", "标题和内容都要填。")
            return
        filename = f"{now_local().strftime('%Y%m%d_%H%M')}_{safe_slug(title)}.md"
        path = PROJECT_DIR / "scripts" / filename
        write_text(path, f"# {title}\n\n{body}\n")
        append_jsonl(RECORDS_PATH, {"type": "script", "date": iso_now(), "title": title, "path": str(path)})
        messagebox.showinfo("已保存", f"脚本已保存：\n{path}")
        self.refresh_all()

    def save_publish_record(self):
        data = {key: entry.get().strip() for key, entry in self.publish_entries.items()}
        title = data.get("视频标题") or "未命名视频"
        notes = self.publish_notes.get("1.0", "end").strip()
        date = iso_now()
        folder = PROJECT_DIR / "videos" / f"{now_local().strftime('%Y%m%d_%H%M')}_{safe_slug(title)}"
        folder.mkdir(parents=True, exist_ok=True)
        report = (
            f"# {title}\n\n"
            f"- 时间：{date}\n"
            f"- 平台：{data.get('平台')}\n"
            f"- 链接：{data.get('发布链接')}\n"
            f"- 播放：{data.get('播放')}\n"
            f"- 点赞：{data.get('点赞')}\n"
            f"- 评论：{data.get('评论')}\n"
            f"- 收藏：{data.get('收藏')}\n"
            f"- 转发：{data.get('转发')}\n\n"
            f"## 评论 / 感觉\n\n{notes}\n"
        )
        write_text(folder / "report.md", report)
        record = {"type": "publish", "date": date, "title": title, "folder": str(folder), "data": data, "notes": notes}
        append_jsonl(RECORDS_PATH, record)

        state = load_state()
        state["last_published_at"] = date
        state["last_published_file"] = str(folder / "report.md")
        save_state(state)

        messagebox.showinfo("已保存", f"发布记录已保存：\n{folder / 'report.md'}")
        self.refresh_all()

    def save_retro(self):
        choice = self.retro_choice.get()
        body = self.retro_body.get("1.0", "end").strip()
        if not choice or not body:
            messagebox.showwarning("还没写完", "请选择一条内容，并写下复盘。")
            return
        title = choice.split("|", 1)[-1].strip()
        record = {"type": "retro", "date": iso_now(), "title": title, "body": body}
        append_jsonl(RECORDS_PATH, record)

        records = [r for r in load_jsonl(RECORDS_PATH) if r.get("type") == "publish" and r.get("title") == title]
        if records:
            folder = Path(records[-1].get("folder", ""))
            if folder.exists():
                with (folder / "report.md").open("a", encoding="utf-8") as f:
                    f.write(f"\n\n## 复盘 {record['date']}\n\n{body}\n")

        state = load_state()
        state["last_retro_at"] = record["date"]
        state["calibration_samples"] = int(state.get("calibration_samples") or 0) + 1
        save_state(state)
        messagebox.showinfo("已保存", "复盘已保存。")
        self.retro_body.delete("1.0", "end")
        self.refresh_all()

    def save_settings(self):
        state = load_state()
        state["account_name"] = self.account_name.get().strip() or "Codex 自救日记"
        state["positioning"] = self.positioning.get("1.0", "end").strip()
        save_state(state)
        messagebox.showinfo("已保存", "设置已保存。")
        self.refresh_all()


if __name__ == "__main__":
    try:
        CodexContentApp().mainloop()
    except Exception as exc:
        messagebox.showerror("程序出错", str(exc))
        raise
