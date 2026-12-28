# 🧠 IULM Neuromarketing — Piattaforma Quiz, Web Scraper & Audit
**Corso di Laurea in Comunicazione, Media e Pubblicità — Università IULM (A.A. 2024/25)**  
**Docente:** Prof. Vincenzo Russo  
**Materiali inclusi:** PDF ufficiale d'esame (`DOMANDE NEUROMARKETING copia 3.pdf`), suite di scraper automatici per nuove domande reali dal web, audit formale di coerenza e Web App interattiva per simulazioni e studio per argomento.

---

## 🚀 Come Far Funzionare la Web App (Zero Installazioni, Anche per chi NON ha Python)

La piattaforma è progettata per funzionare **al 100% offline su qualunque computer (Mac o Windows) o dispositivo (iPad/iPhone/Android)** senza bisogno di Python, terminale o installazioni:

### 🌟 Opzione 1 (Consigliata per la tua ragazza: 1 solo file pronto all'uso)
Nella cartella principale trovi già pronto:
👉 [`IULM_Neuromarketing_Quiz.html`](file:///Users/lucabagini/Uni/Dede/IULM_Neuromarketing_Quiz.html) *(oppure l'archivio compresso [`IULM_Neuromarketing_Quiz.zip`](file:///Users/lucabagini/Uni/Dede/IULM_Neuromarketing_Quiz.zip) di appena 117 KB)*.

1. **Inviale semplicemente il file** (via AirDrop, WhatsApp, Telegram, Mail o Google Drive).
2. Lei deve solo **fare doppio clic sul file**:
   - Su Mac si aprirà direttamente in **Safari** o **Chrome**.
   - Su Windows si aprirà direttamente in **Chrome**, **Edge** o **Firefox**.
   - Funziona perfino su **iPad o iPhone** aprendolo con Safari.
3. **Fatto!** L'intera applicazione con tutti i 935 quesiti, le simulazioni d'esame e la sezione errori è attiva e funzionante senza internet.

---

### Opzione 2 (Dalla cartella del progetto)
Basta fare doppio clic sul file [`app/index.html`](file:///Users/lucabagini/Uni/Dede/app/index.html) all'interno del Finder o di Esplora Risorse.

---

### Opzione 3 (Server locale, per sviluppatori con Python)
```bash
python3 -m http.server 3456 --directory app
```
Poi apri nel browser: **http://localhost:3456**

---

## 🎯 Funzionalità della Web App

1. **🎯 Allenamento alla Cieca (Blind Practice)**:
   - Le risposte corrette sono **rigorosamente nascoste** prima del click.
   - Feedback visivo immediato: verde smeraldo per risposta esatta, rosso carminio con indicazione della corretta per errore.
   - Spiegazione teorica e citazione esatta della fonte/pagina di provenienza.
2. **⏱️ Simulazione d'Esame IULM (30 Domande / 30 Minuti)**:
   - Genera una vera prova d'esame estraendo casualmente 30 domande dal programma IULM.
   - Timer alla rovescia da 30:00 minuti con griglia rapida di navigazione 1-30.
   - Calcolo automatico del voto in trentesimi (/30) e scheda riepilogativa.
3. **🔄 Ripasso Errori (Smart Spaced Review)**:
   - Ogni volta che la studentessa sbaglia una domanda, questa viene memorizzata automaticamente nel browser (`localStorage`).
   - La scheda "Ripasso Errori" permette di esercitarsi solo sui propri punti deboli fino alla padronanza assoluta.
4. **📚 Filtro per Argomento & Moduli**:
   - *Comunicare il Vino* (Modulo speciale IULM: Bellasera, Mind Chair, Shepherd)
   - *Euristiche, Bias e Processi Decisionali* (Razionalità limitata, Framing, Dissonanza cognitiva, Effetto dote)
   - *Neuroscienze e Metodi d'Indagine* (EEG, Eye-Tracking, fMRI, IAT, FACS)
   - *Memoria, Apprendimento e Condizionamento* (Pavlov, Skinner, Bandura, Chunking)
   - *Emozioni, Motivazione e Risposte Fisiologiche* (Ekman, Damasio, LeDoux, Cannon, Plutchik)
   - *Atteggiamenti, Persuasione e Comunicazione* (Katz, ELM Petty & Cacioppo, McGuire, Yale)
   - *Identità, Valori e Sociologia dei Consumi* (Hofstede, VALS 2, Solomon, Rokeach, Balmer & Greyser)
5. **⚠️ Risposte Sospette (Revisione Critica Accademica)**:
   - Sezione speciale che isola i 12 quesiti / 8 casi cardine del PDF originale in cui gli appunti degli studenti contengono errori accertati (es. confusione tra Valenza ed Arousal), contraddizioni tra pagine o dubbi con punto di domanda.
   - Confronto a doppio box: 🔴 *Segnata nel PDF* vs 🟢 *Risposta Accademica Convalidata* con spiegazione dettagliata basata sui testi del Prof. Russo.
   - Banner di allerta attivo durante la modalità allenamento per non memorizzare mai l'errore.
6. **🔍 Ricerca Istantanea nell'Archivio**:
   - Cerca qualsiasi autore, studio, esperimento o parola chiave sui 935 quesiti verificati al 100% in lingua italiana.

---

## 🌐 Suite di Web Scraping: Come Scaricare Nuove Domande dal Web

Tutti gli script si trovano nella cartella `scripts/` e salvano solo dati autentici senza inventare contenuti:

### 1. Scraping da Daypo (Test ed Esercitazioni Online)
Scarica test completi con domande, opzioni e risposte corrette validate:
```bash
source .venv/bin/activate
python scripts/scrapers/scrape_daypo.py
```

### 2. Scraping da Skuola.net (Appunti d'Esame IULM)
Estrae le dispense d'esame relative al corso IULM del Prof. Russo:
```bash
python scripts/scrapers/scrape_skuola_docsity.py
```

### 3. Scraping da Quizlet (Set Flashcard IULM)
Scarica set di flashcard Quizlet (utilizza Chromium per gestire i controlli bot):
```bash
python scripts/scrapers/scrape_quizlet.py "https://quizlet.com/it/763425286/domande-neuromarketing-iulm-2022-2023-flash-cards/"
```
*(Aggiungi `--headful` per visualizzare la finestra del browser se richiesto)*.

### 4. Crawler Web per Documenti PDF d'Esame
Cerca e scarica automaticamente nuovi file PDF d'esame dal web nella cartella `data/downloads/`:
```bash
python scripts/scrapers/web_search_downloader.py
```

### 5. Aggiornamento e Costruzione Database
Dopo aver eseguito qualsiasi scraper, per aggiornare la Web App basta lanciare:
```bash
python scripts/merge_and_build_db.py
python scripts/run_audit.py
```

---

## 📊 Report di Audit Formale
L'audit completo di tutto ciò che emerge (duplicati, coerenza tra pagine, tasso di risposte verificate, analisi delle discrepanze) è consultabile nel file:
👉 **[`audit/AUDIT_REPORT.md`](file:///Users/lucabagini/Uni/Dede/audit/AUDIT_REPORT.md)**
