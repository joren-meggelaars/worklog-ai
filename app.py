#!/usr/bin/env python3
"""
WorkLog AI - Mac menubar app that tracks your work using Claude Vision.
"""

import rumps
import anthropic
import base64
import json
import subprocess
import threading
from datetime import datetime
from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor


LOG_DIR = Path.home() / "WorkLogAI"
CONFIG_FILE = Path.home() / ".worklogai.json"


def load_config():
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE) as f:
            return json.load(f)
    return {"api_key": "", "interval": 60}


def save_config(config):
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f, indent=2)


def take_screenshot() -> str:
    """Take a screenshot and return it as a base64 string."""
    from PIL import ImageGrab
    import io
    img = ImageGrab.grab()
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.standard_b64encode(buf.getvalue()).decode("utf-8")


def analyze_screenshot(client: anthropic.Anthropic, image_b64: str) -> str:
    """Send screenshot to Claude and get a work description."""
    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=200,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/png",
                            "data": image_b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": (
                            "Look at this screenshot and describe in one concise sentence "
                            "what the user is working on. Be specific: mention app names, "
                            "file names, websites, or tasks visible. If the screen is idle "
                            "or locked, say 'Screen idle'. No preamble, just the description."
                        ),
                    },
                ],
            }
        ],
    )
    return message.content[0].text.strip()


def summarize_session(client: anthropic.Anthropic, entries: list[dict]) -> dict:
    """Ask Claude to summarize the session. Returns a dict with section keys."""
    log_text = "\n".join(
        f"[{e['time']}] {e['description']}" for e in entries
    )
    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=800,
        messages=[
            {
                "role": "user",
                "content": (
                    "Below is a timestamped work log. Return a JSON object with exactly "
                    "these keys: \"summary\" (2-3 sentence overview), \"tasks\" (array of "
                    "strings, each a completed task), \"time_breakdown\" (array of strings "
                    "like 'Task area: ~30 min'). Be professional and client-ready. "
                    "Return only valid JSON, no markdown fences.\n\n"
                    f"{log_text}"
                ),
            }
        ],
    )
    return json.loads(message.content[0].text.strip())


def write_summary_docx(data: dict, session_start: datetime, out_path: Path):
    """Write the billing summary dict to a formatted Word document."""
    doc = Document()

    # Title
    title = doc.add_heading("Billing Summary", level=0)
    title.runs[0].font.color.rgb = RGBColor(0x1A, 0x1A, 0x2E)

    date_str = session_start.strftime("%B %d, %Y")
    start_str = session_start.strftime("%H:%M")
    end_str = datetime.now().strftime("%H:%M")
    doc.add_paragraph(f"Date: {date_str}  |  Session: {start_str} – {end_str}")
    doc.add_paragraph("")

    # Summary
    doc.add_heading("Summary", level=1)
    doc.add_paragraph(data.get("summary", ""))

    # Tasks Completed
    doc.add_heading("Tasks Completed", level=1)
    for task in data.get("tasks", []):
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(task)

    # Time Breakdown
    doc.add_heading("Time Breakdown", level=1)
    for line in data.get("time_breakdown", []):
        p = doc.add_paragraph(style="List Bullet")
        p.add_run(line)

    doc.save(str(out_path))


class WorkLogApp(rumps.App):
    def __init__(self):
        super().__init__("⏱", quit_button=None)
        self.config = load_config()
        self.session_entries: list[dict] = []
        self.session_start: datetime | None = None
        self.timer: rumps.Timer | None = None
        self.tracking = False
        self.client: anthropic.Anthropic | None = None

        LOG_DIR.mkdir(exist_ok=True)

        self.menu = [
            rumps.MenuItem("Start Tracking", callback=self.toggle_tracking),
            rumps.separator,
            rumps.MenuItem("Summarize Session", callback=self.summarize),
            rumps.MenuItem("Open Log Folder", callback=self.open_logs),
            rumps.separator,
            rumps.MenuItem("Set API Key", callback=self.set_api_key),
            rumps.MenuItem(
                f"Interval: {self.config['interval']}s",
                callback=self.set_interval,
            ),
            rumps.separator,
            rumps.MenuItem("Quit", callback=rumps.quit_application),
        ]

        if not self.config["api_key"]:
            self.title = "⏱ (no key)"

    # ------------------------------------------------------------------ #
    # Tracking                                                             #
    # ------------------------------------------------------------------ #

    def toggle_tracking(self, sender):
        if self.tracking:
            self._stop_tracking(sender)
        else:
            self._start_tracking(sender)

    def _start_tracking(self, sender):
        if not self.config["api_key"]:
            rumps.alert("API key missing", "Set your Anthropic API key first via the menu.")
            return

        self.client = anthropic.Anthropic(api_key=self.config["api_key"])
        self.session_entries = []
        self.session_start = datetime.now()
        self.tracking = True
        sender.title = "Stop Tracking"
        self.title = "🔴"

        interval = self.config["interval"]
        self.timer = rumps.Timer(self._capture_and_log, interval)
        self.timer.start()

        # Capture immediately on start
        threading.Thread(target=self._capture_and_log, args=(None,), daemon=True).start()

    def _stop_tracking(self, sender):
        self.tracking = False
        if self.timer:
            self.timer.stop()
            self.timer = None
        sender.title = "Start Tracking"
        self.title = "⏱"

    def _capture_and_log(self, _timer):
        if not self.tracking:
            return
        try:
            image_b64 = take_screenshot()
            description = analyze_screenshot(self.client, image_b64)
            entry = {
                "time": datetime.now().strftime("%H:%M:%S"),
                "description": description,
            }
            self.session_entries.append(entry)
            self._append_to_log_file(entry)
        except Exception as e:
            self.session_entries.append({
                "time": datetime.now().strftime("%H:%M:%S"),
                "description": f"[error: {e}]",
            })

    def _append_to_log_file(self, entry: dict):
        date_str = datetime.now().strftime("%Y-%m-%d")
        log_file = LOG_DIR / f"session_{date_str}.md"
        with open(log_file, "a") as f:
            if log_file.stat().st_size == 0:
                f.write(f"# Work Log — {date_str}\n\n")
            f.write(f"- `{entry['time']}` {entry['description']}\n")

    # ------------------------------------------------------------------ #
    # Summary                                                              #
    # ------------------------------------------------------------------ #

    @rumps.clicked("Summarize Session")
    def summarize(self, _):
        if not self.session_entries:
            rumps.alert("No entries yet", "Start tracking first to build a session log.")
            return
        if not self.client:
            rumps.alert("Not initialized", "Start a tracking session first.")
            return

        self.title = "🤔"
        try:
            data = summarize_session(self.client, self.session_entries)
            date_str = datetime.now().strftime("%Y-%m-%d_%H-%M")
            out_file = LOG_DIR / f"summary_{date_str}.docx"
            write_summary_docx(data, self.session_start or datetime.now(), out_file)
            subprocess.run(["open", str(out_file)])
        except Exception as e:
            rumps.alert("Error", str(e))
        finally:
            self.title = "🔴" if self.tracking else "⏱"

    # ------------------------------------------------------------------ #
    # Settings                                                             #
    # ------------------------------------------------------------------ #

    @rumps.clicked("Set API Key")
    def set_api_key(self, _):
        response = rumps.Window(
            message="Enter your Anthropic API key:",
            title="WorkLog AI — API Key",
            default_text=self.config.get("api_key", ""),
            ok="Save",
            cancel="Cancel",
            secure=True,
        ).run()
        if response.clicked and response.text.strip():
            self.config["api_key"] = response.text.strip()
            save_config(self.config)
            self.title = "⏱" if not self.tracking else "🔴"

    def set_interval(self, sender):
        response = rumps.Window(
            message="Screenshot interval in seconds (e.g. 60):",
            title="WorkLog AI — Interval",
            default_text=str(self.config["interval"]),
            ok="Save",
            cancel="Cancel",
        ).run()
        if response.clicked:
            try:
                val = int(response.text.strip())
                if val < 10:
                    raise ValueError("minimum 10s")
                self.config["interval"] = val
                save_config(self.config)
                sender.title = f"Interval: {val}s"
                if self.tracking and self.timer:
                    self.timer.stop()
                    self.timer = rumps.Timer(self._capture_and_log, val)
                    self.timer.start()
            except ValueError as e:
                rumps.alert("Invalid value", str(e))

    @rumps.clicked("Open Log Folder")
    def open_logs(self, _):
        subprocess.run(["open", str(LOG_DIR)])


if __name__ == "__main__":
    WorkLogApp().run()
