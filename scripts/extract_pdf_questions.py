#!/usr/bin/env python3
"""
extract_pdf_questions.py
Estrae con precisione geometrica e vettoriale tutte le domande, opzioni e risposte corrette
dal PDF ufficiale 'DOMANDE NEUROMARKETING copia 3.pdf' (79 pagine).
Nessuna informazione viene inventata: tutto è ancorato a coordinate ed evidenziazioni reali.
"""

import os
import sys
import json
import re
import unicodedata
import pymupdf

PDF_PATH = "/Users/lucabagini/Uni/Dede/2 anno/DOMANDE NEUROMARKETING copia 3.pdf"
OUTPUT_JSON = "/Users/lucabagini/Uni/Dede/data/questions_pdf.json"

TOPIC_RULES = [
    ("Comunicare il Vino", [
        "vino", "vitivinicola", "bellasera", "mind chair", "shepherd", "wine test",
        "super-taster", "milosavljevic", "diu mianzi", "mianzi", "ortonasale", "retronasale",
        "degustazione", "cantina", "sommelier", "vitivinicolo"
    ]),
    ("Neuroscienze e Metodi d'Indagine", [
        "fmri", "eeg", "elettroencefalografia", "eye tracker", "eye-tracker", "iat",
        "implicit association test", "facs", "facial action coding", "elettromiografia",
        "poligrafi", "sistema limbico", "amigdala", "lobi frontali", "corteccia",
        "saccadi", "fissazione", "scan path", "heat map", "focus map", "dipfc",
        "gangli della base", "emisfero", "corpo amigdaloideo", "v1", "marcatore somatico",
        "marcatori somatici"
    ]),
    ("Euristiche, Bias e Processi Decisionali", [
        "euristica", "euristiche", "effetto dote", "framing", "ancoraggio", "disponibilità",
        "rappresentatività", "dissonanza cognitiva", "razionalità limitata", "decision making",
        "paradosso della troppa scelta", "optimistic bias", "pattern f", "locus of control",
        "reattanza", "s-o-r", "simon", "presa di decisione", "processo decisionale"
    ]),
    ("Percezione, Sensi e Psicofisica", [
        "weber", "fechner", "soglia differenziale", "soglia assoluta", "gestalt",
        "sensazione", "percezione", "sinestesia", "stroop", "trasduzione",
        "esterocettive", "enterocettive", "propriocettive", "assuefazione", "chiusura"
    ]),
    ("Memoria, Apprendimento e Condizionamento", [
        "condizionamento", "pavlov", "skinner", "operante", "bandura", "apprendimento",
        "shaping", "modellaggio", "rinforzo", "memoria sensoriale", "breve termine",
        "lungo termine", "chunking", "network associativo", "priming", "interferenza retroattiva",
        "primacy", "recency", "lapses", "slips", "mistakes", "memoria semantica", "episodica"
    ]),
    ("Emozioni, Motivazione e Risposte Fisiologiche", [
        "ekman", "damasio", "ledoux", "le doux", "cannon", "arousal", "plutchik", "valenza",
        "maslow", "mcclelland", "pulsione", "yerkes", "bisogni", "emozioni primarie",
        "emozioni secondarie", "dopamina", "ossitocina", "piacevolezza e attivazione"
    ]),
    ("Atteggiamenti, Persuasione e Comunicazione", [
        "katz", "atteggiamento", "atteggiamenti", "elm", "petty", "cacioppo", "yale",
        "mcguire", "azione ragionata", "comportamento pianificato", "teoria ipodermica",
        "proiettile magico", "agenda setting", "coltivazione", "fear arousing", "kapferer",
        "storytelling", "advergaming", "sleeper", "credibilità della fonte", "disinibizione"
    ]),
    ("Identità, Valori, Cultura e Sociologia dei Consumi", [
        "hofstede", "vals", "mitchell", "solomon", "rokeach", "balmer", "greyser",
        "goffman", "brand equity", "brand identity", "brand personality", "corporate identity",
        "organizational identity", "self-awareness", "self-completion", "socializzazione al consumo",
        "cinese", "collettivismo", "individualismo", "power distance", "trickle down", "gas",
        "bambini", "food neophobia", "identità sociale", "tajfel"
    ])
]

def classify_topic(text, section=""):
    text_lower = (text + " " + section).lower()
    for topic, keywords in TOPIC_RULES:
        for kw in keywords:
            if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
                return topic
    return "Psicologia dei Consumi e Neuromarketing Generale"

def clean_text(text):
    if not text:
        return ""
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'[\r\t]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def get_page_highlights(page):
    hl_rects = []
    for a in page.annots():
        if a.type[0] == 8: # Highlight annot
            hl_rects.append(pymupdf.Rect(a.rect))
    for d in page.get_drawings():
        r_rect = pymupdf.Rect(d['rect'])
        # Escludi riquadri a pagina intera (sfondo pagina)
        if r_rect.width > 550 and r_rect.height > 700:
            continue
        f = d.get('fill')
        if f and isinstance(f, (list, tuple)) and len(f) >= 3:
            r, g, b = f[:3]
            # Escludi bianco e quasi-bianco
            if r > 0.95 and g > 0.95 and b > 0.95:
                continue
            is_yellow = (r > 0.8 and g > 0.7 and b < 0.5) or (r > 0.9 and g > 0.9 and b < 0.2)
            is_green = (g > 0.8 and r < 0.6 and b < 0.6) or (r < 0.4 and g > 0.8) or (r > 0.85 and g > 0.9 and b > 0.8)
            is_purple = (r > 0.8 and b > 0.8 and g < 0.85) or (r > 0.85 and g > 0.68 and b > 0.88)
            is_blue = (b > 0.8 and g > 0.7 and r < 0.6)
            if is_yellow or is_green or is_purple or is_blue:
                hl_rects.append(r_rect)
    return hl_rects

def is_text_highlighted(rect, hl_rects):
    if not hl_rects:
        return False
    cx = (rect.x0 + rect.x1) / 2
    cy = (rect.y0 + rect.y1) / 2
    pt = pymupdf.Point(cx, cy)
    for h in hl_rects:
        if pt in h:
            return True
        if rect.intersects(h):
            overlap_y = max(0, min(rect.y1, h.y1) - max(rect.y0, h.y0))
            if overlap_y > (rect.height * 0.45):
                return True
    return False

def get_page_logical_lines(page, pno):
    """
    Estrae le linee dalla pagina PDF e unisce i glifi di elenco puntato ('-', '•', 'o', '!')
    con la linea successiva se si trovano su una riga separata.
    """
    hl_rects = get_page_highlights(page)
    page_dict = page.get_text("dict")
    
    raw_lines = []
    for b in page_dict['blocks']:
        if 'lines' in b:
            for l in b['lines']:
                spans_text = []
                is_red = False
                for s in l['spans']:
                    spans_text.append(s['text'])
                    c = s['color']
                    if c in [0xb51700, 0xbf0000, 0xff0000, 0xed210a, 0xaa0000]:
                        is_red = True
                t = "".join(spans_text).strip()
                if not t:
                    continue
                r = pymupdf.Rect(l['bbox'])
                is_hl = is_text_highlighted(r, hl_rects) or is_red
                raw_lines.append({
                    "text": t,
                    "rect": r,
                    "is_hl": is_hl,
                    "is_red": is_red,
                    "page": pno + 1
                })
    
    # Merge di punti elenco isolati
    merged = []
    i = 0
    while i < len(raw_lines):
        cur = raw_lines[i]
        t = cur['text']
        # Se è solo un proiettile o marcatore
        if t in ['-', '•', 'o', '!', 'o -'] and (i + 1) < len(raw_lines):
            nxt = raw_lines[i+1]
            merged_line = {
                "text": t + " " + nxt['text'],
                "rect": cur['rect'] | nxt['rect'],
                "is_hl": cur['is_hl'] or nxt['is_hl'],
                "is_red": cur['is_red'] or nxt['is_red'],
                "page": pno + 1
            }
            merged.append(merged_line)
            i += 2
        elif (t.startswith('-') or t.startswith('•') or t.startswith('o')) and len(t) <= 3 and (i + 1) < len(raw_lines):
            nxt = raw_lines[i+1]
            merged_line = {
                "text": t + " " + nxt['text'],
                "rect": cur['rect'] | nxt['rect'],
                "is_hl": cur['is_hl'] or nxt['is_hl'],
                "is_red": cur['is_red'] or nxt['is_red'],
                "page": pno + 1
            }
            merged.append(merged_line)
            i += 2
        else:
            merged.append(cur)
            i += 1
            
    return merged

def extract_all():
    doc = pymupdf.open(PDF_PATH)
    print(f"Aperto documento {PDF_PATH}: {len(doc)} pagine.")
    
    raw_questions = []
    
    # -------------------------------------------------------------
    # FASE 1: Scansione Pagine 1 - 57 (Sezioni a Scelta Multipla / Domande / Appunti)
    # -------------------------------------------------------------
    curr_q = None
    
    for pno in range(0, 57):
        page = doc[pno]
        lines = get_page_logical_lines(page, pno)
        
        # Determina sezione di contesto
        sec_name = "DOMANDE NEUROMARKETING"
        if 12 <= pno < 18:
            sec_name = "DOMANDE NUMERATE PARTE 2"
        elif 18 <= pno < 41:
            sec_name = "FLASHCARDS E QUIZ CAPITOLI"
        elif 41 <= pno < 46:
            sec_name = "DOMANDE COMUNICARE CON IL VINO"
        elif 46 <= pno < 57:
            sec_name = "DOMANDE PSICO"
            
        for l in lines:
            t = l['text'].strip()
            if not t or t in ["DOMANDE NEUROMARKETING", "DOMANDE COMUNICARE CON IL VINO", "DOMANDE PSICO", "ORALE", "!", "•"]:
                continue
            
            # Riconoscimento opzione
            # Opzioni iniziano con: "- ", "o ", "a) ", "b) ", "c) ", "d) ", "1) ", "2) ", "3) "
            is_explicit_opt = (
                t.startswith('- ') or t.startswith('o ') or
                bool(re.match(r'^[•!\s]*[a-d]\)\s*', t)) or
                bool(re.match(r'^[•!\s]*\d\)\s*', t)) and (curr_q is not None and len(curr_q['options']) > 0)
            )

            # Se inizia con • ma è in realtà una domanda (es. "• COSA SI INTENDE...")
            if t.startswith('• ') and not bool(re.match(r'^[•\s]*[a-d]\)', t)):
                after_bullet = t[2:].strip()
                if after_bullet.endswith(':') or after_bullet.endswith('?') or after_bullet.isupper() or any(after_bullet.lower().startswith(w) for w in ["cosa ", "quali ", "quale ", "come ", "secondo ", "per "]):
                    is_explicit_opt = False

            # Riconoscimento inizio domanda
            clean_lead = re.sub(r'^[•!\s]+', '', t).strip()
            is_num_q = bool(re.match(r'^\d+\s*[-.)]\s*', clean_lead)) and not bool(re.match(r'^[•\s]*[a-d]\)', t))
            
            question_prefixes = [
                "secondo ", "quale ", "quali ", "cosa ", "cos'è ", "cos’è ", "in cosa ", "perché ",
                "nella ", "nelle ", "nell'ambito ", "nell’ambito ", "nel ", "nello ", "nei ", "negli ",
                "con l'espressione ", "con il termine ", "con l’espressione ", "con l’identità ", "con l'identità ",
                "il modello ", "la teoria ", "l'effetto ", "l’effetto ", "tra i ", "tra le ",
                "la gerarchia ", "le gerarchie ", "i quattro ", "le quattro ", "il micro-sociologo ",
                "facendo riferimento ", "a quando ", "da quali ", "dalla ", "in riferimento ",
                "l’affidabilità ", "l'affidabilità ", "un ruolo ", "le funzioni "
            ]
            clean_low = clean_lead.lower()
            is_prefix_q = any(clean_low.startswith(p) for p in question_prefixes) and (len(clean_lead.split()) > 3 or clean_lead.endswith(':') or clean_lead.endswith('?'))
            is_punct_q = clean_lead.endswith('?') or clean_lead.endswith(':') or clean_lead.endswith('?:') or 'CAPITOLO' in t
            is_bullet_q = t.startswith('• ') and not bool(re.match(r'^[•\s]*[a-d]\)\s*', t))

            is_question_phrase = (t.startswith('!') or is_bullet_q or is_prefix_q or is_punct_q) and not is_explicit_opt
            if not clean_lead or clean_lead[0].islower():
                is_question_phrase = False
                is_num_q = False
            
            has_check = '✅' in t
            
            if is_explicit_opt and curr_q is not None:
                opt_clean = re.sub(r'^[•!\s]*[a-d0-9]\)\s*|^[-•o]\s*', '', t)
                opt_clean = opt_clean.replace('✅', '').strip()
                curr_q['options'].append({
                    "text": opt_clean,
                    "is_hl": l['is_hl'] or has_check,
                    "page": pno + 1
                })
            else:
                clean_q_text = re.sub(r'^[•!\s]*\d+\s*[-.)]\s*', '', t)
                clean_q_text = re.sub(r'^[•!\s]+', '', clean_q_text).strip()
                
                if curr_q is None:
                    curr_q = {
                        "id": f"pdf_q_{len(raw_questions)+1:03d}",
                        "source_doc": "DOMANDE NEUROMARKETING copia 3.pdf",
                        "start_page": pno + 1,
                        "section": sec_name,
                        "type": "multiple_choice",
                        "question": clean_q_text,
                        "options": []
                    }
                elif len(curr_q['options']) == 0:
                    # Se il quesito non ha ancora opzioni, è un titolo su più righe!
                    curr_q['question'] += " " + clean_q_text
                else:
                    # Il quesito ha già delle opzioni: è una nuova domanda o la continuazione dell'ultima opzione?
                    if is_num_q or is_question_phrase:
                        if curr_q.get('options'):
                            raw_questions.append(curr_q)
                        curr_q = {
                            "id": f"pdf_q_{len(raw_questions)+1:03d}",
                            "source_doc": "DOMANDE NEUROMARKETING copia 3.pdf",
                            "start_page": pno + 1,
                            "section": sec_name,
                            "type": "multiple_choice",
                            "question": clean_q_text,
                            "options": []
                        }
                    else:
                        # Continuazione dell'ultima opzione
                        last_opt = curr_q['options'][-1]
                        last_opt['text'] += " " + clean_q_text.replace('✅', '').strip()
                        if l['is_hl'] or has_check:
                            last_opt['is_hl'] = True
                    
    if curr_q and curr_q.get('options'):
        raw_questions.append(curr_q)
        
    print(f"Fase 1 completata (Pagine 1-57): {len(raw_questions)} domande.")

    # -------------------------------------------------------------
    # FASE 2: Pagine 58 - 76 (Banca StuDocu: Q&A e item numerati)
    # -------------------------------------------------------------
    for pno in range(57, 76):
        page = doc[pno]
        blocks = page.get_text('blocks')
        for b in blocks:
            t = b[4].strip()
            if not t or 'lOMoARcPSD' in t or 'Downloaded by' in t or t == str(pno+1):
                continue
            sub_items = re.split(r'(?<=\s)(?=\b\d{1,3}\.\s+)', t)
            for s in sub_items:
                s_clean = clean_text(s)
                if len(s_clean) < 15:
                    continue
                stem = re.sub(r'^\d+\.\s*', '', s_clean)
                
                # Check se c'è '?' seguito da testo di risposta
                if re.search(r'\?\s+[A-Za-z0-9]', stem):
                    parts = re.split(r'\?\s+', stem, maxsplit=1)
                    q_text = parts[0].strip() + '?'
                    ans_text = parts[1].strip()
                elif re.search(r':\s+[A-Za-z0-9]', stem):
                    parts = re.split(r':\s+', stem, maxsplit=1)
                    q_text = parts[0].strip() + ':'
                    ans_text = parts[1].strip()
                elif ' risposta emotiva è ' in stem:
                    parts = stem.split(' risposta emotiva è ', 1)
                    q_text = parts[0].strip() + ' risposta emotiva è:'
                    ans_text = parts[1].strip()
                elif ' la forza dell’atteggiamento è ' in stem or " la forza dell'atteggiamento è " in stem:
                    parts = re.split(r' la forza dell[’\']atteggiamento è ', stem, maxsplit=1)
                    q_text = parts[0].strip() + " la forza dell'atteggiamento:"
                    ans_text = "è " + parts[1].strip()
                else:
                    q_text = stem
                    ans_text = stem
                
                if not ans_text:
                    ans_text = q_text
                    
                raw_questions.append({
                    "id": f"pdf_q_{len(raw_questions)+1:03d}",
                    "source_doc": "DOMANDE NEUROMARKETING copia 3.pdf",
                    "start_page": pno + 1,
                    "section": "BANCA DATI STUDOCU",
                    "type": "flashcard_qa",
                    "question": q_text,
                    "options": [{"text": ans_text, "is_hl": True, "page": pno + 1}]
                })

    print(f"Fase 2 completata (Pagine 58-76): totale {len(raw_questions)} domande.")

    # -------------------------------------------------------------
    # FASE 3: Pagine 77 - 79 (22 Domande con freccia '—>')
    # -------------------------------------------------------------
    for pno in range(76, 79):
        page = doc[pno]
        text = page.get_text()
        raw_items = re.split(r'\n(?=\d+\.\s+)', text)
        for item in raw_items:
            item_clean = clean_text(item)
            if not item_clean or not re.match(r'^\d+\.\s+', item_clean):
                continue
            item_clean = re.sub(r'^\d+\.\s*', '', item_clean)
            arrow_parts = re.split(r'\s*(?:—>|->|→)\s*', item_clean, maxsplit=1)
            if len(arrow_parts) == 2:
                q_text, ans_text = arrow_parts
                raw_questions.append({
                    "id": f"pdf_q_{len(raw_questions)+1:03d}",
                    "source_doc": "DOMANDE NEUROMARKETING copia 3.pdf",
                    "start_page": pno + 1,
                    "section": "COMPILAZIONE CON FRECCIA",
                    "type": "flashcard_qa",
                    "question": q_text.strip(),
                    "options": [{"text": ans_text.strip(), "is_hl": True, "page": pno + 1}]
                })

    print(f"Fase 3 completata (Pagine 77-79): totale {len(raw_questions)} domande grezze.")

    # -------------------------------------------------------------
    # NORMALIZZAZIONE, DEDUPLICAZIONE E AUDIT DI CONSISTENZA
    # -------------------------------------------------------------
    cleaned_db = []
    seen_map = {}
    
    for idx, q in enumerate(raw_questions):
        q_stem = clean_text(q['question'])
        if len(q_stem) < 8:
            continue
            
        opts = []
        correct_ans = None
        correct_idx = -1
        
        for opt in q['options']:
            c_text = clean_text(opt['text'])
            if c_text and len(c_text) > 0:
                opts.append(c_text)
                if opt['is_hl'] and correct_ans is None:
                    correct_ans = c_text
                    correct_idx = len(opts) - 1
                    
        # Se è flashcard_qa con una sola opzione, quella è la risposta
        if correct_ans is None and len(opts) == 1:
            correct_ans = opts[0]
            correct_idx = 0
            
        # Genera chiave normalizzata per individuare i duplicati
        norm_key = re.sub(r'[^\w\s]', '', q_stem.lower())
        norm_key = re.sub(r'\s+', ' ', norm_key)[:90].strip()
        
        is_dup = norm_key in seen_map
        dup_of = seen_map.get(norm_key)
        
        topic = classify_topic(q_stem, q.get('section', ''))
        
        item = {
            "id": f"NM_{len(cleaned_db)+1:03d}",
            "question": q_stem,
            "type": "multiple_choice" if len(opts) > 1 else "direct_qa",
            "options": opts,
            "correct_answer": correct_ans,
            "correct_index": correct_idx,
            "topic": topic,
            "section": q.get('section', 'Generale'),
            "source": f"DOMANDE NEUROMARKETING copia 3.pdf (pag. {q['start_page']})",
            "page": q['start_page'],
            "is_duplicate": is_dup,
            "duplicate_of": dup_of
        }
        
        if not is_dup:
            seen_map[norm_key] = item['id']
            
        cleaned_db.append(item)

    # Scrittura JSON
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(cleaned_db, f, indent=2, ensure_ascii=False)
        
    print(f"\n=======================================================")
    print(f"ESTRAZIONE TOTALE COMPLETATA:")
    print(f"Totale Quesiti Estratti: {len(cleaned_db)}")
    print(f"Quesiti Unici: {len(seen_map)}")
    print(f"Duplicati Rilevati: {len(cleaned_db) - len(seen_map)}")
    print(f"File salvato in: {OUTPUT_JSON}")
    print(f"=======================================================\n")
    return cleaned_db

if __name__ == "__main__":
    extract_all()
