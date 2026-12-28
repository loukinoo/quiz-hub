#!/usr/bin/env python3
"""
build_subjects_bundle.py
Reads data/subjects.json and builds the multi-subject offline bundle app/questions.js.
Exposes:
- window.QUIZ_CATALOG
- window.QUIZ_DATABASES
- window.NEUROMARKETING_DB (backward compatibility)
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SUBJECTS_CONFIG_PATH = DATA_DIR / "subjects.json"
OUTPUT_BUNDLE_PATH = PROJECT_ROOT / "app" / "questions.js"


def normalize_question_key(text: str) -> str:
    value = unicodedata.normalize("NFKD", text or "")
    value = value.encode("ascii", "ignore").decode("ascii")
    value = value.lower()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def load_subjects_config(path: Path = SUBJECTS_CONFIG_PATH) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing subjects config: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def save_subjects_config(config: dict[str, Any], path: Path = SUBJECTS_CONFIG_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _normalize_item(item: dict[str, Any], subject: dict[str, Any], seq: int) -> dict[str, Any]:
    record = dict(item)
    question_text = str(record.get("question", "")).strip()
    options = record.get("options")
    if not isinstance(options, list):
        options = []
    options = [str(opt).strip() for opt in options if str(opt).strip()]

    correct_answer = record.get("correct_answer")
    if correct_answer is not None:
        correct_answer = str(correct_answer).strip()

    if not options and correct_answer:
        options = [correct_answer]

    record["question"] = question_text
    record["options"] = options
    record["correct_answer"] = correct_answer
    record["topic"] = str(record.get("topic") or subject.get("shortName") or subject["name"]).strip()
    record["source_type"] = str(record.get("source_type") or "Importazione Manuale").strip()
    record["lang"] = str(record.get("lang") or "it").strip()
    record["subject_id"] = subject["id"]
    if not record.get("uid"):
        prefix = re.sub(r"[^A-Z0-9]", "", subject["id"].upper())[:4] or "SUBJ"
        record["uid"] = f"{prefix}_{seq:04d}"
    return record


def load_subject_questions(subject: dict[str, Any]) -> list[dict[str, Any]]:
    questions: list[dict[str, Any]] = []
    seen_keys: dict[str, int] = {}

    for rel_path in subject.get("sourceFiles", []):
        src_path = PROJECT_ROOT / rel_path
        if not src_path.exists():
            continue
        raw_data = json.loads(src_path.read_text(encoding="utf-8"))
        if not isinstance(raw_data, list):
            raise ValueError(f"Expected JSON list in {src_path}")
        for raw_item in raw_data:
            if not isinstance(raw_item, dict):
                continue
            item = _normalize_item(raw_item, subject, len(questions) + 1)
            if not item["question"]:
                continue
            key = normalize_question_key(item["question"])
            if not key:
                continue
            # Preserve existing rich entries; fill missing answer if a later file provides one.
            # Note: keep intentional duplicate entries from questions_db.json? Deduplicate across
            # later source files (e.g., manual_imports) while keeping earlier primary DB entries intact
            # if they came from the same file.
            if key in seen_keys:
                existing = questions[seen_keys[key]]
                if existing.get("correct_answer") is None and item.get("correct_answer"):
                    existing["correct_answer"] = item["correct_answer"]
                    existing["correct_index"] = item.get("correct_index")
                if rel_path.endswith("manual_imports.json"):
                    continue
                if existing.get("_source_file") != rel_path:
                    continue
            else:
                seen_keys[key] = len(questions)
            item["_source_file"] = rel_path
            questions.append(item)

    # Strip internal tracking key and ensure unique sequential uid fallback if missing
    cleaned: list[dict[str, Any]] = []
    for idx, item in enumerate(questions, start=1):
        item.pop("_source_file", None)
        if not item.get("uid"):
            item["uid"] = f"Q_{idx:04d}"
        cleaned.append(item)
    return cleaned


def build_bundle(
    config_path: Path = SUBJECTS_CONFIG_PATH,
    output_path: Path = OUTPUT_BUNDLE_PATH,
) -> dict[str, Any]:
    config = load_subjects_config(config_path)
    subjects_meta: list[dict[str, Any]] = []
    databases: dict[str, list[dict[str, Any]]] = {}

    for subject in config.get("subjects", []):
        subj_id = subject["id"]
        questions = load_subject_questions(subject)
        databases[subj_id] = questions

        topics = {q.get("topic") for q in questions if q.get("topic")}
        critical_count = sum(1 for q in questions if q.get("is_critical"))

        meta = dict(subject)
        meta["questionCount"] = len(questions)
        meta["criticalCount"] = critical_count
        meta["topicsCount"] = len(topics)
        subjects_meta.append(meta)

    default_subject = config.get("defaultSubject")
    valid_ids = {s["id"] for s in subjects_meta}
    if default_subject not in valid_ids and subjects_meta:
        default_subject = subjects_meta[0]["id"]

    generated_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    catalog = {
        "defaultSubject": default_subject,
        "sessionLabel": config.get("sessionLabel", "Sessione Corrente"),
        "generatedAt": generated_at,
        "subjects": subjects_meta,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        fh.write("/* Multi-subject offline quiz bundle - Generato automaticamente */\n")
        fh.write("window.QUIZ_CATALOG = ")
        json.dump(catalog, fh, indent=2, ensure_ascii=False)
        fh.write(";\n")
        fh.write("window.QUIZ_DATABASES = ")
        json.dump(databases, fh, indent=2, ensure_ascii=False)
        fh.write(";\n")
        fh.write("window.NEUROMARKETING_DB = window.QUIZ_DATABASES.neuromarketing || [];\n")

    print(
        f"Bundle generato: {output_path} "
        f"({len(subjects_meta)} materie, {sum(len(v) for v in databases.values())} quesiti totali)"
    )
    return catalog


if __name__ == "__main__":
    build_bundle()
