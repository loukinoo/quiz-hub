#!/usr/bin/env python3
"""
import_questions.py
Hybrid question ingestion tool for JSON (e.g. extracted from screenshots in Antigravity)
or WhatsApp/plain-text chat exports.
Validates options & answers, deduplicates against the target subject's database,
appends valid new items to data/subjects/<subject>/manual_imports.json,
and rebuilds app/questions.js. Never invents missing answers.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import build_subjects_bundle as bsb  # noqa: E402

WA_PREFIX_BRACKET_RE = re.compile(
    r"^\[\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?\]\s*[^:]+:\s*"
)
WA_PREFIX_DASH_RE = re.compile(
    r"^\d{1,2}/\d{1,2}/\d{2,4},\s*\d{1,2}:\d{2}\s*-\s*[^:]+:\s*"
)
WA_SYSTEM_LINE_RE = re.compile(
    r"(<media omessi>|<media omitted>|questo messaggio è stato eliminato|"
    r"this message was deleted|i messaggi e le chiamate sono crittografati|"
    r"messages and calls are end-to-end encrypted)",
    re.IGNORECASE,
)

QUESTION_START_RE = re.compile(
    r"^(?:(?:d(?:omanda)?|q(?:uestion)?)\s*[:.)-]\s*|\d{1,3}\s*[.)]\s+)(.+)$",
    re.IGNORECASE,
)
OPTION_LINE_RE = re.compile(r"^([A-Ea-e])[.)\]]\s+(.+)$")
BULLET_OPTION_RE = re.compile(r"^[-•*]\s+(.+)$")
ANSWER_LINE_RE = re.compile(
    r"^(?:r(?:isposta)?|corretta|ans(?:wer)?|soluzione)\s*[:=-]\s*(.+)$",
    re.IGNORECASE,
)
CORRECT_MARKER_RE = re.compile(
    r"(✅|✓|✔|\[[xX]\]|\(\s*corretta\s*\)|\*\s*$)",
    re.IGNORECASE,
)


def _strip_whatsapp_noise(raw_text: str) -> list[str]:
    cleaned: list[str] = []
    for raw_line in raw_text.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        line = raw_line.replace("\u200e", "").replace("\u202f", " ").strip()
        line = WA_PREFIX_BRACKET_RE.sub("", line)
        line = WA_PREFIX_DASH_RE.sub("", line)
        if WA_SYSTEM_LINE_RE.search(line):
            continue
        cleaned.append(line.strip())
    return cleaned


def _split_blocks(lines: list[str]) -> list[list[str]]:
    blocks: list[list[str]] = []
    current: list[str] = []

    for line in lines:
        if not line:
            if current:
                blocks.append(current)
                current = []
            continue

        # Start a new block if a numbered/D:/Q: question header appears after options or answer
        if current and QUESTION_START_RE.match(line):
            has_options_or_ans = any(
                OPTION_LINE_RE.match(l) or BULLET_OPTION_RE.match(l) or ANSWER_LINE_RE.match(l)
                for l in current
            )
            if has_options_or_ans or len(current) >= 2:
                blocks.append(current)
                current = []

        current.append(line)

    if current:
        blocks.append(current)
    return blocks


def _clean_option_markers(text: str) -> tuple[str, bool]:
    is_marked = bool(CORRECT_MARKER_RE.search(text))
    cleaned = CORRECT_MARKER_RE.sub("", text).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned, is_marked


def parse_whatsapp_text(
    raw_text: str, default_topic: str | None, source_label: str
) -> tuple[list[dict[str, Any]], list[str]]:
    lines = _strip_whatsapp_noise(raw_text)
    blocks = _split_blocks(lines)

    parsed: list[dict[str, Any]] = []
    warnings: list[str] = []

    for idx, block in enumerate(blocks, start=1):
        question_parts: list[str] = []
        options: list[str] = []
        option_letters: dict[str, str] = {}
        marked_correct: list[str] = []
        explicit_answer: str | None = None

        for line in block:
            ans_match = ANSWER_LINE_RE.match(line)
            if ans_match:
                explicit_answer = ans_match.group(1).strip()
                continue

            opt_match = OPTION_LINE_RE.match(line)
            if opt_match:
                letter = opt_match.group(1).upper()
                opt_text, is_marked = _clean_option_markers(opt_match.group(2))
                if opt_text:
                    options.append(opt_text)
                    option_letters[letter] = opt_text
                    if is_marked:
                        marked_correct.append(opt_text)
                continue

            bullet_match = BULLET_OPTION_RE.match(line)
            if bullet_match and question_parts:
                opt_text, is_marked = _clean_option_markers(bullet_match.group(1))
                if opt_text:
                    options.append(opt_text)
                    if is_marked:
                        marked_correct.append(opt_text)
                continue

            q_match = QUESTION_START_RE.match(line)
            if not options and explicit_answer is None:
                question_parts.append(q_match.group(1).strip() if q_match else line)
            elif not options and line.endswith("?"):
                question_parts.append(line)

        question = re.sub(r"\s+", " ", " ".join(question_parts)).strip()
        if not question:
            continue

        correct_answer: str | None = None
        if len(marked_correct) == 1:
            correct_answer = marked_correct[0]
        elif len(marked_correct) > 1:
            warnings.append(
                f"Blocco {idx} scartato (più risposte contrassegnate come corrette): '{question[:70]}'"
            )
            continue
        elif explicit_answer:
            ans_clean, _ = _clean_option_markers(explicit_answer)
            # Support letter-only answer like "R: B" or "Risposta: b)"
            letter_only = re.match(r"^([A-Ea-e])[.)\]]?$", ans_clean)
            if letter_only and letter_only.group(1).upper() in option_letters:
                correct_answer = option_letters[letter_only.group(1).upper()]
            else:
                correct_answer = ans_clean

        if not correct_answer:
            warnings.append(
                f"Blocco {idx} scartato (nessuna risposta corretta identificabile): '{question[:70]}'"
            )
            continue

        item: dict[str, Any] = {
            "question": question,
            "options": options if options else [correct_answer],
            "correct_answer": correct_answer,
            "source": source_label,
            "source_type": source_label,
            "lang": "it",
        }
        if default_topic:
            item["topic"] = default_topic
        parsed.append(item)

    return parsed, warnings


def _read_input_text(path_arg: str) -> str:
    if path_arg == "-":
        return sys.stdin.read()
    return Path(path_arg).read_text(encoding="utf-8")


def _normalize_option_match(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip()).lower()


def validate_and_deduplicate(
    candidates: list[dict[str, Any]],
    existing_keys: set[str],
    subject: dict[str, Any],
    source_label: str,
    default_topic: str | None,
) -> tuple[list[dict[str, Any]], int, list[str]]:
    valid: list[dict[str, Any]] = []
    duplicates = 0
    errors: list[str] = []
    seen_batch: set[str] = set()
    today = date.today().isoformat()

    for idx, raw in enumerate(candidates, start=1):
        if not isinstance(raw, dict):
            errors.append(f"Elemento {idx} scartato: non è un oggetto JSON valido.")
            continue

        question = re.sub(r"\s+", " ", str(raw.get("question", "")).strip())
        if not question:
            errors.append(f"Elemento {idx} scartato: testo domanda mancante.")
            continue

        correct_raw = raw.get("correct_answer")
        if correct_raw is None or not str(correct_raw).strip():
            errors.append(
                f"Elemento {idx} scartato (risposta corretta mancante): '{question[:70]}'"
            )
            continue
        correct_answer = re.sub(r"\s+", " ", str(correct_raw).strip())

        options_raw = raw.get("options")
        if isinstance(options_raw, list):
            options = [
                re.sub(r"\s+", " ", str(opt).strip())
                for opt in options_raw
                if str(opt).strip()
            ]
        else:
            options = []

        if not options:
            options = [correct_answer]

        if len(options) >= 2:
            norm_map = {_normalize_option_match(opt): opt for opt in options}
            norm_correct = _normalize_option_match(correct_answer)
            if norm_correct not in norm_map:
                errors.append(
                    f"Elemento {idx} scartato (correct_answer non corrisponde a nessuna opzione): "
                    f"'{question[:70]}' | answer='{correct_answer[:40]}'"
                )
                continue
            correct_answer = norm_map[norm_correct]

        q_key = bsb.normalize_question_key(question)
        if q_key in existing_keys or q_key in seen_batch:
            duplicates += 1
            continue
        seen_batch.add(q_key)

        correct_index = options.index(correct_answer) if correct_answer in options else 0
        record: dict[str, Any] = {
            "question": question,
            "type": "multiple_choice" if len(options) >= 2 else "open",
            "options": options,
            "correct_answer": correct_answer,
            "correct_index": correct_index,
            "topic": str(
                raw.get("topic") or default_topic or subject.get("shortName") or subject["name"]
            ).strip(),
            "source": str(raw.get("source") or source_label).strip(),
            "source_type": str(raw.get("source_type") or source_label).strip(),
            "explanation": str(raw.get("explanation") or "").strip() or None,
            "lang": str(raw.get("lang") or "it").strip(),
            "added_at": str(raw.get("added_at") or today).strip(),
            "is_critical": bool(raw.get("is_critical", False)),
            "is_expert_verified": bool(raw.get("is_expert_verified", False)),
        }
        valid.append(record)

    return valid, duplicates, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Importa domande validate in data/subjects/<id>/manual_imports.json."
    )
    parser.add_argument("--subject", required=True, help="ID della materia target")
    inp = parser.add_mutually_exclusive_group(required=True)
    inp.add_argument("--json", dest="json_path", help="Percorso file JSON o '-' per stdin")
    inp.add_argument("--whatsapp", dest="wa_path", help="Percorso file testo/export WhatsApp o '-' per stdin")
    parser.add_argument(
        "--source",
        default=f"WhatsApp / Appunti ({date.today().isoformat()})",
        help="Etichetta fonte",
    )
    parser.add_argument("--topic", help="Argomento predefinito se non specificato")
    parser.add_argument("--dry-run", action="store_true", help="Valida e mostra anteprima senza salvare")
    parser.add_argument("--no-build", action="store_true", help="Non rigenerare app/questions.js")
    args = parser.parse_args(argv)

    config = bsb.load_subjects_config()
    subject = next((s for s in config.get("subjects", []) if s["id"] == args.subject), None)
    if not subject:
        print(f"Errore: materia '{args.subject}' non trovata in data/subjects.json.", file=sys.stderr)
        return 1

    parse_warnings: list[str] = []
    if args.json_path:
        raw_text = _read_input_text(args.json_path)
        data = json.loads(raw_text)
        if not isinstance(data, list):
            print("Errore: il JSON in ingresso deve essere una lista di oggetti domanda.", file=sys.stderr)
            return 1
        candidates = data
    else:
        raw_text = _read_input_text(args.wa_path)
        candidates, parse_warnings = parse_whatsapp_text(raw_text, args.topic, args.source)

    existing_questions = bsb.load_subject_questions(subject)
    existing_keys = {bsb.normalize_question_key(q["question"]) for q in existing_questions}

    valid, duplicates, validation_errors = validate_and_deduplicate(
        candidates=candidates,
        existing_keys=existing_keys,
        subject=subject,
        source_label=args.source,
        default_topic=args.topic,
    )

    all_warnings = parse_warnings + validation_errors
    print(f"=== Report Importazione ({args.subject}) ===")
    print(f"Modalità: {'DRY-RUN (nessun file modificato)' if args.dry_run else 'SCRITTURA'}")
    print(f"Nuove domande valide: {len(valid)}")
    print(f"Duplicati saltati: {duplicates}")
    print(f"Avvisi / scartate: {len(all_warnings)}")

    for msg in all_warnings:
        print(f"  [!] {msg}")

    if args.dry_run:
        for idx, item in enumerate(valid[:10], start=1):
            print(f"  [+{idx}] {item['question'][:90]} -> {item['correct_answer'][:60]}")
        return 0

    if not valid:
        print("Nessuna nuova domanda da aggiungere.")
        return 0

    manual_rel = f"data/subjects/{subject['id']}/manual_imports.json"
    manual_path = bsb.PROJECT_ROOT / manual_rel
    manual_path.parent.mkdir(parents=True, exist_ok=True)
    current_manual: list[dict[str, Any]] = []
    if manual_path.exists():
        current_manual = json.loads(manual_path.read_text(encoding="utf-8"))
        if not isinstance(current_manual, list):
            raise ValueError(f"Expected JSON list in {manual_path}")

    current_manual.extend(valid)
    manual_path.write_text(
        json.dumps(current_manual, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # Ensure manual_imports.json is registered in subject's sourceFiles
    source_files = subject.setdefault("sourceFiles", [])
    if manual_rel not in source_files:
        source_files.append(manual_rel)
        bsb.save_subjects_config(config)

    print(f"Salvate {len(valid)} domande in {manual_rel}.")

    if not args.no_build:
        bsb.build_bundle()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
