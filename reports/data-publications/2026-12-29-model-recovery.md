# Recupero snapshot BTC, 29 dicembre 2026

Il controllo delle 08:00 Roma e il tentativo delle 12:00 non avevano prodotto i sette riferimenti BTC per il 28 dicembre (HTTP 523). Dopo il ripristino della fonte, tutti e quattro i CSV Explore21 già approvati hanno risposto HTTP 200 tra le 20:43:15 e le 20:43:21 UTC. I file grezzi non vengono pubblicati. [Licenza e attribuzione](https://charts.explore21.com/data); [FAQ](https://charts.explore21.com/faq); Bitcoin/USD Bitstamp, ricerca derivata non commerciale.

I due snapshot sono stati generati il 29 dicembre alle 20:43:39 UTC su candele UTC concluse al 28 dicembre. Verificati 11 test con il codice fissato originale; nessun cambio dei modelli, delle vecchie osservazioni o dei report precedenti. Questo è recupero nello stesso giorno UTC, non una previsione retrodatata. La proiezione a un giorno riguarda la **chiusura** del 29 dicembre; al momento dell'emissione mancano circa 3 ore e 16 minuti alla chiusura, non 24 ore. Non usarla come osservazione indipendente per un confronto previsionale a 24 ore. Gli altri orizzonti restano contati dalla candela di riferimento.

- Ultima chiusura: 48.968,41 USD.
- Realized Price 49.322,15 USD, MVRV 0,99282796; Mayer Multiple 0,71749741; riferimento regressione difficulty 45.363,80 USD. L'epoch iniziato il 27 dicembre è l'ultimo ammissibile; modello indipendente, non costo di produzione misurato.
- Power Law, Stock-to-Flow, Rainbow HPR e Cycle Repeat: [snapshot completo](../../models/snapshots/2026-12-28.json). [Tre riferimenti aggiuntivi](../../models/valuation_snapshots/2026-12-28.json).

Le curve e le bande illustrative non sono probabilità calibrate, né raccomandazioni. La distinta routine touch-v1.0 per il 30 dicembre, in cui il giorno UTC di emissione è escluso integralmente, è stata recuperata sul branch dei backtest. Questo commit non la modifica.
