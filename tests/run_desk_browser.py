"""Run the actual call UI against deterministic rows in an isolated Chromium profile.

Usage: python tests/run_desk_browser.py [path-to-chrome]
No edge, provider, account or microphone required.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
ui = root / "ui"
chrome = sys.argv[1] if len(sys.argv) > 1 else shutil.which("chromium") or shutil.which("google-chrome")
if not chrome:
    raise SystemExit("Pass the path to Chrome or Chromium")
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp)
    for name in ("findings.js", "findings.css", "workspace.js", "stage.js", "companion.js", "desk.js", "style.css", "vendor/echarts.min.js"):
        (path / name).parent.mkdir(exist_ok=True)
        shutil.copyfile(ui / name, path / name)
    shutil.copyfile(root / "tests/desk_browser.js", path / "desk_browser.js")
    js = (ui / "chat.js").read_text(encoding="utf8")
    assert js.rstrip().endswith("init();")
    (path / "chat.js").write_text(js.rstrip().removesuffix("init();"), encoding="utf8")
    page = (ui / "index.html").read_text(encoding="utf8")
    index = path / "index.html"
    index.write_text(page.replace("</body>", '<script src="desk_browser.js"></script></body>'), encoding="utf8")
    result = subprocess.run([chrome, "--headless", "--disable-gpu", "--no-first-run",
                             f"--user-data-dir={path / 'profile'}", "--virtual-time-budget=2000",
                             "--dump-dom", index.as_uri()], capture_output=True, timeout=45)
    title = result.stdout.decode("utf8", "replace").partition("<title>")[2].partition("</title>")[0]
    if title != "PASS":
        raise SystemExit(title or result.stderr.decode("utf8", "replace")[-1000:])
    print("Call board PASS")

