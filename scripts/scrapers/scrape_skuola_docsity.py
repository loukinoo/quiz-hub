#!/usr/bin/env python3
"""
scrape_skuola_docsity.py
Script per estrarre e parsare domande autentiche da dispense ed estratti d'esame
pubblicati su Skuola.net relativi all'esame di Neuromarketing in IULM (Prof. Vincenzo Russo).
"""

import sys
import os
import re
import json
import requests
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

def scrape_skuola_iulm(url="https://www.skuola.net/universita/esercitazioni/domande-esame-neuromarketing"):
    print(f"Scaricamento materiale Skuola.net IULM da {url}...")
    try:
        r = requests.get(url, headers=HEADERS, timeout=12)
        if r.status_code != 200:
            print(f"Errore HTTP {r.status_code}")
            return []
    except Exception as e:
        print(f"Errore connessione: {e}")
        return []

    soup = BeautifulSoup(r.text, 'html.parser')
    
    # Cerca il JSON-LD schema che include l'articleBody integrale
    article_body = ""
    for s in soup.find_all('script', type='application/ld+json'):
        try:
            data = json.loads(s.string)
            if isinstance(data, dict) and '@graph' in data:
                for item in data['@graph']:
                    if 'articleBody' in item:
                        article_body = item['articleBody']
                        break
            elif isinstance(data, dict) and 'articleBody' in data:
                article_body = data['articleBody']
                break
        except Exception:
            continue

    if not article_body:
        print("articleBody non trovato nello schema JSON-LD, estrazione dal DOM...")
        preview_elem = soup.find(class_='materiale-estratto-preview') or soup.find('article')
        if preview_elem:
            article_body = preview_elem.get_text()

    if not article_body:
        print("Nessun contenuto testuale estratto.")
        return []

    print(f"Estratto corpo articolo: {len(article_body)} caratteri.")
    
    # Dividiamo il testo in blocchi di domande e opzioni
    paragraphs = [p.strip() for p in article_body.split('\n\n') if p.strip()]
    
    extracted_questions = []
    i = 0
    while i < len(paragraphs):
        p = paragraphs[i]
        # Se è una domanda (termina con ? o : o inizia con certe parole)
        if p.endswith('?') or p.endswith(':') or p.startswith('Secondo ') or p.startswith('Nel ') or p.startswith('La ') or p.startswith('L’'):
            q_text = clean_text(p)
            # Il paragrafo successivo contiene le opzioni (separate da \n)
            options = []
            if i + 1 < len(paragraphs):
                nxt = paragraphs[i+1]
                # Se il blocco successivo è un elenco di opzioni
                opts_raw = [clean_text(opt) for opt in nxt.split('\n') if clean_text(opt)]
                # Se non ha terminazione di domanda
                if not (nxt.endswith('?') or (len(opts_raw) == 1 and opts_raw[0].endswith(':'))):
                    options = opts_raw
                    i += 1
            
            if len(options) >= 2:
                extracted_questions.append({
                    "id": f"skuola_iulm_{len(extracted_questions)+1:03d}",
                    "question": q_text,
                    "type": "multiple_choice",
                    "options": options,
                    "correct_answer": None, # Da convalidare/incrociare con il database d'esame
                    "source": "Skuola.net: Domande esame Neuromarketing IULM (Prof. Vincenzo Russo)",
                    "source_url": url,
                    "topic": "Neuromarketing IULM"
                })
        i += 1

    print(f"Estratte {len(extracted_questions)} domande da Skuola.net IULM.")
    return extracted_questions

def main():
    res = scrape_skuola_iulm()
    out_path = "/Users/lucabagini/Uni/Dede/data/questions_skuola.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print(f"Salvate {len(res)} domande in {out_path}")

if __name__ == "__main__":
    main()
