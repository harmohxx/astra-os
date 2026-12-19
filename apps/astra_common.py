"""Shared scope checks and safe subprocess helpers for ASTRA app adapters."""
import ipaddress
import os
import shutil
import subprocess
import sys
import urllib.parse


def authorized_target(value):
    scopes = [item.strip() for item in os.getenv("ASTRA_AUTHORIZED_SCOPE", "").split(",") if item.strip()]
    if not scopes:
        return False
    host = urllib.parse.urlparse(value if "://" in value else "//" + value).hostname or value
    try:
        address = ipaddress.ip_address(host)
        for scope in scopes:
            try:
                if "/" in scope and address in ipaddress.ip_network(scope, strict=False):
                    return True
            except ValueError:
                pass
            if host == scope:
                return True
    except ValueError:
        return any(host == scope or host.endswith("." + scope.lstrip(".")) for scope in scopes if "/" not in scope)
    return False


def require_target(value):
    if not authorized_target(value):
        raise SystemExit("Target is outside ASTRA_AUTHORIZED_SCOPE.")


def executable(env_name, default):
    command = os.getenv(env_name, default)
    if shutil.which(command) is None:
        raise SystemExit(f"Install '{default}' or set {env_name} to its executable path.")
    return command


def run(command):
    return subprocess.run(command, check=False).returncode


def fail(error):
    print(f"ASTRA adapter error: {error}", file=sys.stderr)
    return 1
