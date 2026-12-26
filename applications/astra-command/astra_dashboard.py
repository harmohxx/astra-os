#!/usr/bin/env python3
"""ASTRA OS Control Center — offline-first interactive local dashboard.

Renders real telemetry from astra_command, real defensive posture from
sentinel_status, Shield/Compliance/Attestation status, Connect profiles,
and an authenticated loopback REST proxy to astra_api.py (127.0.0.1:8765)
for live Cases, Timeline, Incidents, Entities, Tactical Map, and Audit Logs.
Never invents or simulates metrics.
"""
import argparse
import html
import http.server
import json
import os
from pathlib import Path
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = Path(os.getenv("ASTRA_ROOT", SCRIPT_DIR.parents[1]))
if (ROOT / "applications").is_dir():
    COMMAND_DIR = ROOT / "applications" / "astra-command"
    SENTINEL_DIR = ROOT / "applications" / "astra-sentinel"
    SERVICES_DIR = ROOT / "applications" / "astra-services"
    ATTEST_DIR = ROOT / "applications" / "astra-attest"
    CONNECT_DIR = ROOT / "applications" / "astra-connect"
    DEFAULT_STATE_DIR = ROOT / "runtime" / "store"
else:
    COMMAND_DIR = ROOT / "command"
    SENTINEL_DIR = ROOT / "sentinel"
    ATTEST_DIR = ROOT / "attest"
    CONNECT_DIR = ROOT / "connect"
    SERVICES_DIR = Path(os.getenv("ASTRA_SERVICES_DIR", "/usr/lib/astra"))
    DEFAULT_STATE_DIR = Path(os.getenv("ASTRA_STATE_DIR", "/var/lib/astra"))

for _path in (COMMAND_DIR, SENTINEL_DIR, SERVICES_DIR, ATTEST_DIR, CONNECT_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import astra_command  # noqa: E402
import sentinel_status  # noqa: E402

DEFAULT_API_BASE = os.getenv("ASTRA_API_URL", "http://127.0.0.1:8765").rstrip("/")
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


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


_SNAPSHOT_LOCK = threading.Lock()
_SNAPSHOT_CACHE = {"ts": 0.0, "data": None}
_SNAPSHOT_TTL = 15.0


def collect_snapshot(force=False):
    now_ts = time.monotonic()
    with _SNAPSHOT_LOCK:
        if not force and _SNAPSHOT_CACHE["data"] is not None and (now_ts - _SNAPSHOT_CACHE["ts"]) < _SNAPSHOT_TTL:
            return _SNAPSHOT_CACHE["data"]
        data = {
            "system": astra_command.collect(),
            "sentinel": sentinel_status.inspect(),
            "audit": _audit_status(),
        }
        _SNAPSHOT_CACHE["ts"] = time.monotonic()
        _SNAPSHOT_CACHE["data"] = data
        return data


def collect_security():
    payload = {"shield": None, "firewall_policy": None, "compliance": None, "attestation": None}
    try:
        import astra_shield
        shield = astra_shield.get_status()
        payload["shield"] = shield
        policy_path = shield.get("firewall_policy_file")
        if policy_path and Path(policy_path).is_file():
            payload["firewall_policy"] = Path(policy_path).read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        payload["shield_error"] = str(exc)[:200]
    try:
        import astra_compliance
        payload["compliance"] = astra_compliance.run_assessment()
    except Exception as exc:
        payload["compliance_error"] = str(exc)[:200]
    try:
        import astra_attest
        payload["attestation"] = astra_attest.collect()
    except Exception as exc:
        payload["attestation_error"] = str(exc)[:200]
    return payload


def collect_connect():
    try:
        import astra_connect
        if hasattr(astra_connect, "load_profiles"):
            return {"profiles": astra_connect.load_profiles()}
        if hasattr(astra_connect, "DEFAULT_PROFILES"):
            return {"profiles": astra_connect.DEFAULT_PROFILES}
    except Exception as exc:
        return {"profiles": [], "error": str(exc)[:200]}
    profile_file = ROOT / "runtime" / "connect_profiles.json"
    if profile_file.is_file():
        try:
            return {"profiles": json.loads(profile_file.read_text(encoding="utf-8"))}
        except Exception as exc:
            return {"profiles": [], "error": str(exc)[:200]}
    return {"profiles": []}


def _validate_api_base(api_base):
    parsed = urllib.parse.urlparse(api_base)
    if parsed.scheme not in ("http", "https") or (parsed.hostname or "") not in LOOPBACK_HOSTS:
        raise ValueError("ASTRA API proxy only permits loopback hosts")
    return api_base.rstrip("/")


def _bar_html(percent):
    if percent is None:
        return '<div class="bar"><div class="fill" style="width:0%"></div></div>'
    clamped = max(0.0, min(100.0, float(percent)))
    return f'<div class="bar"><div class="fill" style="width:{clamped:.1f}%"></div></div>'


def _badge(status):
    s = str(status).lower()
    if s in ("available", "present", "verified", "pass", "enabled", "ok"):
        cls = "ok"
    elif s in ("not-installed", "uninitialized", "missing", "not_verified", "unavailable", "disabled"):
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
            f'<td class="mono">{path_txt}</td></tr>'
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
    --bg: #070d17; --panel: #0f192b; --panel2: #0b1322; --border: #1e2f4f;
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
          border-radius: 8px; padding: 8px 13px; cursor: pointer; font-size: 13px; font-weight: 600; }}
  .tab.active {{ background: rgba(224,182,92,0.14); color: var(--accent); border-color: var(--accent); }}
  .pane {{ display: none; }}
  .pane.active {{ display: block; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 14px; }}
  .card {{ background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }}
  .big {{ font-size: 24px; font-weight: 600; margin: 4px 0; }}
  .muted {{ color: var(--muted); font-size: 12px; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; word-break: break-all; }}
  pre.policy {{ background: var(--panel2); border: 1px solid var(--border); border-radius: 8px; padding: 12px;
                overflow-x: auto; font-size: 12px; color: #dbeafe; max-height: 280px; margin: 8px 0 0; }}
  .bar {{ height: 8px; background: #1c2944; border-radius: 99px; overflow: hidden; margin-top: 8px; }}
  .fill {{ height: 100%; background: linear-gradient(90deg, #e0b65c, #38bdf8); }}
  table {{ width: 100%; border-collapse: collapse; background: var(--panel);
           border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }}
  th, td {{ text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--border); font-size: 13px; }}
  th {{ color: var(--muted); font-weight: 600; background: var(--panel2); }}
  tr:last-child td {{ border-bottom: none; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 99px; font-size: 11px; font-weight: 600; }}
  .badge.ok {{ background: rgba(34,197,94,0.16); color: #4ade80; }}
  .badge.warn {{ background: rgba(245,158,11,0.16); color: #fbbf24; }}
  .badge.err {{ background: rgba(239,68,68,0.16); color: #f87171; }}
  .two {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; }}
  .pill {{ background: #13223b; border: 1px solid var(--border); border-radius: 99px; padding: 4px 10px; font-size: 11px; color: var(--muted); }}
  input, select, textarea {{ width: 100%; background: var(--panel2); color: var(--text); border: 1px solid var(--border);
                             border-radius: 6px; padding: 8px 10px; font-size: 13px; margin-bottom: 8px; }}
  button.btn {{ background: var(--accent); color: #070d17; border: none; border-radius: 6px;
                padding: 8px 14px; font-weight: 700; font-size: 13px; cursor: pointer; }}
  button.btn.sec {{ background: #1b2c49; color: var(--text); border: 1px solid var(--border); }}
  #geo-canvas {{ width: 100%; height: 340px; background: #040914; border: 1px solid var(--border); border-radius: 8px; display: block; }}
  .msg {{ font-size: 12px; margin-top: 6px; color: var(--accent2); }}
</style>
</head>
<body>
  <header>
    <div>
      <h1>ASTRA OS Control Center</h1>
      <div class="muted">Live telemetry, Shield &amp; Compliance, Tactical Map, and authenticated record store — no simulated data</div>
    </div>
    <div style="display:flex;gap:8px;align-items:center;">
      <span id="live-pill" class="pill">Static snapshot</span>
      <span id="ts" class="muted mono">{html.escape(sys_data.get("collected_at", ""))}</span>
    </div>
  </header>

  <div class="tabs">
    <button class="tab active" data-pane="overview">Overview</button>
    <button class="tab" data-pane="security">Hardening &amp; Tools</button>
    <button class="tab" data-pane="shield">Shield &amp; Firewall</button>
    <button class="tab" data-pane="compliance">Compliance &amp; Attest</button>
    <button class="tab" data-pane="records">Cases &amp; Records</button>
    <button class="tab" data-pane="map">Tactical Map</button>
    <button class="tab" data-pane="connect">Connect</button>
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

  <section id="pane-shield" class="pane">
    <div class="card">
      <h3>Shield Tools (nftables, Tor, MAC Spoofing, USBGuard)</h3>
      <div id="shield-body" class="muted">Loading live security posture...</div>
    </div>
    <div class="card" style="margin-top:14px;">
      <h3>Active nftables Policy File (Read-only)</h3>
      <pre id="firewall-policy" class="policy">Unavailable in static snapshot mode.</pre>
    </div>
  </section>

  <section id="pane-compliance" class="pane">
    <div class="two">
      <div class="card">
        <h3>CIS / NIST SP 800-53 Self-Assessment</h3>
        <div id="compliance-body" class="muted">Loading compliance checks...</div>
      </div>
      <div class="card">
        <h3>UEFI Secure Boot &amp; TPM 2.0 Attestation</h3>
        <div id="attest-body" class="muted">Loading attestation state...</div>
      </div>
    </div>
  </section>

  <section id="pane-records" class="pane">
    <div class="two">
      <div class="card">
        <h3>Session (Loopback API 127.0.0.1:8765)</h3>
        <div id="auth-state" class="muted" style="margin-bottom:8px;">Signed out — audit store: {html.escape(str(audit.get("status", "unknown")).upper())}</div>
        <div id="login-form">
          <input id="login-user" placeholder="Username">
          <input id="login-pass" type="password" placeholder="Password">
          <button class="btn" id="btn-login">Sign In</button>
        </div>
        <div id="logout-box" style="display:none;">
          <button class="btn sec" id="btn-logout">Sign Out</button>
          <button class="btn sec" id="btn-refresh-records">Refresh Records</button>
        </div>
        <div id="auth-msg" class="msg"></div>
        <div id="counts-sub" class="muted" style="margin-top:10px;">{html.escape(counts_summary)}</div>
      </div>
      <div class="card">
        <h3>Create Case</h3>
        <input id="case-title" placeholder="Case title">
        <input id="case-scope" placeholder="Authorized scope">
        <select id="case-class">
          <option value="UNCLASSIFIED">UNCLASSIFIED</option>
          <option value="INTERNAL">INTERNAL</option>
          <option value="RESTRICTED">RESTRICTED</option>
          <option value="SENSITIVE">SENSITIVE</option>
        </select>
        <button class="btn" id="btn-create-case">Create Case</button>
        <div id="case-msg" class="msg"></div>
      </div>
    </div>
    <div class="two" style="margin-top:14px;">
      <div class="card">
        <h3>Cases</h3>
        <div id="cases-list" class="muted">Sign in to view cases.</div>
      </div>
      <div class="card">
        <h3>Create Incident</h3>
        <input id="inc-title" placeholder="Incident title">
        <div style="display:flex;gap:8px;">
          <input id="inc-cat" placeholder="Category (e.g. infra)">
          <select id="inc-sev"><option>low</option><option>medium</option><option selected>high</option><option>critical</option></select>
        </div>
        <div style="display:flex;gap:8px;">
          <input id="inc-lat" placeholder="Latitude (optional)">
          <input id="inc-lon" placeholder="Longitude (optional)">
        </div>
        <button class="btn" id="btn-create-inc">Record Incident</button>
        <div id="inc-msg" class="msg"></div>
      </div>
    </div>
    <div class="card" style="margin-top:14px;">
      <h3>Recent Audit Log (Auditor / Admin only)</h3>
      <div id="audit-list" class="muted">Sign in to inspect audit chain entries.</div>
    </div>
  </section>

  <section id="pane-map" class="pane">
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
        <h3 style="margin:0;">Offline Tactical GeoJSON Map</h3>
        <button class="btn sec" id="btn-refresh-map">Reload GeoJSON</button>
      </div>
      <canvas id="geo-canvas" width="960" height="340"></canvas>
      <div id="map-msg" class="muted" style="margin-top:8px;">Sign in on the Cases &amp; Records tab to plot stored GeoJSON points and incidents.</div>
    </div>
  </section>

  <section id="pane-connect" class="pane">
    <div class="card">
      <h3>Hardware &amp; Public Feed Registry</h3>
      <div id="connect-body" class="muted">Loading sensor and feed profiles...</div>
    </div>
  </section>

<script>
  const state = {{ token: sessionStorage.getItem('astra_session') || '' }};
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));

  function showTab(name) {{
    const target = document.getElementById('pane-' + name) ? name : 'overview';
    document.querySelectorAll('.tab').forEach(b => b.classList.toggle('active', b.dataset.pane === target));
    document.querySelectorAll('.pane').forEach(p => p.classList.toggle('active', p.id === 'pane-' + target));
    if (location.hash !== '#' + target) history.replaceState(null, '', '#' + target);
    if (target === 'shield' || target === 'compliance') loadSecurity();
    if (target === 'connect') loadConnect();
    if (target === 'map') drawMap();
  }}
  document.querySelectorAll('.tab').forEach(btn => btn.addEventListener('click', () => showTab(btn.dataset.pane)));

  async function apiCall(path, method = 'GET', body = null) {{
    const headers = {{}};
    if (state.token) headers['Authorization'] = 'Bearer ' + state.token;
    if (body) headers['Content-Type'] = 'application/json';
    const res = await fetch('/api/v1' + path, {{ method, headers, body: body ? JSON.stringify(body) : undefined, cache: 'no-store' }});
    const data = await res.json().catch(() => ({{}}));
    return {{ ok: res.ok, status: res.status, data }};
  }}

  async function loadSecurity() {{
    if (!location.protocol.startsWith('http')) return;
    try {{
      const res = await fetch('/api/security', {{ cache: 'no-store' }});
      if (!res.ok) return;
      const d = await res.json();
      if (d.shield) {{
        const rows = Object.entries(d.shield)
          .filter(([k]) => k !== 'firewall_policy_file')
          .map(([k, v]) => `<tr><td>${{esc(k)}}</td><td><span class="badge ${{v.status==='available'?'ok':'warn'}}">${{esc(v.status)}}</span></td><td class="mono">${{esc(v.path||'—')}}</td></tr>`).join('');
        document.getElementById('shield-body').innerHTML = `<table><thead><tr><th>Tool</th><th>Status</th><th>Path</th></tr></thead><tbody>${{rows}}</tbody></table>`;
      }}
      document.getElementById('firewall-policy').textContent = d.firewall_policy || 'Policy file unavailable.';
      if (d.compliance && d.compliance.checks) {{
        const crows = d.compliance.checks.map(c =>
          `<tr><td class="mono">${{esc(c.control_id)}}</td><td>${{esc(c.title)}}</td><td><span class="badge ${{c.status==='PASS'?'ok':(c.status==='FAIL'?'err':'warn')}}">${{esc(c.status)}}</span></td></tr>`
        ).join('');
        document.getElementById('compliance-body').innerHTML = `<table><thead><tr><th>Control</th><th>Check</th><th>Result</th></tr></thead><tbody>${{crows}}</tbody></table>`;
      }}
      if (d.attestation) {{
        const a = d.attestation;
        document.getElementById('attest-body').innerHTML =
          `<p>Secure Boot: <strong>${{esc(a.secure_boot ? a.secure_boot.state : 'unknown')}}</strong></p>` +
          `<p>TPM 2.0: <strong>${{esc(a.tpm ? a.tpm.state : 'unknown')}}</strong></p>` +
          `<p class="muted mono">Collected: ${{esc(a.collected_at || '')}}</p>`;
      }}
    }} catch (e) {{}}
  }}

  async function loadConnect() {{
    if (!location.protocol.startsWith('http')) return;
    try {{
      const res = await fetch('/api/connect', {{ cache: 'no-store' }});
      if (!res.ok) return;
      const d = await res.json();
      const profiles = Array.isArray(d.profiles) ? d.profiles : Object.values(d.profiles || {{}});
      if (!profiles.length) {{
        document.getElementById('connect-body').textContent = 'No profiles configured.';
        return;
      }}
      const rows = profiles.map(p =>
        `<tr><td>${{esc(p.name || p.id)}}</td><td>${{esc(p.category || p.type || '')}}</td><td><span class="badge ${{p.enabled?'ok':'warn'}}">${{p.enabled?'enabled':'disabled'}}</span></td></tr>`
      ).join('');
      document.getElementById('connect-body').innerHTML = `<table><thead><tr><th>Profile</th><th>Type</th><th>State</th></tr></thead><tbody>${{rows}}</tbody></table>`;
    }} catch (e) {{}}
  }}

  function syncAuthUi() {{
    const signedIn = Boolean(state.token);
    document.getElementById('login-form').style.display = signedIn ? 'none' : 'block';
    document.getElementById('logout-box').style.display = signedIn ? 'block' : 'none';
    document.getElementById('auth-state').textContent = signedIn ? 'Authenticated session active' : 'Signed out';
  }}

  async function refreshRecords() {{
    if (!state.token) return;
    const c = await apiCall('/cases');
    if (c.ok && c.data.cases) {{
      document.getElementById('cases-list').innerHTML = c.data.cases.length
        ? `<table><thead><tr><th>ID</th><th>Title</th><th>Label</th></tr></thead><tbody>${{c.data.cases.map(x => `<tr><td class="mono">${{esc(x.case_id)}}</td><td>${{esc(x.title)}}</td><td><span class="badge warn">${{esc(x.classification)}}</span></td></tr>`).join('')}}</tbody></table>`
        : 'No cases yet.';
    }} else if (c.status === 401) {{
      state.token = ''; sessionStorage.removeItem('astra_session'); syncAuthUi();
    }}
    const a = await apiCall('/audit?limit=15');
    if (a.ok && a.data.entries) {{
      document.getElementById('audit-list').innerHTML =
        `<p>Chain valid: <strong>${{a.data.audit_valid ? 'YES' : 'NO'}}</strong></p>` +
        `<table><thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Object</th></tr></thead><tbody>${{a.data.entries.map(e => `<tr><td class="mono">${{esc(e.occurred_at)}}</td><td>${{esc(e.actor)}}</td><td class="mono">${{esc(e.action)}}</td><td class="mono">${{esc(e.object_id)}}</td></tr>`).join('')}}</tbody></table>`;
    }} else {{
      document.getElementById('audit-list').textContent = a.status === 401 ? 'Requires auditor or administrator role.' : 'API unavailable.';
    }}
  }}

  async function drawMap() {{
    const canvas = document.getElementById('geo-canvas');
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#040914'; ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = '#152544'; ctx.lineWidth = 1;
    for (let x = 0; x <= canvas.width; x += canvas.width / 12) {{ ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, canvas.height); ctx.stroke(); }}
    for (let y = 0; y <= canvas.height; y += canvas.height / 6) {{ ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(canvas.width, y); ctx.stroke(); }}
    if (!state.token) return;
    const g = await apiCall('/geo');
    if (!g.ok || !g.data.features) {{ document.getElementById('map-msg').textContent = 'Unable to load GeoJSON (is astra-services API running on 127.0.0.1:8765?).'; return; }}
    g.data.features.forEach(f => {{
      const [lon, lat] = f.geometry.coordinates;
      const x = ((lon + 180) / 360) * canvas.width;
      const y = ((90 - lat) / 180) * canvas.height;
      ctx.fillStyle = f.properties.kind === 'incident' ? '#ef4444' : '#e0b65c';
      ctx.beginPath(); ctx.arc(x, y, 5, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#eef3fb'; ctx.font = '11px sans-serif';
      ctx.fillText(f.properties.title || f.properties.category || f.properties.id, x + 8, y + 4);
    }});
    document.getElementById('map-msg').textContent = `Plotted ${{g.data.features.length}} stored record(s) from /v1/geo.`;
  }}

  document.getElementById('btn-login').addEventListener('click', async () => {{
    const username = document.getElementById('login-user').value.trim();
    const password = document.getElementById('login-pass').value;
    const r = await apiCall('/sessions', 'POST', {{ username, password }});
    if (r.ok && r.data.session_id) {{
      state.token = r.data.session_id;
      sessionStorage.setItem('astra_session', state.token);
      document.getElementById('auth-msg').textContent = 'Signed in.';
      syncAuthUi(); refreshRecords();
    }} else {{
      document.getElementById('auth-msg').textContent = 'Sign-in failed: ' + (r.data.error || ('HTTP ' + r.status));
    }}
  }});
  document.getElementById('btn-logout').addEventListener('click', async () => {{
    await apiCall('/sessions/current', 'DELETE');
    state.token = ''; sessionStorage.removeItem('astra_session'); syncAuthUi();
    document.getElementById('cases-list').textContent = 'Signed out.';
    document.getElementById('audit-list').textContent = 'Signed out.';
  }});
  document.getElementById('btn-refresh-records').addEventListener('click', refreshRecords);
  document.getElementById('btn-refresh-map').addEventListener('click', drawMap);
  document.getElementById('btn-create-case').addEventListener('click', async () => {{
    const r = await apiCall('/cases', 'POST', {{
      title: document.getElementById('case-title').value.trim(),
      scope: document.getElementById('case-scope').value.trim(),
      classification: document.getElementById('case-class').value,
    }});
    document.getElementById('case-msg').textContent = r.ok ? 'Created ' + r.data.case_id : 'Error: ' + (r.data.error || r.status);
    if (r.ok) refreshRecords();
  }});
  document.getElementById('btn-create-inc').addEventListener('click', async () => {{
    const lat = document.getElementById('inc-lat').value.trim();
    const lon = document.getElementById('inc-lon').value.trim();
    const payload = {{
      title: document.getElementById('inc-title').value.trim(),
      category: document.getElementById('inc-cat').value.trim() || 'general',
      severity: document.getElementById('inc-sev').value,
      source: 'control-center',
    }};
    if (lat !== '' && lon !== '') {{ payload.latitude = parseFloat(lat); payload.longitude = parseFloat(lon); }}
    const r = await apiCall('/incidents', 'POST', payload);
    document.getElementById('inc-msg').textContent = r.ok ? 'Recorded ' + r.data.incident_id : 'Error: ' + (r.data.error || r.status);
    if (r.ok) {{ refreshRecords(); drawMap(); }}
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
    syncAuthUi();
    if (state.token) refreshRecords();
    if (location.hash) showTab(location.hash.slice(1));
  }}
</script>
</body>
</html>
"""


def _make_handler(api_base=DEFAULT_API_BASE):
    safe_base = _validate_api_base(api_base)

    class DashboardHandler(http.server.BaseHTTPRequestHandler):
        def _send_json(self, code, payload):
            raw = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _proxy(self, method):
            parsed = urllib.parse.urlparse(self.path)
            upstream_path = parsed.path[len("/api"):]
            if parsed.query:
                upstream_path += "?" + parsed.query
            url = f"{safe_base}{upstream_path}"
            body = None
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length > 0:
                if length > 65536:
                    return self._send_json(400, {"error": "request too large"})
                body = self.rfile.read(length)
            headers = {}
            for key in ("Authorization", "X-ASTRA-Session", "Content-Type"):
                val = self.headers.get(key)
                if val:
                    headers[key] = val
            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    raw = resp.read()
                    self.send_response(resp.status)
                    self.send_header("Content-Type", resp.headers.get("Content-Type", "application/json"))
                    self.send_header("Content-Length", str(len(raw)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(raw)
            except urllib.error.HTTPError as exc:
                raw = exc.read()
                self.send_response(exc.code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
            except Exception as exc:
                self._send_json(502, {"error": f"ASTRA API unavailable ({exc})"})

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/snapshot":
                query = urllib.parse.parse_qs(parsed.query)
                force = (query.get("fresh") or ["0"])[0] in ("1", "true", "yes")
                return self._send_json(200, collect_snapshot(force=force))
            if parsed.path == "/api/security":
                return self._send_json(200, collect_security())
            if parsed.path == "/api/connect":
                return self._send_json(200, collect_connect())
            if parsed.path.startswith("/api/v1/"):
                return self._proxy("GET")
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

        def do_POST(self):
            if urllib.parse.urlparse(self.path).path.startswith("/api/v1/"):
                return self._proxy("POST")
            self.send_response(404)
            self.end_headers()

        def do_DELETE(self):
            if urllib.parse.urlparse(self.path).path.startswith("/api/v1/"):
                return self._proxy("DELETE")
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
    parser.add_argument("--api-url", default=DEFAULT_API_BASE, help="Loopback ASTRA REST API base URL")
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
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), _make_handler(args.api_url))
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
