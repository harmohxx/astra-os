#!/usr/bin/env python3
"""Minimal provider-independent OpenAI-compatible AI client.

It only sends a request to a configured endpoint; no fallback text is invented.
"""
import argparse
import json
import os
import sys
import urllib.request


def query(prompt):
    endpoint = os.getenv("ASTRA_AI_ENDPOINT")
    key = os.getenv("ASTRA_AI_API_KEY")
    model = os.getenv("ASTRA_AI_MODEL")
    if not endpoint or not model:
        raise RuntimeError("Set ASTRA_AI_ENDPOINT and ASTRA_AI_MODEL.")
    payload = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}]}).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "ASTRA-OS/0.1"}
    if key:
        headers["Authorization"] = "Bearer " + key
    request = urllib.request.Request(endpoint.rstrip("/") + "/chat/completions", data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=60) as response:
        document = json.load(response)
    return document["choices"][0]["message"]["content"]


parser = argparse.ArgumentParser(description="Query a configured OpenAI-compatible AI provider")
parser.add_argument("prompt")
args = parser.parse_args()
try:
    print("AI-GENERATED OUTPUT (verify independently):")
    print(query(args.prompt))
except (OSError, KeyError, RuntimeError, json.JSONDecodeError) as error:
    print(f"AI request failed: {error}", file=sys.stderr)
    sys.exit(1)
