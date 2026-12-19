#!/usr/bin/env python3
"""Read-only ASTRA Command system-status collector.

All values are collected locally at runtime; unavailable platform metrics are
reported as null rather than fabricated.
"""
import ctypes
import json
import os
import platform
import shutil
import socket
import sys
from datetime import datetime, timezone


def _meminfo_linux():
    try:
        with open("/proc/meminfo", encoding="utf-8") as handle:
            data = dict(line.split(":", 1) for line in handle if ":" in line)
        total = int(data["MemTotal"].split()[0]) * 1024
        available = int(data.get("MemAvailable", "0 kB").split()[0]) * 1024
        used = max(0, total - available)
        percent = round((used / total) * 100, 1) if total > 0 else None
        return {
            "total_bytes": total,
            "available_bytes": available,
            "used_bytes": used,
            "used_percent": percent,
        }
    except (FileNotFoundError, KeyError, ValueError, OSError):
        return None


def _meminfo_windows():
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return None
        total = int(stat.ullTotalPhys)
        available = int(stat.ullAvailPhys)
        used = max(0, total - available)
        return {
            "total_bytes": total,
            "available_bytes": available,
            "used_bytes": used,
            "used_percent": float(stat.dwMemoryLoad),
        }
    except (AttributeError, OSError, ValueError):
        return None


def _meminfo():
    if sys.platform == "win32":
        return _meminfo_windows()
    return _meminfo_linux()


def _uptime_seconds():
    if sys.platform == "win32":
        try:
            millis = ctypes.windll.kernel32.GetTickCount64()
            return round(float(millis) / 1000.0, 1)
        except (AttributeError, OSError):
            return None
    try:
        with open("/proc/uptime", encoding="utf-8") as handle:
            return round(float(handle.read().split()[0]), 1)
    except (FileNotFoundError, ValueError, IndexError, OSError):
        return None


def _loadavg():
    try:
        return [round(val, 2) for val in os.getloadavg()]
    except (AttributeError, OSError):
        return None


def _local_addresses():
    addresses = set()
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None):
            ip = info[4][0]
            if ip:
                addresses.add(ip)
    except OSError:
        return []
    return sorted(addresses)


def _default_storage_path():
    if sys.platform == "win32":
        return os.environ.get("SystemDrive", "C:") + "\\"
    return "/"


def collect(path=None):
    target_path = path or _default_storage_path()
    usage = shutil.disk_usage(target_path)
    used_percent = round((usage.used / usage.total) * 100, 1) if usage.total > 0 else None
    return {
        "collected_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "architecture": platform.machine() or None,
        "python_version": platform.python_version(),
        "cpu_count": os.cpu_count(),
        "uptime_seconds": _uptime_seconds(),
        "load_average": _loadavg(),
        "memory": _meminfo(),
        "storage": {
            "path": target_path,
            "total_bytes": usage.total,
            "used_bytes": usage.used,
            "free_bytes": usage.free,
            "used_percent": used_percent,
        },
        "local_addresses": _local_addresses(),
    }


if __name__ == "__main__":
    print(json.dumps(collect(), indent=2, sort_keys=True))
