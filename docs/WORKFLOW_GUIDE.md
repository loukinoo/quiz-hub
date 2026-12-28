# Guida Operativa — Watcher IULM, Piattaforma Multi-Materia & Import Domande

---

## 1. Watcher Giornaliero Bandi Part-Time IULM 2026-27

Lo script [`watcher/iulm_watcher.py`](file:///Users/lucabagini/Uni/Dede/watcher/iulm_watcher.py) controlla ogni giorno la pagina ufficiale IULM e distingue i nuovi bandi **part-time / 150 ore 2026-27** dai PDF *Peer to Peer 26-27* già presenti online (evitando falsi positivi).

### Configurare Telegram e Slack
1. Copia il template:
   ```bash
   cp watcher/config.example.env watcher/config.local.env
   ```
2. Apri `watcher/config.local.env` (ignorato da Git) e compila:
   - **Telegram**: crea un bot con `@BotFather` (`/newbot`), inserisci `TELEGRAM_BOT_TOKEN`, scrivi un messaggio al bot, apri `https://api.telegram.org/bot<TOKEN>/getUpdates` e copia il `chat.id` in `TELEGRAM_CHAT_ID`.
   - **Slack**: crea una Slack App su `https://api.slack.com/apps` → *Incoming Webhooks* → attiva → *Add New Webhook to Workspace* → incolla l'URL in `SLACK_WEBHOOK_URL`.
3. Testa tutti i canali (macOS + Telegram + Slack):
   ```bash
   .venv/bin/python watcher/iulm_watcher.py --test-notify
   ```
4. Esegui un controllo manuale a secco:
   ```bash
   .venv/bin/python watcher/iulm_watcher.py --check --dry-run
   ```

### Attivare il controllo automatico giornaliero su Mac (ore 09:00)
```bash
./watcher/install_launchd.sh
```
Per cambiare orario, modifica `Hour` e `Minute` in `watcher/com.dede.iulm-watcher.plist` e rilancia `./watcher/install_launchd.sh`.
Per disattivarlo:
```bash
./watcher/uninstall_launchd.sh
```
I log finiscono in `watcher/logs/watcher.log`.

---

## 2. Gestire Materie e Materia Predefinita di Sessione

La configurazione sta in `data/subjects.json` e si gestisce da terminale con `scripts/manage_subjects.py`:

```bash
# Elenca materie, numero quesiti e quale è predefinita (*)
.venv/bin/python scripts/manage_subjects.py list

# Aggiungi una nuova materia e impostala come predefinita per questa sessione
.venv/bin/python scripts/manage_subjects.py add diritto-privato \
  --name "Diritto Privato" \
  --icon "⚖️" \
  --professor "Prof. ..." \
  --year "A.A. 2026/27" \
  --exam-questions 30 \
  --exam-minutes 30 \
  --set-default

# Cambia la materia predefinita quando inizi una nuova sessione
.venv/bin/python scripts/manage_subjects.py set-default neuromarketing

# Segna una materia come esame già dato (compare ✓ nel selettore)
.venv/bin/python scripts/manage_subjects.py set-status neuromarketing completed --label "Esame dato"

# Aggiorna il nome della sessione mostrato nel footer
.venv/bin/python scripts/manage_subjects.py set-session "Sessione Invernale 2027"
```

Quando pubblichi un aggiornamento cambiando `defaultSubject`, la web app rileva automaticamente il cambio su `localStorage` e apre la nuova materia predefinita anche sul telefono/Mac della tua amica (che può comunque cambiare materia in qualsiasi momento dal menu in alto o tramite link diretto `?subject=diritto-privato`).

---

## 3. Inserire Nuove Domande da Immagini o WhatsApp

### Metodo A (Consigliato — Ibrido con Antigravity)
1. Incolla in chat uno o più **screenshot** (es. foto di quiz, slide, prove) oppure **messaggi WhatsApp** e indica la materia (es. *"Aggiungi queste domande a `diritto-privato`"*).
2. L'agente trascrive solo i contenuti visibili (senza mai inventare risposte mancanti), costruisce un JSON validato e lo passa in pipe a:
   ```bash
   .venv/bin/python scripts/import_questions.py --subject <id> --json - --dry-run
   ```
   Dopo verifica, esegue senza `--dry-run`: le domande vengono deduplicate, salvate in `data/subjects/<id>/manual_imports.json` e `app/questions.js` viene rigenerato automaticamente.

### Metodo B (Export testuale WhatsApp da terminale)
Formati riconosciuti:
- Prefissi WhatsApp (`[12/01/27, 15:30:10] Nome:` e `12/01/27, 15:30 - Nome:`)
- Domande numerate (`1.`, `D:`, `Q:`, `Domanda:`)
- Opzioni (`A)`, `a.`, `-`, `•`)
- Risposta corretta marcata con `✅`, `✓`, `[x]`, `(corretta)` oppure riga `R:` / `Risposta:` / `Corretta:` (anche solo la lettera, es. `R: B`).

```bash
# Anteprima e verifica (nessun file modificato)
.venv/bin/python scripts/import_questions.py --subject <id> --whatsapp percorso/chat.txt --dry-run

# Importazione effettiva e rebuild bundle
.venv/bin/python scripts/import_questions.py --subject <id> --whatsapp percorso/chat.txt --source "Gruppo WhatsApp"
```
I blocchi senza risposta corretta identificabile vengono segnalati e **scartati** automaticamente per non inquinare il database.

---

## 4. Pubblicare su GitHub Pages (Link Fisso + PWA)

Con il workflow già pronto in `.github/workflows/deploy-pages.yml`:

1. Inizializza il repo Git nella cartella `/Users/lucabagini/Uni/Dede` (il `.gitignore` esclude già segreti del watcher, PDF pesanti e cache locali):
   ```bash
   git init -b main
   git add .
   git commit -m "Multi-subject quiz hub, watcher and Pages workflow"
   ```
2. Crea un repository su GitHub (es. `iulm-quiz-hub`) e collegalo:
   ```bash
   git remote add origin https://github.com/<TUO_UTENTE>/iulm-quiz-hub.git
   git push -u origin main
   ```
3. Su GitHub: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
4. Dopo circa 1 minuto avrai un link fisso `https://<TUO_UTENTE>.github.io/iulm-quiz-hub/`.
5. La tua amica può aprirlo in Safari (iPhone/iPad/Mac) e fare **Condividi → Aggiungi a schermata Home**: si comporta come un'app vera e riceve tutti i tuoi futuri aggiornamenti semplicemente ricaricando la pagina dopo ogni tuo `git push`.
