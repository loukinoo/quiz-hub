#!/usr/bin/env python3
"""
web_search_downloader.py
Crawler e motore di ricerca per individuare sul web documenti, dispense e test d'esame
reali per l'insegnamento di Neuromarketing (IULM / Vincenzo Russo), scaricarli
nella cartella locale data/downloads/ e renderli disponibili per l'estrazione.
"""

import sys
import os
import re
import json
import urllib.parse
import requests
from bs4 import BeautifulSoup

DOWNLOAD_DIR = "/Users/lucabagini/Uni/Dede/data/downloads"
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
}

SEARCH_QUERIES = [
    'filetype:pdf "neuromarketing" "vincenzo russo" domande',
    'filetype:pdf "comunicare il vino" "neuromarketing" test',
    'filetype:pdf "psicologia dei consumi" "iulm" domande esame',
    'filetype:pdf "domande neuromarketing" iulm'
]

def search_ddg_pdfs(query):
    print(f"[Crawler] Ricerca documenti per: '{query}'...")
    url = 'https://lite.duckduckgo.com/lite/'
    try:
        r = requests.post(url, data={'q': query}, headers=HEADERS, timeout=12)
        if r.status_code != 200:
            return []
        soup = BeautifulSoup(r.text, 'html.parser')
        results = []
        for a in soup.find_all('a', class_='result-link'):
            href = a['href']
            title = a.get_text(strip=True)
            if href.endswith('.pdf') or 'pdf' in href.lower():
                results.append((title, href))
        return results
    except Exception as e:
        print(f"Errore ricerca: {e}")
        return []

def download_file(url, filename=None):
    if not filename:
        filename = url.split('/')[-1].split('?')[0]
        if not filename.endswith('.pdf'):
            filename += ".pdf"
            
    # Pulizia nome file
    safe_name = re.sub(r'[^\w\-_\.]', '_', filename)
    target_path = os.path.join(DOWNLOAD_DIR, safe_name)
    
    print(f"[Download] Scaricamento da {url} -> {target_path}...")
    try:
        r = requests.get(url, headers=HEADERS, stream=True, timeout=15)
        if r.status_code == 200:
            with open(target_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
            print(f"[OK] Scaricato con successo ({os.path.getsize(target_path)} bytes).")
            return target_path
        else:
            print(f"[SKIP] Status HTTP {r.status_code}")
            return None
    except Exception as e:
        print(f"[Errore Download] {e}")
        return None

def main():
    queries = SEARCH_QUERIES
    if len(sys.argv) > 1:
        queries = [" ".join(sys.argv[1:])]
        
    found_candidates = {}
    for q in queries:
        items = search_ddg_pdfs(q)
        for title, link in items:
            found_candidates[link] = title
            
    print(f"\nTrovati {len(found_candidates)} documenti candidati sul web:")
    downloaded_files = []
    for link, title in list(found_candidates.items())[:5]:
        print(f" - {title}: {link}")
        f_path = download_file(link)
        if f_path:
            downloaded_files.append(f_path)
            
    print(f"\nOperazione completata. {len(downloaded_files)} file scaricati in {DOWNLOAD_DIR}")

if __name__ == "__main__":
    main()
