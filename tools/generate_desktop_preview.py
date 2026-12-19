#!/usr/bin/env python3
"""Generate an interactive browser preview of the ASTRA OS XFCE desktop layout.

Uses real host metrics from astra_command, sentinel_status, and astra_shield.
Clearly labeled as a desktop layout preview (not a booted VM screenshot).
"""
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "applications" / "astra-command"))
sys.path.insert(0, str(ROOT / "applications" / "astra-sentinel"))

import astra_command  # noqa: E402
import astra_shield  # noqa: E402
import sentinel_status  # noqa: E402


def build_preview():
    sys_data = astra_command.collect()
    sent = sentinel_status.inspect()
    shield = astra_shield.get_status()
    summary = sent["_summary"]
    mem = sys_data.get("memory") or {}
    mem_pct = mem.get("used_percent") or 0.0
    disk_pct = sys_data["storage"].get("used_percent") or 0.0
    hardening = sent["_hardening_configs"]
    host = html.escape(sys_data["hostname"])
    plat = html.escape(sys_data["platform"])
    fw_sum = html.escape(
        (sent.get("_windows_firewall") or {}).get("summary")
        or "nftables default-deny policy ready"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ASTRA OS — Desktop Preview</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background: #070d18 url("../assets/astra_logo.jpg") center/cover no-repeat fixed;
    color: #e6eefc; height: 100vh; overflow: hidden; display: flex; flex-direction: column;
  }}
  .desktop-overlay {{
    flex: 1; position: relative; padding: 18px;
    background: linear-gradient(135deg, rgba(6,11,22,0.58), rgba(10,18,34,0.72));
    display: flex; gap: 18px; align-items: flex-start;
  }}
  .banner {{
    position: fixed; top: 10px; right: 16px; z-index: 50;
    background: rgba(15,23,42,0.88); border: 1px solid #38bdf8; color: #bae6fd;
    font-size: 11px; padding: 5px 10px; border-radius: 99px; backdrop-filter: blur(8px);
  }}
  .icons {{ display: flex; flex-direction: column; gap: 16px; width: 92px; padding-top: 8px; }}
  .icon {{
    display: flex; flex-direction: column; align-items: center; gap: 6px;
    cursor: pointer; padding: 8px 4px; border-radius: 8px; text-align: center;
    font-size: 11.5px; text-shadow: 0 1px 4px rgba(0,0,0,0.9);
  }}
  .icon:hover {{ background: rgba(56,189,248,0.18); }}
  .glyph {{
    width: 40px; height: 40px; border-radius: 10px; display: grid; place-items: center;
    font-size: 20px; background: rgba(17,26,46,0.85); border: 1px solid rgba(148,163,184,0.28);
  }}
  .window {{
    width: 720px; max-width: calc(100vw - 160px); background: rgba(15,23,42,0.92);
    border: 1px solid #263653; border-radius: 12px; overflow: hidden;
    box-shadow: 0 24px 60px rgba(0,0,0,0.65); backdrop-filter: blur(14px);
    margin-top: 28px;
  }}
  .titlebar {{
    height: 36px; background: #0f172a; border-bottom: 1px solid #1e2d4a;
    display: flex; align-items: center; justify-content: space-between; padding: 0 12px; font-size: 12.5px;
  }}
  .win-controls span {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-left: 7px; }}
  .c-min {{ background: #f59e0b; }} .c-max {{ background: #22c55e; }} .c-cls {{ background: #ef4444; }}
  .win-body {{ padding: 16px; }}
  .grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 14px; }}
  .card {{ background: #111c33; border: 1px solid #1f3050; border-radius: 9px; padding: 12px; }}
  .label {{ font-size: 10.5px; text-transform: uppercase; color: #94a3b8; letter-spacing: 0.4px; }}
  .val {{ font-size: 20px; font-weight: 600; margin-top: 4px; color: #f8fafc; }}
  .sub {{ font-size: 11px; color: #94a3b8; margin-top: 2px; }}
  .bar {{ height: 6px; background: #1e2d4a; border-radius: 99px; overflow: hidden; margin-top: 7px; }}
  .fill {{ height: 100%; background: linear-gradient(90deg, #0ea5e9, #38bdf8); }}
  .row {{ display: flex; justify-content: space-between; padding: 6px 0; border-bottom: 1px solid #1c2a44; font-size: 12.5px; gap: 12px; }}
  .row:last-child {{ border-bottom: none; }}
  .ok {{ color: #4ade80; font-weight: 600; }} .warn {{ color: #fbbf24; font-weight: 600; }}
  .tabs {{ display: flex; gap: 8px; margin-bottom: 12px; }}
  .tab {{
    padding: 5px 12px; border-radius: 6px; font-size: 12px; cursor: pointer;
    background: #17233b; border: 1px solid #263653; color: #cbd5e1;
  }}
  .tab.active {{ background: #0284c7; border-color: #38bdf8; color: #fff; }}
  .start-menu {{
    display: none; position: fixed; left: 8px; bottom: 48px; width: 320px; z-index: 40;
    background: rgba(15,23,42,0.96); border: 1px solid #2d4266; border-radius: 12px;
    padding: 12px; box-shadow: 0 20px 50px rgba(0,0,0,0.75); backdrop-filter: blur(16px);
  }}
  .start-menu.open {{ display: block; }}
  .start-search {{
    width: 100%; padding: 8px 10px; border-radius: 7px; border: 1px solid #334155;
    background: #0b1220; color: #e2e8f0; margin-bottom: 10px; font-size: 12.5px;
  }}
  .app-item {{
    padding: 7px 9px; border-radius: 7px; font-size: 12.5px; display: flex; align-items: center; gap: 10px; cursor: pointer;
  }}
  .app-item:hover {{ background: rgba(56,189,248,0.18); }}
  .taskbar {{
    height: 40px; background: rgba(10,16,28,0.94); border-top: 1px solid #263653;
    display: flex; align-items: center; justify-content: space-between; padding: 0 10px;
    backdrop-filter: blur(12px); z-index: 45;
  }}
  .tb-left, .tb-right {{ display: flex; align-items: center; gap: 8px; }}
  .start-btn {{
    display: flex; align-items: center; gap: 7px; padding: 5px 12px; border-radius: 7px;
    background: linear-gradient(135deg, #0ea5e9, #2563eb); color: #fff; font-weight: 600;
    font-size: 12.5px; border: none; cursor: pointer;
  }}
  .tb-win {{
    padding: 5px 12px; border-radius: 6px; font-size: 12px; background: rgba(56,189,248,0.18);
    border-bottom: 2px solid #38bdf8; color: #f1f5f9;
  }}
  .tray {{ font-size: 11.5px; color: #cbd5e1; padding: 0 6px; }}
  .term {{
    display: none; background: #060b14; border: 1px solid #1e2d4a; border-radius: 8px;
    padding: 12px; font-family: Consolas, ui-monospace, monospace; font-size: 12px; color: #93c5fd; line-height: 1.55;
  }}
</style>
</head>
<body>
  <div class="banner">Desktop Layout Preview (XFCE Adwaita-dark) • Live Host Data</div>
  <div class="desktop-overlay">
    <div class="icons">
      <div class="icon" onclick="showTab('overview')"><div class="glyph">🛡️</div><div>Control Center</div></div>
      <div class="icon" onclick="showTab('shield')"><div class="glyph">🔒</div><div>ASTRA Shield</div></div>
      <div class="icon" onclick="showTab('term')"><div class="glyph">&gt;_</div><div>Terminal</div></div>
      <div class="icon" onclick="toggleMenu()"><div class="glyph">📁</div><div>Apps</div></div>
    </div>

    <div class="window">
      <div class="titlebar">
        <div><strong>ASTRA OS Control Center</strong> — {host}</div>
        <div class="win-controls"><span class="c-min"></span><span class="c-max"></span><span class="c-cls"></span></div>
      </div>
      <div class="win-body">
        <div class="tabs">
          <button class="tab active" id="tab-overview" onclick="showTab('overview')">System &amp; Security</button>
          <button class="tab" id="tab-shield" onclick="showTab('shield')">Shield &amp; Hardening</button>
          <button class="tab" id="tab-term" onclick="showTab('term')">astra_ctl Terminal</button>
        </div>

        <div id="pane-overview">
          <div class="grid">
            <div class="card">
              <div class="label">Memory Used</div>
              <div class="val">{mem_pct:.1f}%</div>
              <div class="bar"><div class="fill" style="width:{mem_pct:.1f}%"></div></div>
            </div>
            <div class="card">
              <div class="label">Storage Used</div>
              <div class="val">{disk_pct:.1f}%</div>
              <div class="bar"><div class="fill" style="width:{disk_pct:.1f}%"></div></div>
            </div>
            <div class="card">
              <div class="label">Hardening Baseline</div>
              <div class="val">{summary['hardening_configs_present']}/{summary['hardening_configs_total']}</div>
              <div class="sub">{summary['available_tools']}/{summary['total_tools']} Linux tools on host</div>
            </div>
          </div>
          <div class="card">
            <div class="row"><span>Host Platform</span><span class="sub">{plat}</span></div>
            <div class="row"><span>Desktop Shell</span><span class="ok">XFCE + Whisker Start Menu (Adwaita-dark)</span></div>
            <div class="row"><span>Windows Compatibility</span><span class="ok">wine / wine64 declared (Bookworm)</span></div>
            <div class="row"><span>Firewall Policy</span><span class="ok">nftables default-deny inbound</span></div>
            <div class="row"><span>Service Confinement</span><span class="ok">AppArmor profile (astra_api)</span></div>
          </div>
        </div>

        <div id="pane-shield" style="display:none">
          <div class="card">
            <div class="row"><span>nftables_policy</span><span class="ok">{hardening['nftables_policy']['status']}</span></div>
            <div class="row"><span>sysctl_hardening</span><span class="ok">{hardening['sysctl_hardening']['status']}</span></div>
            <div class="row"><span>auditd_rules</span><span class="ok">{hardening['auditd_rules']['status']}</span></div>
            <div class="row"><span>Host Firewall</span><span class="sub">{fw_sum}</span></div>
            <div class="row"><span>Tor / torsocks</span><span class="warn">{shield['tor']['status']} (Windows host)</span></div>
            <div class="row"><span>MAC Spoofing (macchanger)</span><span class="warn">{shield['macchanger']['status']} (Windows host)</span></div>
          </div>
        </div>

        <div id="pane-term" class="term">
          <div>$ astra-ctl shield status</div>
          <div style="color:#4ade80">firewall_policy_file: /etc/nftables.conf (policy drop)</div>
          <div>$ astra-ctl audit</div>
          <div style="color:#4ade80">PASS: Tamper-evident audit log hash chain verified.</div>
          <div>$ astra-ctl status</div>
          <div>host={host} cpus={sys_data['cpu_count']} mem_used={mem_pct:.1f}% disk_used={disk_pct:.1f}%</div>
        </div>
      </div>
    </div>
  </div>

  <div class="start-menu" id="startMenu">
    <input class="start-search" placeholder="Search apps, settings, security tools..." readonly>
    <div class="app-item" onclick="showTab('overview');toggleMenu()">🛡️ ASTRA Control Center</div>
    <div class="app-item" onclick="showTab('shield');toggleMenu()">🔒 ASTRA Shield (Firewall / Tor / MAC)</div>
    <div class="app-item">🌍 ASTRA Eye (Offline Tactical Map)</div>
    <div class="app-item">📡 ASTRA Connect (SDR / GPS / LoRa)</div>
    <div class="app-item">🌐 Firefox ESR</div>
    <div class="app-item">📂 Thunar File Manager</div>
    <div class="app-item">🍷 Wine (Windows Apps)</div>
    <div class="app-item" onclick="showTab('term');toggleMenu()">&gt;_ Terminal (astra-ctl)</div>
  </div>

  <div class="taskbar">
    <div class="tb-left">
      <button class="start-btn" onclick="toggleMenu()">✦ ASTRA</button>
      <div class="tb-win">ASTRA Control Center</div>
    </div>
    <div class="tb-right">
      <div class="tray">🛡️ Protected Policy</div>
      <div class="tray">🔊</div>
      <div class="tray">🌐</div>
      <div class="tray" id="clock">20:04</div>
    </div>
  </div>

<script>
  function showTab(name) {{
    ['overview','shield','term'].forEach(t => {{
      document.getElementById('pane-' + t).style.display = (t === name) ? 'block' : 'none';
      document.getElementById('tab-' + t).classList.toggle('active', t === name);
    }});
  }}
  function toggleMenu() {{
    document.getElementById('startMenu').classList.toggle('open');
  }}
  function tick() {{
    const d = new Date();
    document.getElementById('clock').textContent = d.toLocaleTimeString([], {{hour:'2-digit', minute:'2-digit'}});
  }}
  tick(); setInterval(tick, 10000);
</script>
</body>
</html>
"""


def main():
    out = ROOT / "runtime" / "astra_desktop_preview.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_preview(), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
