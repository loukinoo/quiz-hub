#!/usr/bin/env python3
"""
manage_subjects.py
CLI helper to manage subjects in data/subjects.json and rebuild app/questions.js.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

import build_subjects_bundle as bsb  # noqa: E402

SLUG_RE = re.compile(r"^[a-z0-9-]+$")


def _find_subject(config: dict, subject_id: str) -> dict | None:
    for subj in config.get("subjects", []):
        if subj.get("id") == subject_id:
            return subj
    return None


def cmd_list(_args: argparse.Namespace) -> int:
    config = bsb.load_subjects_config()
    default_id = config.get("defaultSubject")
    print(f"Sessione: {config.get('sessionLabel', 'Sessione Corrente')}")
    print(f"Predefinita: {default_id}")
    print("-" * 72)
    for subj in config.get("subjects", []):
        questions = bsb.load_subject_questions(subj)
        star = "*" if subj["id"] == default_id else " "
        status = subj.get("statusLabel") or subj.get("status") or "active"
        print(
            f"[{star}] {subj['id']:<20} {subj.get('icon', '📘')} {subj['name']} "
            f"| {len(questions)} quesiti | {status}"
        )
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    subject_id = args.id.strip().lower()
    if not SLUG_RE.match(subject_id):
        print(
            f"Errore: id '{subject_id}' non valido. Usa solo lettere minuscole, numeri e trattini (es. 'diritto-privato').",
            file=sys.stderr,
        )
        return 1

    config = bsb.load_subjects_config()
    if _find_subject(config, subject_id):
        print(f"Errore: la materia '{subject_id}' esiste già.", file=sys.stderr)
        return 1

    manual_rel = f"data/subjects/{subject_id}/manual_imports.json"
    manual_abs = bsb.PROJECT_ROOT / manual_rel
    manual_abs.parent.mkdir(parents=True, exist_ok=True)
    if not manual_abs.exists():
        manual_abs.write_text("[]\n", encoding="utf-8")

    entry = {
        "id": subject_id,
        "name": args.name.strip(),
        "shortName": (args.short_name or args.name).strip(),
        "icon": args.icon,
        "professor": args.professor.strip(),
        "academicYear": args.year.strip(),
        "status": "active",
        "statusLabel": "In studio",
        "exam": {
            "questionCount": args.exam_questions,
            "durationMinutes": args.exam_minutes,
            "passScore": args.pass_score,
        },
        "auditReport": None,
        "sourceFiles": [manual_rel],
    }

    config.setdefault("subjects", []).append(entry)
    if args.set_default:
        config["defaultSubject"] = subject_id

    bsb.save_subjects_config(config)
    bsb.build_bundle()
    print(f"Materia '{subject_id}' aggiunta ({manual_rel}).")
    if args.set_default:
        print(f"Materia predefinita impostata su '{subject_id}'.")
    return 0


def cmd_set_default(args: argparse.Namespace) -> int:
    config = bsb.load_subjects_config()
    if not _find_subject(config, args.id):
        print(f"Errore: materia '{args.id}' non trovata.", file=sys.stderr)
        return 1
    config["defaultSubject"] = args.id
    bsb.save_subjects_config(config)
    bsb.build_bundle()
    print(f"Materia predefinita aggiornata a '{args.id}'.")
    return 0


def cmd_set_status(args: argparse.Namespace) -> int:
    config = bsb.load_subjects_config()
    subj = _find_subject(config, args.id)
    if not subj:
        print(f"Errore: materia '{args.id}' non trovata.", file=sys.stderr)
        return 1
    subj["status"] = args.status
    subj["statusLabel"] = args.label or (
        "Esame dato" if args.status == "completed" else "In studio"
    )
    bsb.save_subjects_config(config)
    bsb.build_bundle()
    print(f"Stato di '{args.id}' aggiornato a '{subj['status']}' ({subj['statusLabel']}).")
    return 0


def cmd_set_session(args: argparse.Namespace) -> int:
    config = bsb.load_subjects_config()
    config["sessionLabel"] = args.label.strip()
    bsb.save_subjects_config(config)
    bsb.build_bundle()
    print(f"Etichetta sessione aggiornata a '{config['sessionLabel']}'.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gestisce le materie della piattaforma quiz.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="Elenca tutte le materie configurate")
    p_list.set_defaults(func=cmd_list)

    p_add = sub.add_parser("add", help="Aggiunge una nuova materia")
    p_add.add_argument("id", help="Slug identificativo (es. psicologia-generale)")
    p_add.add_argument("--name", required=True, help="Nome completo della materia")
    p_add.add_argument("--short-name", help="Nome breve")
    p_add.add_argument("--icon", default="📘", help="Emoji/icona materia")
    p_add.add_argument("--professor", default="", help="Docente del corso")
    p_add.add_argument("--year", default="A.A. 2026/27", help="Anno accademico")
    p_add.add_argument("--exam-questions", type=int, default=30, help="Numero domande simulazione")
    p_add.add_argument("--exam-minutes", type=int, default=30, help="Durata simulazione in minuti")
    p_add.add_argument("--pass-score", type=int, default=18, help="Punteggio minimo superamento")
    p_add.add_argument("--set-default", action="store_true", help="Imposta come materia predefinita")
    p_add.set_defaults(func=cmd_add)

    p_def = sub.add_parser("set-default", help="Imposta la materia predefinita della sessione")
    p_def.add_argument("id", help="ID materia")
    p_def.set_defaults(func=cmd_set_default)

    p_status = sub.add_parser("set-status", help="Aggiorna lo stato della materia")
    p_status.add_argument("id", help="ID materia")
    p_status.add_argument("status", choices=["active", "completed"])
    p_status.add_argument("--label", help="Etichetta visiva (es. 'Esame dato', 'In studio')")
    p_status.set_defaults(func=cmd_set_status)

    p_sess = sub.add_parser("set-session", help="Imposta il nome della sessione corrente")
    p_sess.add_argument("label", help="Etichetta sessione (es. 'Sessione Invernale 2027')")
    p_sess.set_defaults(func=cmd_set_session)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
