#!/usr/bin/env python3
"""
scrape_daypo.py
Script per estrarre domande autentiche da test universitari su Daypo.
Estrae domanda, tutte le opzioni e la risposta corretta certificata dalla piattaforma.
"""

import sys
import os
import re
import json
import requests
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
import unicodedata

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Accept-Language': 'it-IT,it;q=0.9,en-US;q=0.8,en;q=0.7'
}

def clean_text(text):
    if not text:
        return ""
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'[\r\t]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def scrape_daypo_test(url_or_slug):
    """
    Estrae le domande da un test Daypo partendo da URL o slug (es. 'neuromarketing.html')
    """
    if not url_or_slug.startswith('http'):
        url = f"https://www.daypo.com/{url_or_slug.lstrip('/')}"
    else:
        url = url_or_slug

    print(f"Scaricamento pagina: {url}...")
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        if r.status_code != 200:
            print(f"Errore HTTP {r.status_code}")
            return []
    except Exception as e:
        print(f"Errore connessione: {e}")
        return []

    # Cerca l'ID numerico del test nel codice HTML
    m = re.search(r'ntest\s*=\s*(\d+)', r.text)
    if not m:
        m = re.search(r'[\'\"\,](\d{5,8})[\'\"\,]', r.text)
    if not m:
        print("ID del test Daypo non trovato nella pagina.")
        return []

    test_id = m.group(1)
    print(f"Trovato Test ID: {test_id}. Richiesta dati XML a load.php...")

    # Chiamata all'endpoint dati
    load_url = "https://www.daypo.com/asps/load.php"
    post_headers = {
        'User-Agent': HEADERS['User-Agent'],
        'Referer': url,
        'Content-Type': 'application/x-www-form-urlencoded'
    }
    
    try:
        resp = requests.post(load_url, data={'tes': test_id}, headers=post_headers, timeout=12)
        if resp.status_code != 200 or not resp.text.startswith('<test'):
            print(f"Risposta load.php non valida o vuota (status {resp.status_code})")
            return []
    except Exception as e:
        print(f"Errore recupero XML: {e}")
        return []

    try:
        root = ET.fromstring(resp.text)
    except Exception as e:
        print(f"Errore parsing XML: {e}")
        return []

    test_title = ""
    t_elem = root.find('.//p/t')
    if t_elem is not None and t_elem.text:
        test_title = t_elem.text.strip()

    extracted = []
    
    for c_elem in root.findall('.//c'):
        p = c_elem.find('p')
        r = c_elem.find('r')
        c = c_elem.find('c')
        h = c_elem.find('h')
        
        if p is None or r is None or not p.text:
            continue
            
        q_text = clean_text(p.text)
        options = [clean_text(o.text) for o in r.findall('o') if o.text]
        if not options:
            continue
            
        c_code = c.text if c is not None and c.text else ""
        explanation = clean_text(h.text) if h is not None and h.text else None
        
        correct_ans = None
        correct_idx = -1
        
        # Nel formato Daypo, la stringa c_code contiene cifre per ogni opzione: '2' = corretta, '1' = errata
        if len(c_code) == len(options):
            for idx, char in enumerate(c_code):
                if char == '2':
                    correct_ans = options[idx]
                    correct_idx = idx
                    break
        elif len(options) == 1:
            correct_ans = options[0]
            correct_idx = 0
        elif explanation and any(opt in explanation for opt in options):
            for idx, opt in enumerate(options):
                if opt in explanation:
                    correct_ans = opt
                    correct_idx = idx
                    break

        item = {
            "id": f"daypo_{test_id}_{len(extracted)+1:02d}",
            "question": q_text,
            "type": "multiple_choice" if len(options) > 1 else "direct_qa",
            "options": options,
            "correct_answer": correct_ans,
            "correct_index": correct_idx,
            "explanation": explanation,
            "topic": "Neuromarketing Generale e Psicologia della Comunicazione",
            "source": f"Daypo: {test_title or url_or_slug} ({url})",
            "source_url": url,
            "verified": correct_ans is not None
        }
        extracted.append(item)

    print(f"Estratte {len(extracted)} domande da {url} (di cui {sum(1 for x in extracted if x['verified'])} con risposta verificata).")
    return extracted

def main():
    test_urls = [
        "https://www.daypo.com/neuromarketing.html",
        "https://www.daypo.com/neuromarketing-1.html",
        "https://www.daypo.com/psicologia-della-comunicazione-prpic.html",
        "https://www.daypo.com/psicologia-della-comunicazione.html"
    ]
    
    if len(sys.argv) > 1:
        test_urls = sys.argv[1:]
        
    all_scraped = []
    for u in test_urls:
        res = scrape_daypo_test(u)
        all_scraped.extend(res)
        
    out_path = "/Users/lucabagini/Uni/Dede/data/questions_daypo.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(all_scraped, f, indent=2, ensure_ascii=False)
        
    print(f"\nSalvati {len(all_scraped)} quesiti da Daypo in {out_path}")

if __name__ == "__main__":
    main()
