#!/usr/bin/env python3
"""
iulm_watcher.py
Daily watcher for IULM student part-time collaboration calls (150 ore).
Monitors the official page for changes, specifically distinguishing new
2026-27 part-time/150-ore calls from already-present Peer to Peer 26-27 PDFs.
Sends notifications on macOS (terminal-notifier / osascript), Telegram, and Slack.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

TARGET_URL = (
    "https://www.iulm.it/it/vivere-in-iulm/attivita-curriculari-e-extracurriculari/"
    "lavorare-in-universita/collaborazione-studenti-servizi-universita"
)
BASE_DIR = Path(__file__).resolve().parent
STATE_DIR = BASE_DIR / "state"
LOGS_DIR = BASE_DIR / "logs"
SNAPSHOT_PATH = STATE_DIR / "iulm_snapshot.json"
LOG_PATH = LOGS_DIR / "watcher.log"
LOCAL_ENV_PATH = BASE_DIR / "config.local.env"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

YEAR_26_27_RE = re.compile(r"(2026[\s/_-]*20?27|26[\s/_-]*27)", re.IGNORECASE)
PART_TIME_RE = re.compile(
    r"(150\s*ore|part[\s_-]*time|collaborazioni?\s+part|graduatoria|l2|lm|triennale|magistrale)",
    re.IGNORECASE,
)
STRONG_PART_TIME_RE = re.compile(
    r"(150\s*ore|part[\s_-]*time|collaborazioni?\s+part)",
    re.IGNORECASE,
)
BANDO_RE = re.compile(r"\b(bando|bandi|call|avviso)\b", re.IGNORECASE)
PEER_TO_PEER_RE = re.compile(r"peer[\s_-]*to[\s_-]*peer", re.IGNORECASE)


def log_message(message: str) -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    line = f"[{ts}] {message}"
    print(line)
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def load_local_env(env_path: Path = LOCAL_ENV_PATH) -> None:
    """Load key=value pairs from config.local.env without overriding existing env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if (value.startswith('"') and value.endswith('"')) or (
            value.startswith("'") and value.endswith("'")
        ):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def is_truthy(value: str | None, default: bool = True) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def fetch_html(url: str = TARGET_URL, timeout: int = 20) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "it-IT,it;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, errors="replace")


def parse_snapshot(html: str, url: str = TARGET_URL) -> dict[str, Any]:
    soup = BeautifulSoup(html, "html.parser")
    container = soup.find("main") or soup.find("article") or soup.body or soup
    for tag in container.find_all(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()

    text_lines: list[str] = []
    for raw in container.get_text("\n").splitlines():
        normalized = re.sub(r"\s+", " ", raw).strip()
        if normalized:
            text_lines.append(normalized)

    seen_links: set[tuple[str, str]] = set()
    links: list[dict[str, str]] = []
    for anchor in container.find_all("a", href=True):
        href_raw = anchor.get("href", "").strip()
        if not href_raw or href_raw.startswith(("#", "javascript:", "mailto:")):
            continue
        href = urllib.parse.urljoin(url, href_raw)
        if "/cdn-cgi/l/email-protection" in href:
            continue
        label = re.sub(r"\s+", " ", anchor.get_text(" ", strip=True)).strip()
        key = (label, href)
        if key not in seen_links:
            seen_links.add(key)
            links.append({"text": label, "href": href})

    links.sort(key=lambda item: (item["text"].lower(), item["href"].lower()))

    payload = json.dumps(
        {"text_lines": text_lines, "links": links},
        ensure_ascii=False,
        sort_keys=True,
    )
    content_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    return {
        "url": url,
        "fetched_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "content_hash": content_hash,
        "text_lines": text_lines,
        "links": links,
    }


def _link_key(link: dict[str, str]) -> tuple[str, str]:
    return (link.get("text", "").strip(), link.get("href", "").strip())


def diff_snapshots(
    old_snapshot: dict[str, Any], new_snapshot: dict[str, Any]
) -> dict[str, Any]:
    old_lines = list(dict.fromkeys(old_snapshot.get("text_lines", [])))
    new_lines = list(dict.fromkeys(new_snapshot.get("text_lines", [])))
    old_line_set = set(old_lines)
    new_line_set = set(new_lines)

    old_links_map = {_link_key(item): item for item in old_snapshot.get("links", [])}
    new_links_map = {_link_key(item): item for item in new_snapshot.get("links", [])}

    added_lines = [line for line in new_lines if line not in old_line_set]
    removed_lines = [line for line in old_lines if line not in new_line_set]

    added_links = [
        new_links_map[key] for key in sorted(new_links_map.keys() - old_links_map.keys())
    ]
    removed_links = [
        old_links_map[key] for key in sorted(old_links_map.keys() - new_links_map.keys())
    ]

    changed = bool(
        old_snapshot.get("content_hash") != new_snapshot.get("content_hash")
        or added_lines
        or removed_lines
        or added_links
        or removed_links
    )

    return {
        "changed": changed,
        "added_lines": added_lines,
        "removed_lines": removed_lines,
        "added_links": added_links,
        "removed_links": removed_links,
    }


def is_part_time_2026_27_match(
    added_links: list[dict[str, str]], added_lines: list[str]
) -> tuple[bool, list[str]]:
    """Detect newly added 2026-27 part-time/150-ore calls while ignoring Peer to Peer 26-27."""
    reasons: list[str] = []

    for link in added_links:
        text = link.get("text", "")
        href = urllib.parse.unquote(link.get("href", ""))
        combined = f"{text} {href}"
        is_peer = bool(PEER_TO_PEER_RE.search(combined))
        is_strong_pt = bool(STRONG_PART_TIME_RE.search(combined))

        if is_peer and not is_strong_pt:
            continue

        if YEAR_26_27_RE.search(combined):
            if is_strong_pt or PART_TIME_RE.search(combined) or BANDO_RE.search(combined):
                reasons.append(f"Nuovo link 2026-27: {text or href}")
        elif "2027" in combined and (is_strong_pt or BANDO_RE.search(combined)):
            reasons.append(f"Nuovo link con 2027: {text or href}")

    for line in added_lines:
        is_peer = bool(PEER_TO_PEER_RE.search(line))
        is_strong_pt = bool(STRONG_PART_TIME_RE.search(line))

        if is_peer and not is_strong_pt:
            continue

        if YEAR_26_27_RE.search(line):
            reasons.append(f"Nuovo testo 2026-27: {line[:180]}")
        elif "2027" in line and (is_strong_pt or BANDO_RE.search(line)):
            reasons.append(f"Nuovo testo part-time/bando 2027: {line[:180]}")

    # Deduplicate while preserving order
    unique_reasons = list(dict.fromkeys(reasons))
    return (bool(unique_reasons), unique_reasons)


def save_snapshot(snapshot: dict[str, Any], path: Path = SNAPSHOT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    tmp_path.replace(path)


def load_snapshot(path: Path = SNAPSHOT_PATH) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def build_notification_payload(
    diff: dict[str, Any],
    is_priority: bool,
    reasons: list[str],
    url: str = TARGET_URL,
) -> dict[str, str]:
    if is_priority:
        title = "Bando Part-Time IULM 2026-27!"
        subtitle = "Possibile pubblicazione 150 ore"
        summary_lines = ["Rilevato aggiornamento compatibile con il bando part-time 2026-27:"]
        summary_lines.extend(f"- {item}" for item in reasons[:5])
    else:
        title = "Pagina IULM modificata"
        subtitle = "Collaborazione studenti"
        summary_lines = [
            f"Aggiornamento generico sulla pagina ({len(diff['added_links'])} nuovi link, "
            f"{len(diff['added_lines'])} nuove righe, {len(diff['removed_lines'])} rimosse)."
        ]
        for link in diff["added_links"][:3]:
            summary_lines.append(f"+ Link: {link.get('text') or link.get('href')}")
        if not diff["added_links"]:
            for line in diff["added_lines"][:3]:
                summary_lines.append(f"+ Testo: {line[:140]}")

    body = "\n".join(summary_lines)
    full_text = f"{title}\n{body}\n\n{url}"
    short_message = (
        reasons[0]
        if is_priority and reasons
        else summary_lines[0]
    )[:220]
    return {
        "title": title,
        "subtitle": subtitle,
        "short_message": short_message,
        "full_text": full_text,
        "sound": "Hero" if is_priority else "Glass",
        "url": url,
    }


def notify_macos(payload: dict[str, str]) -> tuple[str, str]:
    if not is_truthy(os.environ.get("WATCHER_ENABLE_MAC_NOTIFY"), default=True):
        return ("skipped", "disabled via WATCHER_ENABLE_MAC_NOTIFY")

    notifier = shutil.which("terminal-notifier") or (
        "/opt/homebrew/bin/terminal-notifier"
        if Path("/opt/homebrew/bin/terminal-notifier").exists()
        else None
    )
    if notifier:
        cmd = [
            notifier,
            "-title",
            payload["title"],
            "-subtitle",
            payload["subtitle"],
            "-message",
            payload["short_message"],
            "-open",
            payload["url"],
            "-sound",
            payload["sound"],
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode == 0:
            return ("sent", "terminal-notifier")
        return ("error", f"terminal-notifier exit {res.returncode}: {res.stderr.strip()}")

    osascript = shutil.which("osascript") or "/usr/bin/osascript"
    if Path(osascript).exists():
        def _esc(val: str) -> str:
            return val.replace("\\", "\\\\").replace('"', '\\"')

        script = (
            f'display notification "{_esc(payload["short_message"])}" '
            f'with title "{_esc(payload["title"])}" '
            f'subtitle "{_esc(payload["subtitle"])}"'
        )
        res = subprocess.run([osascript, "-e", script], capture_output=True, text=True, check=False)
        if res.returncode == 0:
            return ("sent", "osascript")
        return ("error", f"osascript exit {res.returncode}: {res.stderr.strip()}")

    return ("skipped", "no macOS notification binary available")


def _post_json(url: str, data: dict[str, Any], timeout: int = 15) -> int:
    body = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return int(resp.status)


def notify_telegram(payload: dict[str, str]) -> tuple[str, str]:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return ("skipped", "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not configured")

    api_url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        status = _post_json(
            api_url,
            {
                "chat_id": chat_id,
                "text": payload["full_text"],
                "disable_web_page_preview": False,
            },
        )
        return ("sent", f"HTTP {status}")
    except urllib.error.HTTPError as exc:
        return ("error", f"HTTP {exc.code}")
    except Exception as exc:
        return ("error", type(exc).__name__)


def notify_slack(payload: dict[str, str]) -> tuple[str, str]:
    webhook_url = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return ("skipped", "SLACK_WEBHOOK_URL not configured")

    try:
        status = _post_json(webhook_url, {"text": payload["full_text"]})
        return ("sent", f"HTTP {status}")
    except urllib.error.HTTPError as exc:
        return ("error", f"HTTP {exc.code}")
    except Exception as exc:
        return ("error", type(exc).__name__)


def dispatch_notifications(payload: dict[str, str]) -> dict[str, tuple[str, str]]:
    results: dict[str, tuple[str, str]] = {}
    for name, fn in (
        ("macOS", notify_macos),
        ("Telegram", notify_telegram),
        ("Slack", notify_slack),
    ):
        try:
            results[name] = fn(payload)
        except Exception as exc:
            results[name] = ("error", f"{type(exc).__name__}")
        status, detail = results[name]
        log_message(f"Notify [{name}]: {status} ({detail})")
    return results


def print_diff_summary(
    diff: dict[str, Any], is_priority: bool, reasons: list[str]
) -> None:
    print(f"Changed: {diff['changed']}")
    print(f"Priority 2026-27 part-time match: {is_priority}")
    print(
        f"Added links: {len(diff['added_links'])}, Removed links: {len(diff['removed_links'])}, "
        f"Added lines: {len(diff['added_lines'])}, Removed lines: {len(diff['removed_lines'])}"
    )
    for reason in reasons[:10]:
        print(f"  [MATCH] {reason}")
    for link in diff["added_links"][:10]:
        print(f"  [+LINK] {link.get('text')} -> {link.get('href')}")
    for line in diff["added_lines"][:10]:
        print(f"  [+TEXT] {line[:160]}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Monitor IULM student part-time collaborations page for 2026-27 calls."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Check page against saved snapshot (default)")
    mode.add_argument("--init", action="store_true", help="Fetch and save baseline snapshot without notifying")
    mode.add_argument("--test-notify", action="store_true", help="Send test notification to configured channels")
    parser.add_argument("--dry-run", action="store_true", help="Do not write snapshot or send notifications")
    args = parser.parse_args(argv)

    load_local_env()

    if args.test_notify:
        payload = {
            "title": "[TEST] IULM Part-Time Watcher",
            "subtitle": "Verifica canali di notifica",
            "short_message": "Notifica di prova dal watcher IULM (clicca per aprire la pagina).",
            "full_text": (
                "[TEST] IULM Part-Time Watcher\n"
                "I canali di notifica configurati funzionano correttamente.\n\n"
                f"{TARGET_URL}"
            ),
            "sound": "Glass",
            "url": TARGET_URL,
        }
        results = dispatch_notifications(payload)
        for ch, (status, detail) in results.items():
            print(f"{ch}: {status} ({detail})")
        return 0

    try:
        html = fetch_html(TARGET_URL)
        new_snapshot = parse_snapshot(html, TARGET_URL)
    except Exception as exc:
        log_message(f"ERROR fetching/parsing IULM page: {type(exc).__name__}: {exc}")
        return 1

    if args.init:
        if args.dry_run:
            log_message(
                f"DRY-RUN init: {len(new_snapshot['text_lines'])} lines, "
                f"{len(new_snapshot['links'])} links, hash={new_snapshot['content_hash'][:12]}"
            )
        else:
            save_snapshot(new_snapshot)
            log_message(
                f"Initialized baseline snapshot: {len(new_snapshot['text_lines'])} lines, "
                f"{len(new_snapshot['links'])} links, hash={new_snapshot['content_hash'][:12]}"
            )
        return 0

    old_snapshot = load_snapshot()
    if old_snapshot is None:
        if args.dry_run:
            log_message("DRY-RUN: no baseline snapshot found yet.")
        else:
            save_snapshot(new_snapshot)
            log_message(
                f"No baseline found; saved initial snapshot ({len(new_snapshot['text_lines'])} lines, "
                f"{len(new_snapshot['links'])} links, hash={new_snapshot['content_hash'][:12]})."
            )
        return 0

    diff = diff_snapshots(old_snapshot, new_snapshot)
    if not diff["changed"]:
        log_message(
            f"No changes detected (hash={new_snapshot['content_hash'][:12]}, "
            f"links={len(new_snapshot['links'])})."
        )
        return 0

    is_priority, reasons = is_part_time_2026_27_match(
        diff["added_links"], diff["added_lines"]
    )
    log_message(
        f"Change detected (priority_2026_27={is_priority}, "
        f"+links={len(diff['added_links'])}, +lines={len(diff['added_lines'])}, "
        f"-lines={len(diff['removed_lines'])})."
    )

    if args.dry_run:
        print_diff_summary(diff, is_priority, reasons)
        return 0

    payload = build_notification_payload(diff, is_priority, reasons, TARGET_URL)
    dispatch_notifications(payload)
    save_snapshot(new_snapshot)
    log_message(f"Updated snapshot to hash={new_snapshot['content_hash'][:12]}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
