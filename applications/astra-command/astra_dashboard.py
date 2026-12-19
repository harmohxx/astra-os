#!/usr/bin/env python3
"""ASTRA OS Control Center — offline-first local dashboard.

Renders real telemetry from astra_command, real defensive posture from
sentinel_status, and real tamper-evident audit status from astra_services.
Never invents or simulates metrics.
"""
import argparse
import html
import http.server
import json
import os
from pathlib import Path
import sys
import urllib.parse

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = Path(os.getenv("ASTRA_ROOT", SCRIPT_DIR.parents[1]))
if (ROOT / "applications").is_dir():
    COMMAND_DIR = ROOT / "applications" / "astra-command"
    SENTINEL_DIR = ROOT / "applications" / "astra-sentinel"
    SERVICES_DIR = ROOT / "applications" / "astra-services"
    DEFAULT_STATE_DIR = ROOT / "runtime" / "store"
else:
    COMMAND_DIR = ROOT / "command"
    SENTINEL_DIR = ROOT / "sentinel"
    SERVICES_DIR = Path(os.getenv("ASTRA_SERVICES_DIR", "/usr/lib/astra"))
    DEFAULT_STATE_DIR = Path(os.getenv("ASTRA_STATE_DIR", "/var/lib/astra"))

for _path in (COMMAND_DIR, SENTINEL_DIR, SERVICES_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import astra_command  # noqa: E402
import sentinel_status  # noqa: E402


def _format_bytes(value):
    if value is None:
        return "Unavailable"
    units = ("B", "KB", "MB", "GB", "TB")
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


def _format_uptime(seconds):
    if seconds is None:
        return "Unavailable"
    total = int(seconds)
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {minutes}m"
    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    return f"{minutes}m {secs}s"


def _audit_status():
    state_dir = Path(os.getenv("ASTRA_STATE_DIR", DEFAULT_STATE_DIR))
    db_path = state_dir / "astra.db"
    if not db_path.is_file():
        return {"status": "uninitialized", "path": str(db_path)}
    try:
        import astra_services
        store = astra_services.AstraStore(state_dir)
        store.initialize()
        valid = store.verify_audit()
        store.close()
        return {"status": "verified" if valid else "failed", "path": str(db_path)}
    except Exception as exc:
        return {"status": "error", "path": str(db_path), "detail": str(exc)[:200]}


def collect_snapshot():
    return {
        "system": astra_command.collect(),
        "sentinel": sentinel_status.inspect(),
        "audit": _audit_status(),
    }


def _bar_html(percent):
    if percent is None:
        return '<div class="bar"><div class="fill" style="width:0%"></div></div>'
    clamped = max(0.0, min(100.0, float(percent)))
    return f'<div class="bar"><div class="fill" style="width:{clamped:.1f}%"></div></div>'


def _badge(status):
    s = str(status).lower()
    if s in ("available", "present", "verified"):
        cls = "ok"
    elif s in ("not-installed", "uninitialized", "missing"):
        cls = "warn"
    else:
        cls = "err"
    return f'<span class="badge {cls}">{html.escape(str(status))}</span>'


def render_html(snapshot):
    sys_data = snapshot["system"]
    sentinel = snapshot["sentinel"]
    audit = snapshot["audit"]
    summary = sentinel.get("_summary", {})
    hardening = sentinel.get("_hardening_configs", {})
    win_fw = sentinel.get("_windows_firewall")

    mem = sys_data.get("memory") or {}
    mem_pct = mem.get("used_percent")
    storage = sys_data.get("storage") or {}
    disk_pct = storage.get("used_percent")

    tool_rows = []
    for name in sorted(k for k in sentinel.keys() if not k.startswith("_")):
        info = sentinel[name]
        tool_rows.append(
            f"<tr><td>{html.escape(name)}</td>"
            f"<td>{_badge(info.get('status', 'unknown'))}</td></tr>"
        )

    hardening_rows = []
    for name, info in sorted(hardening.items()):
        path_txt = html.escape(info.get("path") or "—")
        hardening_rows.append(
            f"<tr><td>{html.escape(name)}</td>"
            f"<td>{_badge(info.get('status', 'missing'))}</td>"
            f"<td class=\"mono\">{path_txt}</td></tr>"
        )

    win_fw_html = ""
    if win_fw:
        win_fw_html = (
            f'<div class="card"><h3>Host Firewall (Windows)</h3>'
            f'<p>{_badge(win_fw.get("status", "unknown"))}</p>'
            f'<p class="muted mono">{html.escape(win_fw.get("summary") or "No details")}</p></div>'
        )

    addrs = ", ".join(sys_data.get("local_addresses") or []) or "None resolved"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ASTRA OS Control Center</title>
<style>
  :root {{
    --bg: #0b1220; --panel: #111a2e; --border: #1e2d4a;
    --text: #e6eefc; --muted: #93a4c3; --accent: #38bdf8;
    --ok: #22c55e; --warn: #f59e0b; --err: #ef4444;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
         background: var(--bg); color: var(--text); padding: 24px; }}
  header {{ display: flex; justify-content: space-between; align-items: baseline;
            border-bottom: 1px solid var(--border); padding-bottom: 14px; margin-bottom: 20px; }}
  h1 {{ margin: 0; font-size: 22px; letter-spacing: 0.4px; }}
  h2 {{ margin: 24px 0 12px; font-size: 16px; color: var(--accent); }}
  h3 {{ margin: 0 0 8px; font-size: 13px; color: var(--muted); text-transform: uppercase; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; }}
  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }}
  .big {{ font-size: 24px; font-weight: 600; margin: 4px 0; }}
  .muted {{ color: var(--muted); font-size: 12px; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; word-break: break-all; }}
  .bar {{ height: 8px; background: #1c2944; border-radius: 99px; overflow: hidden; margin-top: 8px; }}
  .fill {{ height: 100%; background: linear-gradient(90deg, #0ea5e9, #38bdf8); }}
  table {{ width: 100%; border-collapse: collapse; background: var(--panel);
           border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
  th, td {{ text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--border); font-size: 13px; }}
  th {{ color: var(--muted); font-weight: 600; background: #0e1627; }}
  tr:last-child td {{ border-bottom: none; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 99px; font-size: 11px; font-weight: 600; }}
  .badge.ok {{ background: rgba(34,197,94,0.16); color: #4ade80; }}
  .badge.warn {{ background: rgba(245,158,11,0.16); color: #fbbf24; }}
  .badge.err {{ background: rgba(239,68,68,0.16); color: #f87171; }}
  .two {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }}
</style>
</head>
<body>
  <header>
    <div>
      <h1>ASTRA OS Control Center</h1>
      <div class="muted">Real local telemetry &amp; security posture — no simulated data</div>
    </div>
    <div class="muted mono">{html.escape(sys_data.get("collected_at", ""))}</div>
  </header>

  <div class="grid">
    <div class="card">
      <h3>Host</h3>
      <div class="big">{html.escape(sys_data.get("hostname", "unknown"))}</div>
      <div class="muted">{html.escape(sys_data.get("platform", ""))}</div>
      <div class="muted">Uptime: {_format_uptime(sys_data.get("uptime_seconds"))}</div>
    </div>
    <div class="card">
      <h3>Memory</h3>
      <div class="big">{f"{mem_pct:.1f}%" if mem_pct is not None else "Unavailable"}</div>
      <div class="muted">{_format_bytes(mem.get("used_bytes"))} / {_format_bytes(mem.get("total_bytes"))}</div>
      {_bar_html(mem_pct)}
    </div>
    <div class="card">
      <h3>Storage ({html.escape(storage.get("path", "/"))})</h3>
      <div class="big">{f"{disk_pct:.1f}%" if disk_pct is not None else "Unavailable"}</div>
      <div class="muted">{_format_bytes(storage.get("used_bytes"))} / {_format_bytes(storage.get("total_bytes"))}</div>
      {_bar_html(disk_pct)}
    </div>
    <div class="card">
      <h3>Security Readiness</h3>
      <div class="big">{summary.get("hardening_configs_present", 0)}/{summary.get("hardening_configs_total", 0)} configs</div>
      <div class="muted">{summary.get("available_tools", 0)}/{summary.get("total_tools", 0)} local tools available</div>
      <div style="margin-top:8px;">Audit chain: {_badge(audit.get("status", "unknown"))}</div>
    </div>
  </div>

  <div class="grid" style="margin-top:14px;">
    <div class="card">
      <h3>CPU &amp; Runtime</h3>
      <div class="muted">Cores: {html.escape(str(sys_data.get("cpu_count")))} | Arch: {html.escape(str(sys_data.get("architecture")))} | Python: {html.escape(str(sys_data.get("python_version")))}</div>
      <div class="muted">Load average: {html.escape(str(sys_data.get("load_average")))}</div>
    </div>
    <div class="card">
      <h3>Local Network Addresses</h3>
      <div class="muted mono">{html.escape(addrs)}</div>
    </div>
    {win_fw_html}
  </div>

  <div class="two">
    <div>
      <h2>Hardening Baseline</h2>
      <table>
        <thead><tr><th>Control</th><th>Status</th><th>Path</th></tr></thead>
        <tbody>{"".join(hardening_rows)}</tbody>
      </table>
    </div>
    <div>
      <h2>Defensive &amp; Security Tooling</h2>
      <table>
        <thead><tr><th>Tool</th><th>Local Status</th></tr></thead>
        <tbody>{"".join(tool_rows)}</tbody>
      </table>
    </div>
  </div>
</body>
</html>
"""


def _make_handler():
    class DashboardHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/snapshot":
                payload = json.dumps(collect_snapshot(), indent=2).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            if parsed.path in ("/", "/index.html"):
                body = render_html(collect_snapshot()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_response(404)
            self.end_headers()

        def log_message(self, format, *args):  # noqa: A002
            return

    return DashboardHandler


def main():
    parser = argparse.ArgumentParser(description="ASTRA OS Control Center dashboard")
    parser.add_argument("--output", "-o", help="Write static HTML snapshot to this path")
    parser.add_argument("--serve", action="store_true", help="Serve live loopback dashboard on 127.0.0.1")
    parser.add_argument("--port", type=int, default=8787, help="Loopback port for --serve")
    parser.add_argument("--json", action="store_true", help="Print snapshot JSON instead of HTML")
    args = parser.parse_args()

    snapshot = collect_snapshot()
    if args.json:
        print(json.dumps(snapshot, indent=2, sort_keys=True))
        return 0
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(render_html(snapshot), encoding="utf-8")
        print(f"Wrote ASTRA Control Center dashboard to {out_path}")
        return 0
    if args.serve:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), _make_handler())
        print(f"Serving ASTRA Control Center at http://127.0.0.1:{server.server_port}/")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            server.server_close()
        return 0

    default_out = ROOT / "runtime" / "astra_dashboard.html"
    default_out.parent.mkdir(parents=True, exist_ok=True)
    default_out.write_text(render_html(snapshot), encoding="utf-8")
    print(f"Wrote ASTRA Control Center dashboard to {default_out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
