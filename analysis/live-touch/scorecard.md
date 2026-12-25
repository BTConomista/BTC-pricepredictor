# Scorecard prospettiva settimanale — touch-v1.0

Il confronto riguarda la **probabilità di tocco**, non la direzione o il prezzo di chiusura. Questo report descrittivo estende il report settimanale già esistente; non lo sostituisce e non modifica il modello, le previsioni emesse o gli esiti.

## Cosa misura

Per ciascuno dei sette orizzonti (1, 3, 7, 14, 30, 60, 90 giorni) ci sono due viste distinte:

- **Distanza relativa esatta**: 10 variazioni percentuali per lato rispetto alla chiusura di riferimento. Un target $45.000 vicino alla griglia del −10% non entra in quella cella, a meno che coincida esattamente con il livello determinato dalla formula del runner. Questo evita confronti fra soglie diverse.
- **Livelli fissi in USD**: $40.000, $45.000, $50.000 e $55.000, separati in sopra/sotto il riferimento. Se il riferimento è esattamente il livello, si registra un'astensione distinta. Le due viste possono riguardare lo stesso evento: non sommarne i conteggi.

Per ogni cella il report distingue emissioni, livelli supportati, astensioni, finestre ancora in corso, finestre mature e risultati mancanti. Una finestra matura senza esito non è un mancato tocco. Nessun errore viene calcolato per astensioni o per esiti non verificati. La copertura delle emissioni mancanti è separata dai conteggi di livello.

Per gli esiti disponibili: Brier, log loss e relativo benchmark sulla stessa finestra, frequenza osservata, probabilità media, distanza di calibrazione e dieci fasce predefinite di probabilità. Le metriche su tutte le finestre e quelle disgiunte sono riportate separatamente. Una cella senza osservazioni ha metriche null, non zero. Il benchmark FREQ è attualmente uguale al modello: una differenza di zero non prova capacità predittiva. I conteggi per livello non sono conteggi di finestre indipendenti.

La selezione delle finestre non sovrapposte è cronologica per fine finestra, senza guardare l'esito. Anche queste possono dipendere statisticamente tra loro. Solo nella vista disgiunta e con almeno 30 finestre e almeno 5 osservazioni per classe viene mostrato un intervallo Wilson descrittivo per la frequenza osservata, **non** un intervallo garantito sulla probabilità futura. Fino a quel campione, niente intervallo e nessuna conclusione di calibrazione; neppure dopo si autorizza un cambio di modello. Stime e fasce sparse restano descrittive.

## Esecuzione

Dopo la verifica effettiva dei ref e delle ricevute, il controllo dei nuovi esiti con gli OHLC originali e la riconciliazione copertura, usare la directory isolata dell'archivio **misto** originale (plain/gzip, capture, receipt, outcome ed evaluation-capture). Il programma richiama il guard e usa hash congelati del guard/coverage, della specifica e delle evidenze. Non consulta fonti o scarica dati.

```bash
python scripts/live_touch_scorecard.py --root ARCHIVE --pins ROOT_LIVE_TOUCH --report analysis/live-touch/scorecards/AAAA-MM-GG.json
```

Data del report: giorno UTC effettivo, non data retrodatata. Report cumulativo ogni domenica, solo con file verificati; se mancano esiti maturi o emissioni il report li segnala e non inventa il valore. Nuova revisione con timestamp solo quando necessaria; mai sovrascrivere. Conservare il precedente report weekly. Il report riporta anche gli hash delle previsioni, ricevute ed esiti da cui deriva; l'attendibilità temporale delle ricevute resta subordinata all'osservazione reale del ref.

## Esito della verifica iniziale

Dry run sul primo snapshot effettivamente pubblicato: 1 previsione, 1 ricevuta valida, 0 esiti, 7 finestre in attesa, 0 mature/mancanti al 25 dicembre prima dello start. Tutte le metriche sono null; 224 celle (140 relative e 84 USD incluse le direzioni/at-reference) sono descritte, non altrettante osservazioni. La prima maturazione possibile è 27 dicembre UTC. Nessun nuovo forecast o esito generato. 7 nuovi test sintetici: soglie esatte, overlap di viste, finestre pendenti/mancanti, astensione, finestre disgiunte, classi minime e duplicati. In totale 35 test integrati superati (runner, archivio, guard, coverage e scorecard), 13 subtest e un warning di dipendenza. Nessun dato successivo letto per selezione o modello modificato.
