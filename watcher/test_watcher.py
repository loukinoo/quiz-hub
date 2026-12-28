#!/usr/bin/env python3
"""Unit tests for watcher/iulm_watcher.py."""

import sys
import unittest
from pathlib import Path

WATCHER_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(WATCHER_DIR))

import iulm_watcher  # noqa: E402


BASE_HTML = """
<html>
  <body>
    <nav><a>Menu ignorato</a></nav>
    <main>
      <h1>Collaborazione degli studenti ai servizi dell'Università</h1>
      <p>La presentazione delle domande deve essere effettuata entro il 10 marzo 2026.</p>
      <a href="/wps/bando_150_ore_2025_2026.pdf">Bando (150 ore) iscritti al II e III anno L2_2025_2026_ITA.pdf</a>
      <a href="/wps/peer_26-27.pdf">Bando II anno L2 ARTI Peer to Peer_26-27.pdf</a>
    </main>
    <footer><p>Copyright IULM</p></footer>
  </body>
</html>
"""


class TestIulmWatcher(unittest.TestCase):
    def test_no_change_detected_for_identical_html(self) -> None:
        s1 = iulm_watcher.parse_snapshot(BASE_HTML)
        s2 = iulm_watcher.parse_snapshot(BASE_HTML)
        diff = iulm_watcher.diff_snapshots(s1, s2)
        self.assertFalse(diff["changed"])
        self.assertEqual(diff["added_links"], [])
        self.assertEqual(diff["added_lines"], [])

    def test_peer_to_peer_26_27_does_not_trigger_priority(self) -> None:
        updated_html = BASE_HTML.replace(
            "</main>",
            '<a href="/wps/peer_corp_26-27.pdf">Call II L2 Corporate Peer to Peer_26-27.pdf</a>'
            "<p>Aggiornato Bando Peer to Peer 26-27</p></main>",
        )
        old = iulm_watcher.parse_snapshot(BASE_HTML)
        new = iulm_watcher.parse_snapshot(updated_html)
        diff = iulm_watcher.diff_snapshots(old, new)
        self.assertTrue(diff["changed"])
        is_priority, reasons = iulm_watcher.is_part_time_2026_27_match(
            diff["added_links"], diff["added_lines"]
        )
        self.assertFalse(is_priority)
        self.assertEqual(reasons, [])

    def test_150_ore_2026_2027_link_triggers_priority(self) -> None:
        updated_html = BASE_HTML.replace(
            "</main>",
            '<a href="/wps/bando_150_ore_2026_2027.pdf">'
            "Bando (150 ore) iscritti al II e III anno L2_2026_2027_ITA.pdf</a></main>",
        )
        old = iulm_watcher.parse_snapshot(BASE_HTML)
        new = iulm_watcher.parse_snapshot(updated_html)
        diff = iulm_watcher.diff_snapshots(old, new)
        self.assertTrue(diff["changed"])
        is_priority, reasons = iulm_watcher.is_part_time_2026_27_match(
            diff["added_links"], diff["added_lines"]
        )
        self.assertTrue(is_priority)
        self.assertTrue(any("2026" in r for r in reasons))

    def test_deadline_2027_text_triggers_priority(self) -> None:
        updated_html = BASE_HTML.replace(
            "entro il 10 marzo 2026.",
            "entro il 10 marzo 2027 per il bando part-time 2026/27.",
        )
        old = iulm_watcher.parse_snapshot(BASE_HTML)
        new = iulm_watcher.parse_snapshot(updated_html)
        diff = iulm_watcher.diff_snapshots(old, new)
        is_priority, reasons = iulm_watcher.is_part_time_2026_27_match(
            diff["added_links"], diff["added_lines"]
        )
        self.assertTrue(is_priority)
        self.assertTrue(len(reasons) >= 1)

    def test_peer_to_peer_mentioning_150_ore_still_triggers_priority(self) -> None:
        added_links = [
            {
                "text": "Bando Peer to Peer e 150 ore 2026-27.pdf",
                "href": "https://www.iulm.it/wps/bando_2026_27.pdf",
            }
        ]
        is_priority, reasons = iulm_watcher.is_part_time_2026_27_match(added_links, [])
        self.assertTrue(is_priority)
        self.assertEqual(len(reasons), 1)

    def test_nav_and_footer_changes_are_ignored(self) -> None:
        updated_html = BASE_HTML.replace("Menu ignorato", "Menu nuovo").replace(
            "Copyright IULM", "Copyright 2027"
        )
        old = iulm_watcher.parse_snapshot(BASE_HTML)
        new = iulm_watcher.parse_snapshot(updated_html)
        diff = iulm_watcher.diff_snapshots(old, new)
        self.assertFalse(diff["changed"])

    def test_cloudflare_email_protection_links_are_ignored(self) -> None:
        h1 = BASE_HTML.replace(
            "</main>",
            '<a href="/cdn-cgi/l/email-protection#abc123">[email&#160;protected]</a></main>',
        )
        h2 = BASE_HTML.replace(
            "</main>",
            '<a href="/cdn-cgi/l/email-protection#def456">[email&#160;protected]</a></main>',
        )
        diff = iulm_watcher.diff_snapshots(
            iulm_watcher.parse_snapshot(h1), iulm_watcher.parse_snapshot(h2)
        )
        self.assertFalse(diff["changed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
