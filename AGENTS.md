# Istruzioni del progetto — Dede / IULM Quiz Hub

## Contesto

Web app statica multi-materia di quiz per gli esami IULM (`app/`, installabile come PWA con Service Worker offline e servita privatamente su Oracle + Tailscale HTTPS), più una suite Python per gestione materie, importazione domande (PDF, scraper, immagini/WhatsApp), merge, audit, build standalone e watcher giornaliero dei bandi part-time IULM (`watcher/`).

## Comandi

- Server locale: `python3 -m http.server 3456 --directory app`
- Gestione materie e sessione: `.venv/bin/python scripts/manage_subjects.py list | add | set-default | set-status | set-session`
- Ricostruisci database Neuromarketing e `app/questions.js` multi-materia: `.venv/bin/python scripts/merge_and_build_db.py`
- Ricostruisci solo `app/questions.js` multi-materia: `.venv/bin/python scripts/build_subjects_bundle.py`
- Importa nuove domande (JSON o WhatsApp): `.venv/bin/python scripts/import_questions.py --subject <id> (--json - | --whatsapp <file>) [--dry-run]`
- Audit Neuromarketing: `.venv/bin/python scripts/run_audit.py`
- Build standalone (`IULM_Neuromarketing_Quiz.html` e `.zip`): `.venv/bin/python scripts/build_standalone.py`
- Watcher IULM: `.venv/bin/python watcher/iulm_watcher.py [--check | --init | --test-notify | --dry-run]`

## Importazione Domande da Immagini o Messaggi WhatsApp

Quando l'utente incolla screenshot o messaggi WhatsApp chiedendo di aggiungerli a una materia:
1. Estrai solo domande, opzioni e risposte chiaramente verificabili dal materiale fornito. Non inventare mai risposte mancanti.
2. Verifica che la materia esista con `scripts/manage_subjects.py list` (altrimenti proponi o esegui `add`).
3. Passa il JSON estratto via stdin a `.venv/bin/python scripts/import_questions.py --subject <id> --json - --dry-run` e mostra il riepilogo (nuove valide, duplicati saltati, eventuali scarti/dubbi).
4. Esegui senza `--dry-run` per salvare in `data/subjects/<id>/manual_imports.json` e rigenerare `app/questions.js`.

## Convenzioni

- Leggi i file coinvolti prima di modificarli; mantieni le modifiche minime.
- Non modificare a mano i file generati (`app/questions.js`, `data/questions_db.json`, `IULM_Neuromarketing_Quiz.html`, `.zip`): rigenerali con gli script.
- Non eseguire gli scraper senza richiesta esplicita: usano la rete e modificano i dati.
- Non inventare domande, risposte o fonti: ogni contenuto deve restare verificabile.
- Gli script contengono percorsi assoluti macOS: non generalizzarli senza necessità.
- Non leggere, stampare o committare `watcher/config.local.env`.
- Non eseguire commit, push o pubblicazioni senza richiesta esplicita.
- Nelle review elenca i findings per severità (bloccante, alto, medio, basso) con `file:linea`.
