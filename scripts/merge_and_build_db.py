#!/usr/bin/env python3
"""
merge_and_build_db.py
Costruisce il database consolidato delle domande di Neuromarketing:
- Esclude categoricamente qualsiasi contenuto in lingua non italiana (es. spagnolo).
- Deduplica le domande di Skuola.net identificandole correttamente come copie del PDF originale.
- Integra il catalogo di Revisione Critica delle Risposte (identificando errori degli studenti,
  contraddizioni interne tra pagine e ambiguità teoriche con relative note esplicative).
- Genera data/questions_db.json e app/questions.js per la Web App.
"""

import os
import json
import re
import unicodedata

DATA_DIR = "/Users/lucabagini/Uni/Dede/data"
PDF_DATA_PATH = os.path.join(DATA_DIR, "questions_pdf.json")
DAYPO_DATA_PATH = os.path.join(DATA_DIR, "questions_daypo.json")
SKUOLA_DATA_PATH = os.path.join(DATA_DIR, "questions_skuola.json")

FINAL_DB_PATH = os.path.join(DATA_DIR, "questions_db.json")
APP_JS_PATH = "/Users/lucabagini/Uni/Dede/app/questions.js"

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
        "marcatori somatici", "pet", "risonanza magnetica"
    ]),
    ("Euristiche, Bias e Processi Decisionali", [
        "euristica", "euristiche", "effetto dote", "framing", "ancoraggio", "disponibilità",
        "rappresentatività", "dissonanza cognitiva", "razionalità limitata", "decision making",
        "paradosso della troppa scelta", "optimistic bias", "pattern f", "locus of control",
        "reattanza", "s-o-r", "simon", "presa di decisione", "processo decisionale",
        "information overload", "giudizio sociale"
    ]),
    ("Percezione, Sensi e Psicofisica", [
        "weber", "fechner", "soglia differenziale", "soglia assoluta", "gestalt",
        "sensazione", "percezione", "sinestesia", "stroop", "trasduzione",
        "esterocettive", "enterocettive", "propriocettive", "assuefazione", "chiusura",
        "olfatto", "odore", "sensi"
    ]),
    ("Memoria, Apprendimento e Condizionamento", [
        "condizionamento", "pavlov", "skinner", "operante", "bandura", "apprendimento",
        "shaping", "modellaggio", "rinforzo", "memoria sensoriale", "breve termine",
        "lungo termine", "chunking", "network associativo", "priming", "interferenza retroattiva",
        "primacy", "recency", "lapses", "slips", "mistakes", "memoria semantica", "episodica",
        "vicario", "modeling"
    ]),
    ("Emozioni, Motivazione e Risposte Fisiologiche", [
        "ekman", "damasio", "ledoux", "le doux", "cannon", "arousal", "plutchik", "valenza",
        "maslow", "mcclelland", "pulsione", "yerkes", "bisogni", "emozioni primarie",
        "emozioni secondarie", "dopamina", "ossitocina", "piacevolezza e attivazione",
        "sentimento", "paura"
    ]),
    ("Atteggiamenti, Persuasione e Comunicazione", [
        "katz", "atteggiamento", "atteggiamenti", "elm", "petty", "cacioppo", "yale",
        "mcguire", "azione ragionata", "comportamento pianificato", "teoria ipodermica",
        "proiettile magico", "agenda setting", "coltivazione", "fear arousing", "kapferer",
        "storytelling", "advergaming", "sleeper", "credibilità della fonte", "disinibizione",
        "fishbein", "likert", "guttman", "osgood", "buzz"
    ]),
    ("Identità, Valori, Cultura e Sociologia dei Consumi", [
        "hofstede", "vals", "mitchell", "solomon", "rokeach", "balmer", "greyser",
        "goffman", "brand equity", "brand identity", "brand personality", "corporate identity",
        "organizational identity", "self-awareness", "self-completion", "socializzazione al consumo",
        "cinese", "collettivismo", "individualismo", "power distance", "trickle down", "gas",
        "bambini", "food neophobia", "identità sociale", "tajfel", "slow food", "dichter",
        "freud", "meccanismi di difesa", "horney", "dittmar"
    ])
]

# Catalogo delle Discrepanze e Revisioni Critiche Accademiche
DISCREPANCIES_CATALOG = [
    {
        "id_pattern": r"valenza.*emozione",
        "title": "Valenza vs Arousal (Errore appunti 'SEC NIC')",
        "marked_answer": "Il grado di attivazione psicofisica provocato dall’emozione",
        "expert_answer": "ll grado di piacevolezza della sensazione provata",
        "severity": "ERRORE_NEL_PDF",
        "explanation": "A pag. 23 la studentessa ha annotato 'SEC NIC QUESTA' sull'opzione di attivazione psicofisica. Tuttavia, in neuroscienze affettive e psicologia (modello bipolare di Russell), l'attivazione psicofisica è la definizione di AROUSAL. La VALENZA indica invece la qualità o dimensione edonica (positiva/negativa), ovvero il grado di piacevolezza della sensazione provata (come confermato a pag. 76 al n. 236: 'la qualità di un’esperienza emotiva')."
    },
    {
        "id_pattern": r"teoria della coltivazione",
        "title": "Teoria della Coltivazione di Gerbner (Contraddizione tra pagine)",
        "marked_answer": "è la teoria più autorevole sulla persuasione (pag. 62)",
        "expert_answer": "Ha ricevuto molte critiche e presenta dei limiti (pag. 32)",
        "severity": "CONTRADDIZIONE_INTERNA",
        "explanation": "Netta contraddizione tra due pagine del PDF: a pag. 32 l'opzione evidenziata è 'Ha ricevuto molte critiche e presenta dei limiti', mentre a pag. 62 un appunto recita 'è la teoria più autorevole sulla persuasione'. La teoria della coltivazione (George Gerbner) studia gli effetti a lungo termine dell'esposizione TV sulla percezione della realtà sociale, non è una teoria della persuasione e ha ricevuto ampie critiche per il determinismo e la passività attribuita al pubblico. La risposta corretta d'esame è quella di pag. 32."
    },
    {
        "id_pattern": r"cannon.*emozion",
        "title": "Teoria Centrale delle Emozioni di Cannon (Ippocampo vs Ipotalamo)",
        "marked_answer": "stimolazione dell ippocampo (pag. 66)",
        "expert_answer": "Nuclei dell’ipotalamo / talamo (pag. 7)",
        "severity": "CONTRADDIZIONE_INTERNA",
        "explanation": "A pag. 7 è evidenziata correttamente la stimolazione dei 'Nuclei dell'ipotalamo' (struttura sottocorticale centrale nella teoria di Cannon-Bard). A pag. 66 compare invece la dicitura errata 'ippocampo'. L'ippocampo è deputato al consolidamento della memoria dichiarativa/spaziale, non alla risposta emotiva primaria ipotizzata da Cannon."
    },
    {
        "id_pattern": r"elm.*periferica",
        "title": "Modello ELM (Petty & Cacioppo) - Resistenza della Via Periferica",
        "marked_answer": "meno duraturo e meno soggetto a confutazioni (?)",
        "expert_answer": "Meno duraturo e PIÙ soggetto a confutazioni / cambiamento",
        "severity": "ERRORE_NEL_PDF",
        "explanation": "A pag. 66 lo studente ha aggiunto un punto di domanda '(?)'. Nel modello della probabilità di elaborazione (ELM), gli atteggiamenti formati tramite via periferica sono superficiali e deboli: sono quindi meno duraturi e PIÙ facilmente soggetti a confutazioni e contrattacchi rispetto alla via centrale."
    },
    {
        "id_pattern": r"gerarchi.*effetti.*componenti attitudinali",
        "title": "Gerarchia degli Effetti (Coinvolgimento vs Scelte)",
        "marked_answer": "delle scelte che l’individuo compie (freccia pag. 20)",
        "expert_answer": "Del coinvolgimento verso un prodotto (evidenziato pag. 5)",
        "severity": "CONTRADDIZIONE_INTERNA",
        "explanation": "A pag. 20 una freccia manoscritta indica 'delle scelte che l'individuo compie'. Tuttavia, nel manuale di Vincenzo Russo e nella letteratura sul comportamento del consumatore (Ray, Solomon), la sequenza della gerarchia degli effetti (standard, a basso coinvolgimento, esperienziale) varia rigorosamente in base al livello di coinvolgimento (involvement) verso il prodotto."
    },
    {
        "id_pattern": r"affidabilità della marca",
        "title": "Affidabilità della Marca (CSR vs Reputazione/Sicurezza)",
        "marked_answer": "Dipende dalle politiche di corporate social responsability CSR (sottolineato pag. 16)",
        "expert_answer": "Considera la reputazione dell’azienda come indice di sicurezza (o da verificare con docente)",
        "severity": "AMBIGUITA_DOCENTE",
        "explanation": "Nel PDF a pag. 16 è sottolineata la CSR, ma nella teoria del brand equity e della psicologia dei consumi l'affidabilità (brand reliability) è la percezione di sicurezza e credibilità fondata sulla reputazione storica della marca. Si consiglia di prestare particolare attenzione e confrontarla con le slide del docente."
    },
    {
        "id_pattern": r"bambini verso il denaro",
        "title": "Atteggiamento dei Bambini verso il Denaro (Dubbio studente '????')",
        "marked_answer": "Al contesto familiare, al processo di socializzazione e allo sviluppo individuale",
        "expert_answer": "Al contesto familiare, al processo di socializzazione e allo sviluppo individuale",
        "severity": "RISOLUZIONE_NOTE",
        "explanation": "A pag. 6 la studentessa aveva annotato '????' accanto alla domanda. La risposta evidenziata a pag. 6 ('Al contesto familiare, al processo di socializzazione e allo sviluppo individuale') è tuttavia confermata come corretta e canonica al n. 211 di pag. 72."
    },
    {
        "id_pattern": r"bellasera.*errore",
        "title": "Sito Vitivinicolo Bellasera - Errore di Progettazione",
        "marked_answer": "La posizione e la dimensione del link in home page per l’acquisto on-line 'buy'",
        "expert_answer": "La posizione e la dimensione del link in home page per l’acquisto on-line 'buy'",
        "severity": "CONFERMA_MONOGRAFICO",
        "explanation": "Nel libro 'Comunicare il vino' e negli esperimenti di neuromarketing con eye-tracker citati da Russo, l'errore cardine emerso sul sito Bellasera è il link 'Buy' poco visibile, piccolo e mal posizionato in homepage, che impediva ai consumatori di finalizzare l'acquisto."
    }
]

# Catalogo delle risposte verificate ed integrate accademicamente
EXPERT_VERIFICATIONS = [
    # 1. NM_049: Razionalità limitata (Herbert Simon)
    {
        "pattern": r"principio della razionalità limitata",
        "verified_answer": "Prevede che il soggetto attui strategie di semplificazione per trovare soluzioni soddisfacenti",
        "rationale": "Herbert Simon ha formulato il principio della razionalità limitata (bounded rationality) in netta opposizione al modello neoclassico dell'Homo Oeconomicus: gravato da limiti computazionali e temporali, il consumatore non massimizza l'utilità attesa ma adotta euristiche per pervenire a decisioni 'soddisfacenti' (satisficing), come confermato anche in NM_206.",
        "source": "Herbert Simon / Prof. Russo: Neuromarketing, comunicazione e comportamenti di consumo (Cap. 7)",
        "is_critical": True
    },
    # 2. NM_088: Obiettivo pubblicità
    {
        "pattern": r"primi obiettivi dei messaggi pubblicitari è rendere disponibili le informazioni",
        "clean_question": "Uno dei primi obiettivi dei messaggi pubblicitari è rendere disponibili le informazioni e:",
        "verified_answer": "Determinare un cambiamento cognitivo",
        "rationale": "Nei modelli gerarchici di influenza pubblicitaria (formula AIDA, DAGMAR, modello di McGuire), il primo stadio di efficacia riguarda l'elaborazione cognitiva (consapevolezza, attenzione e cambiamento cognitivo). Nessuna campagna punta a un cambiamento di comportamento 'provvisorio'.",
        "source": "Prof. Vincenzo Russo: Psicologia della Comunicazione e dei Consumi (Modelli di persuasione)",
        "is_critical": True
    },
    # 3. NM_108: Razionalità limitata vs NM_198
    {
        "pattern": r"teoria della razionalità limitata descrive",
        "clean_question": "La teoria della razionalità limitata descrive:",
        "verified_answer": "la nostra limitata capacità di raccogliere ed elaborare informazioni di fronte ad una decisione",
        "rationale": "Come confermato in NM_198 e nella formulazione di Simon, la teoria descrive i vincoli strutturali del sistema cognitivo umano nella raccolta ed elaborazione delle informazioni, non il mero catalogo degli errori decisionali. L'indicazione a pag. 20 con '!' era un appunto errato dello studente.",
        "source": "Herbert Simon (1957) / Russo: Neuromarketing (Cap. 7)",
        "is_critical": True
    },
    # 4. NM_113: Gerarchia degli effetti vs NM_028
    {
        "pattern": r"gerarchie di effetti tra le componenti attitudinali",
        "clean_question": "Le gerarchie di effetti tra le componenti attitudinali e i comportamenti di consumo sono diversi a seconda:",
        "verified_answer": "Del coinvolgimento verso un prodotto",
        "options_supplement": [
            "Del coinvolgimento verso un prodotto",
            "Delle scelte che l’individuo compie",
            "Delle singole necessità d’acquisto"
        ],
        "rationale": "Nelle teorie dell'atteggiamento (Ray 1973, Solomon), la gerarchia degli effetti (standard ad alto coinvolgimento, a basso coinvolgimento ed esperienziale) varia rigorosamente in funzione dell'involvement verso il prodotto. La freccia a pag. 20 su 'delle scelte' era un errore dell'appunto.",
        "source": "Prof. Vincenzo Russo: Neuromarketing (Cap. 5)",
        "is_critical": True
    },
    # 5. NM_118: LeDoux (via rapida subcorticale vs NM_033)
    {
        "pattern": r"teoria delle due vie di le doux uno stimolo che richiede un’immediata reazione",
        "clean_question": "Secondo la teoria delle due vie di Le Doux uno stimolo che richiede un’immediata reazione emotivo-comportamentale, attiva inizialmente:",
        "verified_answer": "solo il circuito subcorticale",
        "rationale": "Come confermato in NM_033, nella teoria delle due vie di Joseph LeDoux (The Emotional Brain), la 'via bassa' o rapida (talamo -> amigdala) attiva esclusivamente le strutture subcorticali per consentire una reazione difensiva immediata di sopravvivenza, bypassando del tutto la corteccia prefrontale.",
        "source": "Joseph LeDoux / Russo: Neuromarketing (Cap. 3 - Emozioni)",
        "is_critical": True
    },
    # 6. NM_123: Fear arousing appeals vs NM_097 & NM_246
    {
        "pattern": r"perch[eè] i fear arousing appeal siano efficaci è importante",
        "clean_question": "Perché i fear arousing appeal siano efficaci è importante:",
        "verified_answer": "evitare che si attivino meccanismi di difese nel fruitore",
        "rationale": "Come confermato in NM_097 e NM_246 (e nelle teorie di Janis e Witte - EPPM), stimolare una paura eccessiva genera rigetto, evitamento difensivo e rifiuto del messaggio. L'efficacia della comunicazione persuasiva richiede un livello moderato e l'assenza di barriere difensive, accompagnata da rassicurazioni ad alta efficacia (self-efficacy).",
        "source": "Janis & Feshbach / Witte / Russo: Neuromarketing (Cap. 8)",
        "is_critical": True
    },
    # 7. NM_136: Valenza di un'emozione (errore SEC NIC)
    {
        "pattern": r"valenza.*emozione",
        "clean_question": "Cosa si intende con il termine “valenza” di un’emozione?",
        "options_supplement": [
            "ll grado di piacevolezza della sensazione provata",
            "Il grado di attivazione psicofisica provocato dall’emozione",
            "Una modalità di classificazione delle diverse emozioni"
        ],
        "verified_answer": "ll grado di piacevolezza della sensazione provata",
        "rationale": "Nel modello circomplesso delle emozioni di Russell, l'attivazione psicofisica definisce l'Arousal. La Valenza misura invece la qualità o polarità edonica dell'esperienza (piacevole vs spiacevole, positivo vs negativo). L'annotazione manoscritta 'SEC NIC QUESTA' a pag. 23 era un errore dell'appunto dello studente.",
        "source": "Russell (1980) / Russo: Neuromarketing (Cap. 3)",
        "is_critical": True
    },
    # 8. NM_180: Sensazione vs Percezione
    {
        "pattern": r"cosa è la sensazione\?",
        "clean_question": "Cosa è la sensazione?",
        "options_supplement": [
            "La fase iniziale dell’elaborazione dell’informazione che giunge ai nostri sensi (risposta immediata degli organi sensoriali)",
            "Il processo di selezione, organizzazione e interpretazione degli stimoli",
            "Il recupero delle tracce mnestiche immagazzinate a lungo termine"
        ],
        "verified_answer": "La fase iniziale dell’elaborazione dell’informazione che giunge ai nostri sensi (risposta immediata degli organi sensoriali)",
        "rationale": "'Il processo di selezione, organizzazione e interpretazione degli stimoli' è la definizione canonica di Percezione (come confermato in NM_181). La sensazione è invece la risposta immediata e grezza dei recettori sensoriali a uno stimolo di base (come indicato in NM_075 e NM_178).",
        "source": "Prof. Vincenzo Russo: Neuromarketing (Cap. 2 - Sensazione e Percezione)",
        "is_critical": True
    },
    # 9. NM_210: Ruolo dell'atteggiamento vs NM_091
    {
        "pattern": r"ruolo importante dell’atteggiamento è quello di",
        "clean_question": "Un ruolo importante dell’atteggiamento è quello di:",
        "verified_answer": "Predittore del comportamento dell’individuo",
        "rationale": "Come confermato in NM_091 e nei modelli di Fishbein & Ajzen (Theory of Reasoned Action), l'atteggiamento ha un ruolo centrale nella psicologia dei consumi proprio perché funge da predittore del comportamento e delle intenzioni future del consumatore, non da mero indicatore delle scelte già compiute.",
        "source": "Fishbein & Ajzen / Russo: Neuromarketing (Cap. 5)",
        "is_critical": True
    },
    # 10. NM_240: Fidelizzazione e Customer Satisfaction
    {
        "pattern": r"una conseguente fidelizzazione.*riferisce al concetto di",
        "clean_question": "“una conseguente fidelizzazione”. Tale definizione si riferisce al concetto di:",
        "options_supplement": [
            "customer satisfaction",
            "corporate image",
            "storytelling"
        ],
        "verified_answer": "customer satisfaction",
        "rationale": "Nel Capitolo 12 del manuale di Russo ('Soddisfazione del consumatore e fedeltà alla marca'), la customer satisfaction è definita come la valutazione post-consumo che confronta aspettative ed esperienza d'uso, costituendo il presupposto diretto che porta alla loyalty e alla conseguente fidelizzazione del cliente.",
        "source": "Prof. Vincenzo Russo: Neuromarketing (Cap. 12 - Customer Satisfaction e Fedeltà)",
        "is_critical": True
    },
    # 11. NM_253: Memoria Semantica (tassonomia di Tulving)
    {
        "pattern": r"la memoria semantica:",
        "clean_question": "La memoria semantica:",
        "verified_answer": "Contiene al suo interno tutte le conoscenze di base matematiche, linguistiche, ecc.",
        "rationale": "Secondo il modello tassonomico di Endel Tulving, la memoria a lungo termine si suddivide in dichiarativa/esplicita (che include la memoria episodica e semantica) e non dichiarativa/implicita (memoria procedurale). Affermare che la memoria semantica faccia parte di quella procedurale è un grave errore tassonomico. La memoria semantica custodisce il bagaglio nozionistico, concettuale e linguistico disancorato dal contesto autobiografico.",
        "source": "Endel Tulving / Russo: Neuromarketing (Cap. 4 - Memoria e Apprendimento)",
        "is_critical": True
    },
    # 12. NM_302: Berg e Gagliardi (Falsificazione dell'identità)
    {
        "pattern": r"falsificazione dell['’]identità.*berg e gagliardi",
        "clean_question": "Con l'espressione \"Falsificazione dell'identità\", Berg e Gagliardi intendono:",
        "options_supplement": [
            "il processo di gestione dell'immagine organizzativa al fine di mostrare al mercato ciò che l'impresa potrebbe essere e non ciò che veramente è",
            "il meccanismo attraverso cui è possibile ristabilire l'equilibrio psichico sostituendo la propria identità con una ritenuta più accettabile socialmente",
            "il processo difensivi attraverso cui l'individuo si identifica con un'altra persona considerata meno vulnerabile"
        ],
        "verified_answer": "il processo di gestione dell'immagine organizzativa al fine di mostrare al mercato ciò che l'impresa potrebbe essere e non ciò che veramente è",
        "rationale": "Come confermato in NM_098 e NM_130, Berg e Gagliardi studiano l'identità e l'immagine nell'organizzazione d'impresa: la 'falsificazione dell'identità' è la strategia di impression management organizzativo per mostrare al mercato ciò che l'impresa potrebbe essere e non ciò che realmente è.",
        "source": "Berg & Gagliardi / Prof. Russo: Neuromarketing (Cap. 10 - Brand & Corporate Identity)",
        "is_critical": True
    },
    # 13. NM_032: Relazione Brand-Consumatore vs NM_174
    {
        "pattern": r"relazioni che possono instaurarsi fra brand e consumatore si declinano a tre diversi livelli",
        "clean_question": "Le relazioni che possono instaurarsi fra brand e consumatore si declinano a tre diversi livelli:",
        "verified_answer": "Funzionale; psicologico-emozionale; socio-culturale",
        "rationale": "Come sintetizzato anche in NM_174, nel manuale del Prof. Russo il legame fra marca e consumatore si declina su tre livelli: funzionale (utilità del prodotto), psicologico-emozionale (attaccamento affettivo) e socio-culturale (valori e appartenenza sociale). La terna strumentale/sociale/simbolico si riferisce invece alla categorizzazione degli oggetti di Helga Dittmar.",
        "source": "Prof. Vincenzo Russo: Neuromarketing (Cap. 10)",
        "is_critical": True
    },
    # 14. NM_089: Affidabilità della Marca
    {
        "pattern": r"l’affidabilità della marca",
        "clean_question": "L’affidabilità della marca:",
        "verified_answer": "Considera la reputazione dell’azienda come indice di sicurezza",
        "rationale": "Nella Brand Equity e nei modelli di customer trust, l'affidabilità (brand reliability) si basa sull'uso della reputazione aziendale consolidata quale indicatore primario di sicurezza e riduzione del rischio percepito per il consumatore. L'associazione esclusiva alla sola CSR negli appunti a pag. 16 era imprecisa.",
        "source": "Brand Equity & Trust / Prof. Russo: Neuromarketing (Cap. 10)",
        "is_critical": True
    },
    # 15. NM_107: Wealth Manager (refuso OCR)
    {
        "pattern": r"chi è il wealth manager\?",
        "clean_question": "Facendo riferimento alla relazione tra cliente e banche, chi è il wealth manager?",
        "options_supplement": [
            "una persona in grado di gestire le relazioni in modo efficace, al fine di garantire i corretti scambi tra le parti",
            "una persona che verifica la disponibilità economica al fine di garantire il rapporto tra il cliente e banca",
            "una persona che controlla le garanzie patrimoniali prima di concedere aperture di credito"
        ],
        "verified_answer": "una persona in grado di gestire le relazioni in modo efficace, al fine di garantire i corretti scambi tra le parti",
        "rationale": "Nel marketing relazionale bancario approfondito da Russo, il wealth manager è la figura preposta a curare fiduciariamente la relazione continuativa tra cliente e istituto, assicurando scambi efficaci e soddisfazione reciproca. L'opzione 1 del PDF conteneva un vistoso refuso di scansione OCR ('grado di salito').",
        "source": "Prof. Vincenzo Russo: Psicologia della Comunicazione e dei Consumi (Marketing Relazionale)",
        "is_critical": True
    },
    # 16. NM_420: Petty & Cacioppo ELM via periferica
    {
        "pattern": r"elm.*petty e cacioppo.*via periferica la forza dell['’]atteggiamento",
        "clean_question": "Secondo il modello ELM di Petty e Cacioppo (1986) nell’elaborazione della via periferica la forza dell'atteggiamento:",
        "options_supplement": [
            "Meno duraturo e più soggetto a confutazioni",
            "Più duraturo e meno soggetto a confutazioni",
            "Stabile nel tempo e predittivo del comportamento futuro"
        ],
        "verified_answer": "Meno duraturo e più soggetto a confutazioni",
        "rationale": "Nel modello della probabilità di elaborazione (ELM), gli atteggiamenti formati tramite percorso periferico sono superficiali: risultano perciò meno duraturi nel tempo e PIÙ soggetti a contrattacchi e confutazioni rispetto alla via centrale.",
        "source": "Petty & Cacioppo (1986) / Russo: Neuromarketing (Cap. 8)",
        "is_critical": True
    },
    # 17. NM_422: Cannon Teoria Centrale (Ipotalamo vs Ippocampo)
    {
        "pattern": r"modello di cannon.*nella teoria centrale delle emozioni la risposta emotiva è",
        "clean_question": "Secondo il modello di Cannon, nella teoria centrale delle emozioni la risposta emotiva è:",
        "options_supplement": [
            "Conseguente alla stimolazione dei nuclei dell’ipotalamo e del talamo",
            "Conseguente alla stimolazione dell’ippocampo",
            "Dovuta unicamente alla percezione delle modificazioni fisiologiche periferiche"
        ],
        "verified_answer": "Conseguente alla stimolazione dei nuclei dell’ipotalamo e del talamo",
        "rationale": "Come confermato in NM_042, nella teoria centrale di Cannon-Bard la risposta emotiva scaturisce dall'attivazione dei nuclei dell'ipotalamo e del talamo. L'indicazione 'ippocampo' nel PDF a pag. 66 era un refuso dello studente.",
        "source": "Cannon-Bard / Russo: Neuromarketing (Cap. 3)",
        "is_critical": True
    },
    # 18. NM_374: Teoria della coltivazione di Gerbner
    {
        "pattern": r"teoria della coltivazione.*persuasione",
        "clean_question": "In merito alla teoria della coltivazione di George Gerbner:",
        "options_supplement": [
            "Ha ricevuto molte critiche e presenta dei limiti",
            "È la teoria più autorevole sulla persuasione",
            "Descrive la persuasione tramite via centrale ed euristica"
        ],
        "verified_answer": "Ha ricevuto molte critiche e presenta dei limiti",
        "rationale": "Come confermato a pag. 32 (NM_205), la teoria della coltivazione studia gli effetti a lungo termine dell'esposizione televisiva sulla percezione della realtà sociale. Non è una teoria della persuasione e ha ricevuto ampie critiche per il determinismo attribuito al pubblico.",
        "source": "George Gerbner / Russo: Psicologia della Comunicazione e dei Consumi",
        "is_critical": True
    },
    # 19. NM_028: Gerarchia degli effetti
    {
        "pattern": r"gerarchia di effetti tra le componenti attitudinali",
        "verified_answer": "Del coinvolgimento verso un prodotto",
        "rationale": "Nel manuale di Vincenzo Russo e nella letteratura sul comportamento del consumatore (Ray 1973, Solomon 2002), la gerarchia degli effetti varia rigorosamente in funzione del livello di coinvolgimento (involvement) verso il prodotto.",
        "source": "Prof. Vincenzo Russo: Neuromarketing, comunicazione e comportamenti di consumo (Cap. 5)"
    },
    # 20. Monografia Vino: Comunicazione efficace
    {
        "pattern": r"comunicazione efficace deve essere pensata.*relazione",
        "verified_answer": "Profilo dei consumatori di riferimento, loro stili di vita e differenze culturali",
        "rationale": "Nel testo monografico d'esame 'Comunicare il vino' (Prof. Vincenzo Russo), una strategia di comunicazione enologica e persuasiva efficace richiede la convergenza tra profilo socio-demografico del target, stili di vita e codici culturali dei consumatori.",
        "source": "Prof. Vincenzo Russo: Comunicare il vino (Cap. 1)"
    },
    # 21. Monografia Vino: Mind Chair
    {
        "pattern": r"mind chair.*emerge che",
        "verified_answer": "Ci sono differenze nella percezione di gusto tra esperti e non esperti relativamente alla Frontal Alpha Asymmetry.",
        "rationale": "Nelle sperimentazioni svolte presso il Behavior and Brain Lab IULM guidato dal Prof. Russo mediante la postazione 'Mind Chair', l'indice EEG Frontal Alpha Asymmetry (FAA) ha evidenziato pattern neurofisiologici di gradimento significativamente differenti tra sommelier esperti e consumatori comuni.",
        "source": "Prof. Vincenzo Russo: Comunicare il vino (Cap. 3)"
    },
    # 22. Monografia Vino: Plassmann 2008
    {
        "pattern": r"plassmann.*2008",
        "verified_answer": "Il prezzo elevato del vino attiva una parte del cervello legata al piacere che un prezzo inferiore non attiverebbe",
        "rationale": "Lo studio fMRI di Hilke Plassmann et al. (2008, PNAS), illustrato nei testi di Russo, dimostra l'effetto placebo del prezzo: degustare lo stesso identico vino presentato con un prezzo alto ($90) attiva maggiormente la corteccia orbitofrontale mediale (mOFC, area del piacere edonico) rispetto al prezzo basso ($10).",
        "source": "Plassmann et al. (2008, PNAS) / Russo: Comunicare il vino"
    },
    # 23. Monografia Vino: Riconoscimento odore
    {
        "pattern": r"elementi che hanno un ruolo determinante nel riconoscimento dell’odore",
        "verified_answer": "L’emozione e il riconoscimento mnemonico dell’odore",
        "rationale": "Il sistema olfattivo proietta direttamente alle strutture limbiche (amigdala e complesso ippocampale) senza filtro talamico. Di conseguenza, come spiegato da Russo, il riconoscimento e la valutazione degli aromi dipendono primariamente dalla carica emotiva provata e dal recupero mnemonico.",
        "source": "Prof. Vincenzo Russo: Comunicare il vino (Cap. 2)"
    },
    # 24. Monografia Vino: Packaging
    {
        "pattern": r"packaging nella comunicazione del vino",
        "verified_answer": "Connota fortemente e anticipa al consumatore la qualità del prodotto",
        "rationale": "In 'Comunicare il vino', il packaging primario funge da frame cognitivo fondamentale: definisce l'identità del vino e anticipa le aspettative di qualità edonica e valore del prodotto prima ancora dell'assaggio.",
        "source": "Prof. Vincenzo Russo: Comunicare il vino (Cap. 4)"
    },
    # 25. Monografia Vino: Due sistemi olfattivi Shepherd
    {
        "pattern": r"olfatto secondo shepherd.*due sistemi",
        "verified_answer": "Ortonasale e retronasale",
        "options_supplement": ["Ortonasale e retronasale", "Sistema 1 e sistema 2", "Bulbo olfattivo e corteccia olfattiva", "Recettori olfattivi e molecole degli odori"],
        "rationale": "Il neuroscienziato Gordon Shepherd (Neuroenology, 2012), punto di riferimento della monografia di Russo, distingue la percezione olfattiva tra sistema ortonasale (inalazione dall'esterno) e sistema retronasale (molecole aromatiche che risalgono dal cavo orale durante la deglutizione).",
        "source": "Gordon Shepherd (2012) / Russo: Comunicare il vino"
    },
    # 26. Effetto Framing
    {
        "pattern": r"monti dei nostri processi decisionali sono influenzati dall’effetto framing",
        "clean_question": "Molti dei nostri processi decisionali sono influenzati dall’effetto framing, ovvero:",
        "verified_answer": "Dal modo in cui l'informazione o il problema decisionale viene incorniciato e presentato (es. guadagno vs perdita), orientando le scelte a parità di dati oggettivi.",
        "options_supplement": [
            "Dal modo in cui l'informazione o il problema decisionale viene incorniciato e presentato (es. guadagno vs perdita), orientando le scelte a parità di dati oggettivi.",
            "Dalla limitata capacità della memoria a breve termine di trattenere più di 7 elementi contemporaneamente.",
            "Dalla tendenza a confermare le proprie convinzioni pregresse rifiutando prove contrarie."
        ],
        "rationale": "L'effetto framing (Kahneman e Tversky, 1981 - Prospect Theory), pilastro del programma IULM, dimostra che la cornice linguistica di presentazione di un'opzione (guadagno o perdita) orienta sistematicamente la decisione del consumatore.",
        "source": "Kahneman & Tversky (1981) / Russo: Neuromarketing (Cap. 7)"
    },
    # 27. Modello a due componenti
    {
        "pattern": r"modello a due componenti dell['’]atteggiamento qual è il componente",
        "verified_answer": "Componente di predisposizione all'azione",
        "rationale": "Nel modello bidimensionale (Bagozzi & Burnkrant 1979) si aggiunge al classico affetto/valutazione la dimensione conativa o di predisposizione comportamentale all'azione.",
        "source": "Bagozzi & Burnkrant (1979) / Russo: Neuromarketing (Cap. 5)"
    },
    # 28. Teoria effetti limitati
    {
        "pattern": r"procedimenti selettivi per i quali i componenti dell['’]audience tendono a esporsi",
        "verified_answer": "Teoria degli effetti limitati",
        "rationale": "L'esposizione selettiva (selective exposure) è il meccanismo chiave della Teoria degli effetti limitati dei media (Lazarsfeld, Klapper), secondo cui il pubblico seleziona i messaggi conformi ai propri atteggiamenti preesistenti.",
        "source": "Russo: Psicologia della Comunicazione e dei Consumi"
    },
    # 29. Teorie associazionistiche
    {
        "pattern": r"teorie associazionistiche si fondano sul lavoro di coloro che sostengono che per spiegare il processo di apprendimento",
        "verified_answer": "Occorre soffermarsi esclusivamente sul processo di associazione tra stimolo e risposta",
        "rationale": "Il paradigma comportamentista associazionista (Pavlov, Watson, Skinner) esclude i costrutti mentali non direttamente osservabili e riduce l'apprendimento alla catena Stimolo-Risposta (S-R).",
        "source": "Russo: Neuromarketing (Cap. 4)"
    }
]

def classify_topic(text, section=""):
    text_lower = (text + " " + section).lower()
    for topic, keywords in TOPIC_RULES:
        for kw in keywords:
            if re.search(r'\b' + re.escape(kw) + r'\b', text_lower):
                return topic
    return "Psicologia dei Consumi e Neuromarketing Generale"

def clean_key(text):
    text = unicodedata.normalize('NFKC', text).lower()
    text = re.sub(r'[^\w\s]', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text[:85]

def is_spanish(text):
    t = text.lower()
    spanish_markers = [
        '¿', '¡', ' cuál ', ' qué ', ' según ', ' cuándo ', ' dónde ', ' del consumidor ',
        'aprendizaje', 'comportamiento del', ' relacione ', ' objetivos ', ' derecho privado ',
        ' fines de lucro ', ' segmentos como ', ' de la ', ' de los ', ' de las ', ' en el ',
        ' para ', ' por ', ' una empresa ', ' mercado meta '
    ]
    return any(k in t for k in spanish_markers)

def check_discrepancy(question_text):
    q_norm = question_text.lower()
    for disc in DISCREPANCIES_CATALOG:
        if re.search(disc["id_pattern"], q_norm):
            return disc
    return None

def apply_expert_verifications(items):
    verified_count = 0
    for it in items:
        q_text = it['question']
        matched_rule = None
        for rule in EXPERT_VERIFICATIONS:
            if rule.get('pattern') and re.search(rule['pattern'], q_text, re.I):
                matched_rule = rule
                break
        
        disc = it.get('discrepancy_info')

        if matched_rule:
            it['is_expert_verified'] = True
            it['expert_verified_answer'] = matched_rule['verified_answer']
            it['correct_answer'] = matched_rule['verified_answer']
            it['verification_rationale'] = matched_rule['rationale']
            it['verification_source'] = matched_rule['source']
            if 'clean_question' in matched_rule:
                it['question'] = matched_rule['clean_question']
            if 'options_supplement' in matched_rule:
                it['options'] = list(matched_rule['options_supplement'])
            if matched_rule.get('is_critical'):
                it['is_critical'] = True
            
            # Assicura coerenza tra options e correct_index
            if it.get('options'):
                norm_opts = [o.strip().lower() for o in it['options']]
                target_norm = it['correct_answer'].strip().lower()
                if target_norm in norm_opts:
                    idx = norm_opts.index(target_norm)
                    it['options'][idx] = it['correct_answer']
                    it['correct_index'] = idx
                else:
                    it['options'].append(it['correct_answer'])
                    it['correct_index'] = len(it['options']) - 1
            
            verified_count += 1
        elif disc:
            it['is_expert_verified'] = True
            it['is_critical'] = True
            it['expert_verified_answer'] = disc['expert_answer']
            it['correct_answer'] = disc['expert_answer']
            it['verification_rationale'] = disc['explanation']
            it['verification_source'] = "Revisione Critica Testi Prof. Russo / Neuroscienze"
            if it.get('options'):
                norm_opts = [o.strip().lower() for o in it['options']]
                target_norm = it['correct_answer'].strip().lower()
                if target_norm in norm_opts:
                    idx = norm_opts.index(target_norm)
                    it['options'][idx] = it['correct_answer']
                    it['correct_index'] = idx
                else:
                    it['options'].append(it['correct_answer'])
                    it['correct_index'] = len(it['options']) - 1
            verified_count += 1
        else:
            it['is_expert_verified'] = False
            it['expert_verified_answer'] = it.get('correct_answer')
            it['verification_rationale'] = None
            it['verification_source'] = None
            
    return verified_count

def main():
    print("Avvio unificazione, deduplicazione e controllo critico...")
    
    merged_items = []
    seen_keys = {}
    critical_count = 0

    # 1. Carica dal PDF Ufficiale (Fonte Primaria)
    pdf_items = []
    if os.path.exists(PDF_DATA_PATH):
        with open(PDF_DATA_PATH, "r", encoding="utf-8") as f:
            pdf_items = json.load(f)

    for item in pdf_items:
        # Escludi categoricamente spagnolo se presente
        if is_spanish(item['question']):
            continue
            
        k = clean_key(item['question'])
        item['source_type'] = "PDF Ufficiale (Appunti & Esami IULM)"
        item['lang'] = "it"
        item['topic'] = classify_topic(item['question'], item.get('section', ''))
        
        # Controllo discrepanze accademiche
        disc = check_discrepancy(item['question'])
        if disc:
            item['is_critical'] = True
            item['discrepancy_info'] = disc
            critical_count += 1
        else:
            item['is_critical'] = False

        if k not in seen_keys:
            seen_keys[k] = len(merged_items)
            merged_items.append(item)
        else:
            orig_idx = seen_keys[k]
            item['is_duplicate'] = True
            item['duplicate_of'] = merged_items[orig_idx]['id']
            # Se l'originale non aveva risposta e questo sì, aggiorna
            if merged_items[orig_idx]['correct_answer'] is None and item['correct_answer'] is not None:
                merged_items[orig_idx]['correct_answer'] = item['correct_answer']
                merged_items[orig_idx]['correct_index'] = item['correct_index']
            merged_items.append(item)

    print(f"Caricati {len(pdf_items)} quesiti dal PDF ({len(seen_keys)} unici in italiano).")

    # 2. Carica da Skuola.net (Deduplicazione completa rispetto al PDF)
    skuola_added = 0
    skuola_duplicates = 0
    if os.path.exists(SKUOLA_DATA_PATH):
        with open(SKUOLA_DATA_PATH, "r", encoding="utf-8") as f:
            skuola_items = json.load(f)
            for item in skuola_items:
                if is_spanish(item['question']):
                    continue
                k = clean_key(item['question'])
                if k in seen_keys:
                    # È un duplicato dello stesso materiale già presente nel PDF!
                    skuola_duplicates += 1
                    orig_idx = seen_keys[k]
                    orig = merged_items[orig_idx]
                    if 'web_references' not in orig:
                        orig['web_references'] = []
                    orig['web_references'].append(item['source'])
                else:
                    # Quesito nuovo non presente nel PDF
                    item['source_type'] = "Web Scraping (Skuola.net IULM)"
                    item['lang'] = "it"
                    item['topic'] = classify_topic(item['question'])
                    seen_keys[k] = len(merged_items)
                    merged_items.append(item)
                    skuola_added += 1

    print(f"Skuola.net: {skuola_duplicates} quesiti identificati come duplicati del PDF, {skuola_added} nuovi integrati.")

    # 3. Carica da Daypo (Solo ed esclusivamente test in lingua italiana)
    daypo_added = 0
    daypo_skipped_es = 0
    if os.path.exists(DAYPO_DATA_PATH):
        with open(DAYPO_DATA_PATH, "r", encoding="utf-8") as f:
            daypo_items = json.load(f)
            for item in daypo_items:
                # Escludi categoricamente i test in lingua spagnola
                src = item.get('source', '')
                if 'neuromarketing.html' in src or 'neuromarketing-1.html' in src:
                    daypo_skipped_es += 1
                    continue
                if is_spanish(item['question']) or is_spanish(" ".join(item.get('options', []))):
                    daypo_skipped_es += 1
                    continue
                
                k = clean_key(item['question'])
                item['source_type'] = "Web Scraping (Test Daypo)"
                item['lang'] = "it"
                item['topic'] = classify_topic(item['question'])

                disc = check_discrepancy(item['question'])
                if disc:
                    item['is_critical'] = True
                    item['discrepancy_info'] = disc
                    critical_count += 1
                else:
                    item['is_critical'] = False

                if k in seen_keys:
                    orig_idx = seen_keys[k]
                    orig = merged_items[orig_idx]
                    if 'web_references' not in orig:
                        orig['web_references'] = []
                    orig['web_references'].append(item['source'])
                    if orig.get('correct_answer') is None and item.get('correct_answer'):
                        orig['correct_answer'] = item['correct_answer']
                        orig['correct_index'] = item['correct_index']
                else:
                    seen_keys[k] = len(merged_items)
                    merged_items.append(item)
                    daypo_added += 1

    print(f"Daypo: {daypo_skipped_es} quesiti in spagnolo scartati, {daypo_added} quesiti italiani autentici integrati.")

    # 4. Applica Revisione ed Integrazione Accademica a tutti i quesiti
    verified_count = apply_expert_verifications(merged_items)
    print(f"Revisione Accademica: {verified_count} quesiti con risposta convalidata e integrata.")

    # Riassegna ID sequenziali
    for idx, item in enumerate(merged_items):
        item['uid'] = f"Q_{idx+1:04d}"

    # Salva database consolidato JSON
    with open(FINAL_DB_PATH, "w", encoding="utf-8") as f:
        json.dump(merged_items, f, indent=2, ensure_ascii=False)

    # Genera questions.js multi-materia per la Web App (100% offline)
    import build_subjects_bundle
    build_subjects_bundle.build_bundle()

    print(f"\n=======================================================")
    print(f"DATABASE CONSOLIDATO ITALIANO:")
    print(f"- Quesiti totali disponibili: {len(merged_items)}")
    print(f"- Quesiti con segnalazione di discrepanza/criticità: {critical_count}")
    print(f"- File JSON salvato in: {FINAL_DB_PATH}")
    print(f"- File JS per Web App salvato in: {APP_JS_PATH}")
    print(f"=======================================================\n")

if __name__ == "__main__":
    main()
