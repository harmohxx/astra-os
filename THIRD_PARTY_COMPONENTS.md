# Third-party components

| Component | Planned role | Licence/status |
| --- | --- | --- |
| Linux kernel | ASTRA kernel base | GPL-2.0-only; source tree contains `COPYING` |
| Debian stable | planned userspace | licence review required per package |
| systemd | planned init | licence review required before packaging |
| XFCE/LXQt | planned desktop | licence review required before packaging |
| BusyBox | recovery runtime | licence/version verification required before release |
| NASA GIBS, CISA KEV, ADSB.lol | optional public data adapters | review terms, attribution, rate limits before distribution |

Every future dependency must be pinned, licence-reviewed, vulnerability-checked,
and recorded here before release integration.
