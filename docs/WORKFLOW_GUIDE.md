# Guida Operativa — Watcher IULM, Piattaforma Multi-Materia & Import Domande

---

## 1. Watcher Giornaliero Bandi Part-Time IULM 2026-27

Lo script [`watcher/iulm_watcher.py`](file:///Users/lucabagini/Uni/Dede/watcher/iulm_watcher.py) controlla ogni giorno la pagina ufficiale IULM e distingue i nuovi bandi **part-time / 150 ore 2026-27** dai PDF _Peer to Peer 26-27_ già presenti online (evitando falsi positivi).

### Configurare Telegram e Slack

1. Copia il template:
   ```bash
   cp watcher/config.example.env watcher/config.local.env
   ```
2. Apri `watcher/config.local.env` (ignorato da Git) e compila:
   - **Telegram**: crea un bot con `@BotFather` (`/newbot`), inserisci `TELEGRAM_BOT_TOKEN`, scrivi un messaggio al bot, apri `https://api.telegram.org/bot<TOKEN>/getUpdates` e copia il `chat.id` in `TELEGRAM_CHAT_ID`.
   - **Slack**: crea una Slack App su `https://api.slack.com/apps` → _Incoming Webhooks_ → attiva → _Add New Webhook to Workspace_ → incolla l'URL in `SLACK_WEBHOOK_URL`.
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

1. Incolla in chat uno o più **screenshot** (es. foto di quiz, slide, prove) oppure **messaggi WhatsApp** e indica la materia (es. _"Aggiungi queste domande a `diritto-privato`"_).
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

## 4. Deploy Privato su Oracle + Tailscale (HTTPS + PWA Offline)

La web app non è esposta su Internet: gira solo nella tua tailnet tramite `tailscale serve`, con certificato HTTPS valido automatico e supporto offline grazie al Service Worker (`app/sw.js`).

### Configurazione iniziale (una volta sola)
1. Nella [Tailscale Admin Console](https://login.tailscale.com/admin/dns) abilita **MagicDNS** e **HTTPS Certificates**.
2. Sulla macchina Oracle:
   ```bash
   sudo mkdir -p /srv/iulm-quiz
   sudo chown "$USER":"$USER" /srv/iulm-quiz
   sudo tailscale serve --bg --https=8443 /srv/iulm-quiz
   ```
   Verifica con: `tailscale serve status`.

### Aggiornare l'app dal Mac (ogni volta che cambi domande o materie)
```bash
# Con la tua chiave SSH Oracle
rsync -avz --delete -e "ssh -i /percorso/chiave-oracle.key" \
  /Users/lucabagini/Uni/Dede/app/ ubuntu@instance-20261017-1525:/srv/iulm-quiz/
```
*(In alternativa, puoi abilitare **Tailscale SSH** sulla Oracle con `sudo tailscale set --ssh` e lanciare `rsync` senza `-e "ssh -i ..."`, oppure aggiungere un blocco `Host instance-20261017-1525` in `~/.ssh/config` con lo stesso `IdentityFile` dell'IP Oracle.)*

### Installazione come PWA (anche offline)
1. Con Tailscale attivo, apri `https://<nome-oracle>.<tuo-tailnet>.ts.net:8443/` in Safari (iPhone/iPad/Mac) o Chrome.
2. Su Safari: **Condividi → Aggiungi a schermata Home**.
3. Il Service Worker (`app/sw.js`) usa strategia *network-first*: quando Tailscale è attivo scarica sempre gli aggiornamenti, e quando non c'è rete o Tailscale è spento apre comunque l'ultima versione salvata offline.

Per il backup del codice su GitHub puoi mantenere un repository **privato** (`.gitignore` esclude già `watcher/config.local.env`, `watcher/state/`, `watcher/logs/`, `inbox/`, `2 anno/` e i file standalone).
