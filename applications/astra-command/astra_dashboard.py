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
        return {"status": "uninitialized", "path": str(db_path), "counts": {}}
    try:
        import astra_services
        store = astra_services.AstraStore(state_dir)
        store.initialize()
        valid = store.verify_audit()
        counts = store.summary_counts() if hasattr(store, "summary_counts") else {}
        store.close()
        return {"status": "verified" if valid else "failed", "path": str(db_path), "counts": counts}
    except Exception as exc:
        return {"status": "error", "path": str(db_path), "detail": str(exc)[:200], "counts": {}}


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

    counts = audit.get("counts") or {}
    counts_summary = (
        f"Cases: {counts.get('cases', 0)} · Evidence: {counts.get('evidence', 0)} · "
        f"Incidents: {counts.get('emergency_incidents', 0)} · Geo: {counts.get('geo_records', 0)}"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ASTRA OS Control Center</title>
<style>
  :root {{
    --bg: #070d17; --panel: #0f192b; --border: #1e2f4f;
    --text: #eef3fb; --muted: #8fa3c4; --accent: #e0b65c; --accent2: #38bdf8;
    --ok: #22c55e; --warn: #f59e0b; --err: #ef4444;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
         background: var(--bg); color: var(--text); padding: 24px; }}
  header {{ display: flex; justify-content: space-between; align-items: center; gap: 16px;
            border-bottom: 1px solid var(--border); padding-bottom: 14px; margin-bottom: 18px; flex-wrap: wrap; }}
  h1 {{ margin: 0; font-size: 22px; letter-spacing: 0.4px; color: var(--accent); }}
  h2 {{ margin: 18px 0 10px; font-size: 15px; color: var(--accent2); }}
  h3 {{ margin: 0 0 8px; font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.6px; }}
  .tabs {{ display: flex; gap: 8px; margin-bottom: 18px; flex-wrap: wrap; }}
  .tab {{ background: var(--panel); color: var(--muted); border: 1px solid var(--border);
          border-radius: 8px; padding: 8px 14px; cursor: pointer; font-size: 13px; font-weight: 600; }}
  .tab.active {{ background: rgba(224,182,92,0.14); color: var(--accent); border-color: var(--accent); }}
  .pane {{ display: none; }}
  .pane.active {{ display: block; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; }}
  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }}
  .big {{ font-size: 24px; font-weight: 600; margin: 4px 0; }}
  .muted {{ color: var(--muted); font-size: 12px; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; word-break: break-all; }}
  .bar {{ height: 8px; background: #1c2944; border-radius: 99px; overflow: hidden; margin-top: 8px; }}
  .fill {{ height: 100%; background: linear-gradient(90deg, #e0b65c, #38bdf8); }}
  table {{ width: 100%; border-collapse: collapse; background: var(--panel);
           border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
  th, td {{ text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--border); font-size: 13px; }}
  th {{ color: var(--muted); font-weight: 600; background: #0b1322; }}
  tr:last-child td {{ border-bottom: none; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 99px; font-size: 11px; font-weight: 600; }}
  .badge.ok {{ background: rgba(34,197,94,0.16); color: #4ade80; }}
  .badge.warn {{ background: rgba(245,158,11,0.16); color: #fbbf24; }}
  .badge.err {{ background: rgba(239,68,68,0.16); color: #f87171; }}
  .two {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }}
  .pill {{ background: #13223b; border: 1px solid var(--border); border-radius: 99px; padding: 4px 10px; font-size: 11px; color: var(--muted); }}
</style>
</head>
<body>
  <header>
    <div>
      <h1>ASTRA OS Control Center</h1>
      <div class="muted">Real local telemetry, hardening posture &amp; record store — no simulated data</div>
    </div>
    <div style="display:flex;gap:8px;align-items:center;">
      <span id="live-pill" class="pill">Static snapshot</span>
      <span id="ts" class="muted mono">{html.escape(sys_data.get("collected_at", ""))}</span>
    </div>
  </header>

  <div class="tabs">
    <button class="tab active" data-pane="overview">Overview</button>
    <button class="tab" data-pane="security">Hardening &amp; Tools</button>
    <button class="tab" data-pane="records">Local Records</button>
  </div>

  <section id="pane-overview" class="pane active">
    <div class="grid">
      <div class="card">
        <h3>Host</h3>
        <div id="host-name" class="big">{html.escape(sys_data.get("hostname", "unknown"))}</div>
        <div class="muted">{html.escape(sys_data.get("platform", ""))}</div>
        <div id="host-uptime" class="muted">Uptime: {_format_uptime(sys_data.get("uptime_seconds"))}</div>
      </div>
      <div class="card">
        <h3>Memory</h3>
        <div id="mem-pct" class="big">{f"{mem_pct:.1f}%" if mem_pct is not None else "Unavailable"}</div>
        <div id="mem-sub" class="muted">{_format_bytes(mem.get("used_bytes"))} / {_format_bytes(mem.get("total_bytes"))}</div>
        {_bar_html(mem_pct)}
      </div>
      <div class="card">
        <h3>Storage ({html.escape(storage.get("path", "/"))})</h3>
        <div id="disk-pct" class="big">{f"{disk_pct:.1f}%" if disk_pct is not None else "Unavailable"}</div>
        <div id="disk-sub" class="muted">{_format_bytes(storage.get("used_bytes"))} / {_format_bytes(storage.get("total_bytes"))}</div>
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
  </section>

  <section id="pane-security" class="pane">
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
  </section>

  <section id="pane-records" class="pane">
    <div class="grid">
      <div class="card">
        <h3>Audit Chain</h3>
        <div class="big">{html.escape(str(audit.get("status", "unknown")).upper())}</div>
        <div class="muted mono">{html.escape(audit.get("path", ""))}</div>
      </div>
      <div class="card">
        <h3>Stored Operational Records</h3>
        <div id="counts-sub" class="muted" style="margin-top:6px;">{html.escape(counts_summary)}</div>
        <div class="muted" style="margin-top:10px;">Loopback REST API: <span class="mono">http://127.0.0.1:8765/health</span></div>
      </div>
    </div>
  </section>

<script>
  document.querySelectorAll('.tab').forEach(btn => {{
    btn.addEventListener('click', () => {{
      document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.pane').forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById('pane-' + btn.dataset.pane).classList.add('active');
    }});
  }});
  if (location.protocol.startsWith('http')) {{
    const pill = document.getElementById('live-pill');
    const refresh = async () => {{
      try {{
        const res = await fetch('/api/snapshot', {{cache: 'no-store'}});
        if (!res.ok) return;
        const data = await res.json();
        pill.textContent = 'Live · auto-refresh 5s';
        pill.style.color = '#4ade80';
        document.getElementById('ts').textContent = data.system.collected_at || '';
        const mem = data.system.memory || {{}};
        if (mem.used_percent != null) document.getElementById('mem-pct').textContent = mem.used_percent.toFixed(1) + '%';
        const c = (data.audit && data.audit.counts) || {{}};
        document.getElementById('counts-sub').textContent =
          `Cases: ${{c.cases||0}} · Evidence: ${{c.evidence||0}} · Incidents: ${{c.emergency_incidents||0}} · Geo: ${{c.geo_records||0}}`;
      }} catch (e) {{
        pill.textContent = 'Offline';
        pill.style.color = '#fbbf24';
      }}
    }};
    refresh();
    setInterval(refresh, 5000);
  }}
</script>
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
