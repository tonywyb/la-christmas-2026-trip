#!/usr/bin/env python3
"""Scan Gmail for new 2026 LA & Santa Barbara Christmas trip updates (with PII redaction)
and optionally deploy the root static site directly to Netlify via REST File-Digest API.

Usage:
  python3 scripts/sync_trip_from_gmail.py --check-gmail
  python3 scripts/sync_trip_from_gmail.py --deploy-netlify
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = ROOT / "data" / "trip_sync_state.json"

GMAIL_QUERY = (
    '(from:airbnb.com OR from:hostaway.com OR from:undercovertourist.com '
    'OR from:descansogardens.org OR from:feverup.com OR from:minitable.net '
    'OR "Little Tokyo" OR "107 S Hewitt" OR "Descanso Gardens" OR "Enchanted Forest" '
    'OR "Enchant Christmas" OR "Universal Studios" OR "Swiss Winter Village" '
    'OR "République" OR "Republique" OR "Park\'s BBQ" OR Minitable '
    'OR "Holiday Ice" OR "L.A. LIVE" '
    'OR "Duck House" OR Tock OR Lunasia OR "Ji Rong" OR "Santa Barbara") '
    'after:2026/12/08'
)

REDACT_PATTERNS = [
    (re.compile(r"https?://guest-portal\.hostaway\.com/\S+"), "[REDACTED_GUEST_PORTAL_URL]"),
    (re.compile(r"https?://www\.airbnb\.com/l/\S+"), "[REDACTED_INVITE_URL]"),
    (re.compile(r"https?://www\.airbnb\.com/receipt-on-demand\?\S+"), "[REDACTED_RECEIPT_URL]"),
    (re.compile(r"\bHM[A-Z0-9]{8}\b"), "HM••••REDACTED"),
    (re.compile(r"\b\d{6}-\d{6}\b"), "[REDACTED_ORDER_ID]"),
    (re.compile(r"\b\d{8,10}-[A-Z0-9]{5,10}\b"), "[REDACTED_CONFIRMATION_ID]"),
    (re.compile(r"(?:Order\s*#?\s*)\d{6,12}", re.IGNORECASE), "Order #[REDACTED]"),
    (re.compile(r"\b(?:Visa|Mastercard|Amex|Discover|Card(?:\s+ending\s+in)?)\s+\d{4}\b", re.IGNORECASE), "Card [REDACTED]"),
]


def load_state() -> dict:
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def redact_text(text: str) -> str:
    for pattern, repl in REDACT_PATTERNS:
        text = pattern.sub(repl, text)
    return text


def check_gmail() -> int:
    state = load_state()
    known_ids = set(state.get("processed_gmail_ids", []))
    cmd = ["gmail", "readonly", "search", GMAIL_QUERY, "--max", "25"]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        print(f"gmail search failed: {proc.stderr.strip()}", file=sys.stderr)
        return proc.returncode

    rows = []
    for line in (proc.stdout or "").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("ID ") or stripped.startswith("---"):
            continue
        parts = re.split(r"\s{2,}", stripped, maxsplit=3)
        if parts and re.fullmatch(r"[0-9a-f]{16}", parts[0]):
            rows.append({
                "id": parts[0],
                "from": parts[1] if len(parts) > 1 else "",
                "subject": parts[2] if len(parts) > 2 else "",
                "date": parts[3] if len(parts) > 3 else "",
            })
    unseen = [m for m in rows if m["id"] not in known_ids]
    print(f"Checked Gmail ({len(rows)} matching messages, {len(unseen)} new since {state.get('last_synced_at')}).")
    for msg in unseen:
        print(f"  [NEW] {msg['id']} | {msg['date']} | {msg['from']} | {redact_text(msg['subject'])}")
    return 0


def netlify_request(method: str, url: str, token: str, body: bytes | None = None, content_type: str = "application/json") -> dict | list:
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Content-Type", content_type)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def deploy_netlify(site_subdomain: str | None = None) -> int:
    token = os.environ.get("NETLIFY_AUTH_TOKEN", "").strip()
    if not token:
        print("NETLIFY_AUTH_TOKEN is not set. Save it via the credential card or link the GitHub repo in Netlify UI.", file=sys.stderr)
        return 1

    state = load_state()
    target_sub = site_subdomain or state.get("deployments", {}).get("netlify_site_subdomain", "subtle-alfajores-eddad2")

    sites = netlify_request("GET", "https://api.netlify.com/api/v1/sites?per_page=100", token)
    site_id = None
    for s in sites if isinstance(sites, list) else []:
        if s.get("name") == target_sub or target_sub in str(s.get("default_domain", "")) or target_sub in str(s.get("ssl_url", "")):
            site_id = s.get("id")
            break
    if not site_id:
        print(f"Could not find Netlify site matching '{target_sub}' under this token.", file=sys.stderr)
        return 1

    files_to_publish = {
        "/index.html": ROOT / "index.html",
    }
    digests = {}
    raw_bytes = {}
    for deploy_path, fs_path in files_to_publish.items():
        content = fs_path.read_bytes()
        raw_bytes[deploy_path] = content
        digests[deploy_path] = hashlib.sha1(content).hexdigest()

    deploy = netlify_request(
        "POST",
        f"https://api.netlify.com/api/v1/sites/{site_id}/deploys",
        token,
        body=json.dumps({"files": digests}).encode("utf-8"),
    )
    deploy_id = deploy["id"]
    required = set(deploy.get("required", []))
    for deploy_path, sha1_hex in digests.items():
        if sha1_hex in required:
            encoded_path = deploy_path.lstrip("/")
            netlify_request(
                "PUT",
                f"https://api.netlify.com/api/v1/deploys/{deploy_id}/files/{encoded_path}",
                token,
                body=raw_bytes[deploy_path],
                content_type="application/octet-stream",
            )
    print(f"Deployed to Netlify ({deploy.get('ssl_url') or deploy.get('url')}) — deploy_id={deploy_id}, state={deploy.get('state')}")
    return 0


def sync_gdrive() -> int:
    state = load_state()
    deployments = state.get("deployments", {})
    folder_id = deployments.get("google_drive_folder_id", "1I5FJp4UdC1J40RnOdlahNI5GVnZSukv_")
    artifacts = deployments.get("google_drive_artifacts", {})
    if not artifacts:
        print("No google_drive_artifacts configured in data/trip_sync_state.json.", file=sys.stderr)
        return 1

    print(f"Syncing {len(artifacts)} artifacts to Google Drive folder {folder_id}...")
    for rel_path, meta in artifacts.items():
        local_path = ROOT / rel_path
        file_id = meta.get("file_id")
        mime_type = meta.get("mime_type", "application/octet-stream")
        if not local_path.exists():
            print(f"  [SKIP] Missing local file: {rel_path}", file=sys.stderr)
            continue
        cmd = ["gdrive", "mutate", "update", file_id, str(local_path), "--mime-type", mime_type]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            print(f"  [ERR] Failed updating {rel_path} ({file_id}): {proc.stderr.strip()}", file=sys.stderr)
            return proc.returncode
        print(f"  [OK] {rel_path} -> {meta.get('drive_name')} ({file_id})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync LA Christmas 2026 Trip Dashboard from Gmail, Google Drive & Netlify")
    parser.add_argument("--check-gmail", action="store_true", help="Check Gmail for new trip confirmation messages")
    parser.add_argument("--sync-gdrive", action="store_true", help="Update all tracked artifacts in-place inside canonical LA_Xmas_26 Google Drive folder")
    parser.add_argument("--deploy-netlify", action="store_true", help="Deploy index.html to subtle-alfajores-eddad2.netlify.app via NETLIFY_AUTH_TOKEN")
    parser.add_argument("--site", default=None, help="Override Netlify site subdomain")
    args = parser.parse_args()

    rc = 0
    if args.check_gmail:
        rc = check_gmail() or rc
    if args.sync_gdrive:
        rc = sync_gdrive() or rc
    if args.deploy_netlify:
        rc = deploy_netlify(args.site) or rc
    if not args.check_gmail and not args.sync_gdrive and not args.deploy_netlify:
        parser.print_help()
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
