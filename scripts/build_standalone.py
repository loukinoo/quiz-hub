#!/usr/bin/env python3
"""
build_standalone.py
Compila l'intera piattaforma (HTML + CSS + Database 935 quesiti + Logica JS)
in un UNICO file HTML autonomo: 'IULM_Neuromarketing_Quiz.html'.

Vantaggi per la studentessa:
- Funziona su QUALSIASI dispositivo (Mac, Windows, iPad, iPhone, Android)
- Nessun requisito software: NON serve Python, Node.js o server locali
- Doppio clic e si apre direttamente nel browser (Safari, Chrome, Edge, Firefox)
- Funziona anche al 100% offline (senza connessione internet)
"""

import os
import zipfile

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "app")
OUTPUT_HTML = os.path.join(BASE_DIR, "IULM_Neuromarketing_Quiz.html")
OUTPUT_ZIP = os.path.join(BASE_DIR, "IULM_Neuromarketing_Quiz.zip")

def build():
    print("Compilazione versione standalone all-in-one...")
    
    with open(os.path.join(APP_DIR, "index.html"), "r", encoding="utf-8") as f:
        html = f.read()
    with open(os.path.join(APP_DIR, "styles.css"), "r", encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(APP_DIR, "questions.js"), "r", encoding="utf-8") as f:
        qjs = f.read()
    with open(os.path.join(APP_DIR, "app.js"), "r", encoding="utf-8") as f:
        appjs = f.read()

    # Incorpora CSS
    html = html.replace('<link rel="stylesheet" href="styles.css">', f'<style>\n{css}\n</style>')

    # Incorpora Script e Database
    scripts_block = f'<script>\n{qjs}\n</script>\n<script>\n{appjs}\n</script>'
    html = html.replace('<script src="questions.js"></script>', '')
    html = html.replace('<script src="app.js"></script>', scripts_block)

    # Scrivi file HTML
    with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
        f.write(html)
        
    print(f"Creato file autonomo: {OUTPUT_HTML} ({len(html)} bytes)")

    # Crea anche pacchetto ZIP pronto all'invio
    with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(OUTPUT_HTML, arcname="IULM_Neuromarketing_Quiz.html")
        
    print(f"Creato archivio compresso: {OUTPUT_ZIP} ({os.path.getsize(OUTPUT_ZIP)} bytes)")
    print("Tutto pronto! Puoi inviare il file HTML o lo ZIP via WhatsApp, Telegram, AirDrop o Mail.")

if __name__ == "__main__":
    build()
