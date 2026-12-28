#!/usr/bin/env python3
"""
scrape_quizlet.py
Script basato su Playwright per estrarre domande e risposte convalidate da set Quizlet
(ad esempio i set 'DOMANDE NEUROMARKETING IULM' preparati dagli studenti).
Supporta esecuzione headless o con finestra (per superare eventuali controlli Cloudflare).
"""

import sys
import os
import re
import json
import time
from playwright.sync_api import sync_playwright
import unicodedata

def clean_text(text):
    if not text:
        return ""
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'[\r\t]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def scrape_quizlet_set(url, headless=True):
    print(f"\n[Quizlet Scraper] Apertura URL: {url} (headless={headless})...")
    
    with sync_playwright() as p:
        # Avvio browser con argomenti realistici per massimizzare la compatibilità
        args = [
            '--disable-blink-features=AutomationControlled',
            '--no-sandbox'
        ]
        browser = p.chromium.launch(headless=headless, args=args)
        context = browser.new_context(
            user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
            locale='it-IT'
        )
        page = context.new_page()
        
        try:
            page.goto(url, wait_until='domcontentloaded', timeout=30000)
            page.wait_for_timeout(3000)
        except Exception as e:
            print(f"Errore navigazione: {e}")
            browser.close()
            return []

        # Se c'è un controllo Turnstile/Cloudflare
        if "Just a moment..." in page.title() or "Verifica" in page.title():
            print("Rilevato controllo di verifica Cloudflare...")
            if headless:
                print("Tentativo di attesa automatica 6 secondi...")
                page.wait_for_timeout(6000)
            else:
                print("Finestra aperta: completa la verifica nel browser se richiesto (attesa fino a 20s)...")
                for _ in range(10):
                    page.wait_for_timeout(2000)
                    if "Just a moment..." not in page.title():
                        break

        # Prova ad estrarre da window.__NEXT_DATA__
        questions = []
        try:
            next_data = page.evaluate('() => window.__NEXT_DATA__')
            if next_data and 'props' in next_data:
                # Naviga l'albero dei dati Quizlet
                terms = []
                page_props = next_data.get('props', {}).get('pageProps', {})
                # Cerca termini
                def search_terms(obj):
                    if isinstance(obj, dict):
                        if 'term' in obj and 'definition' in obj:
                            terms.append((obj['term'], obj['definition']))
                        elif 'word' in obj and 'definition' in obj:
                            terms.append((obj['word'], obj['definition']))
                        for v in obj.values():
                            search_terms(v)
                    elif isinstance(obj, list):
                        for item in obj:
                            search_terms(item)
                search_terms(page_props)
                
                if terms:
                    print(f"Trovati {len(terms)} termini via __NEXT_DATA__!")
                    for idx, (term, defn) in enumerate(terms):
                        t_clean = clean_text(term)
                        d_clean = clean_text(defn)
                        if t_clean and d_clean:
                            questions.append({
                                "id": f"quizlet_{idx+1:03d}",
                                "question": t_clean,
                                "type": "flashcard_qa",
                                "options": [d_clean],
                                "correct_answer": d_clean,
                                "correct_index": 0,
                                "source": f"Quizlet Set: {page.title()} ({url})",
                                "source_url": url,
                                "topic": "Neuromarketing IULM Flashcards"
                            })
        except Exception as e:
            print(f"Estrazione NEXT_DATA non riuscita: {e}")

        # Se non trovati via JSON, estrai dagli elementi HTML del DOM
        if not questions:
            print("Estrazione da elementi DOM Quizlet (.SetPageTerm)...")
            term_elements = page.query_selector_all('[aria-label="Term"], .SetPageTerm-wordText, .TermText')
            def_elements = page.query_selector_all('[aria-label="Definition"], .SetPageTerm-definitionText')
            
            if term_elements and def_elements and len(term_elements) == len(def_elements):
                for idx, (t_el, d_el) in enumerate(zip(term_elements, def_elements)):
                    t_text = clean_text(t_el.inner_text())
                    d_text = clean_text(d_el.inner_text())
                    if t_text and d_text:
                        questions.append({
                            "id": f"quizlet_dom_{idx+1:03d}",
                            "question": t_text,
                            "type": "flashcard_qa",
                            "options": [d_text],
                            "correct_answer": d_text,
                            "correct_index": 0,
                            "source": f"Quizlet: {page.title()}",
                            "source_url": url,
                            "topic": "Neuromarketing IULM"
                        })

        print(f"Estratti {len(questions)} elementi da Quizlet.")
        browser.close()
        return questions

def main():
    target_url = "https://quizlet.com/it/763425286/domande-neuromarketing-iulm-2022-2023-flash-cards/"
    headless = True
    
    if len(sys.argv) > 1:
        target_url = sys.argv[1]
    if "--headful" in sys.argv:
        headless = False

    res = scrape_quizlet_set(target_url, headless=headless)
    out_file = "/Users/lucabagini/Uni/Dede/data/questions_quizlet.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print(f"Risultato salvato in {out_file} ({len(res)} domande).")

if __name__ == "__main__":
    main()
