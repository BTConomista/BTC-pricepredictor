# Backtest V2: proposte e criteri di verifica

**Stato (23 dicembre 2026):** piano di ricerca, non nuovi risultati. Il backtest precedente è esplorativo e non dimostra un vantaggio predittivo utilizzabile. Non si apre il precedente holdout per scegliere i modelli. Le prove prospettiche inizieranno solo dopo aver congelato specifica, fonti ammissibili e codice; questa nota non costituisce una preregistrazione retroattiva.

## 1. Prima la volatilità, poi la direzione

Nel risultato storico di `c093f06`, HAR ha riportato un R² OOS del 26,239% sul **log della volatilità realizzata a sette giorni**, rispetto alla media storica, non rispetto alla volatilità recente. Il campione (3.091 previsioni dal 12/02/2017) dipendeva dalla disponibilità degli altri blocchi. Il confronto con i derivati ha riportato una riduzione relativa dell'errore del 7,129% su 797 previsioni dal 26/09/2023: non sono punti percentuali di R² e non validano una previsione direzionale.

Esperimento autonomo, BTC/USD:
- Definire barre giornaliere UTC chiuse e consecutive; non interpolare barre mancanti. Emissione alla chiusura t, orizzonti h = 1, 7, 30 giorni di calendario, valutazione su osservazioni da t+1 a t+h. Per il confronto col protocollo storico che entra alla candela successiva, usare un esperimento distinto con lo stesso offset per tutti.
- Target: varianza realizzata annualizzata V(t,h) = (365/h) × somma dei quadrati dei rendimenti logaritmici close-to-close futuri. Volatilità = radice quadrata della varianza.
- Benchmark: persistenza della varianza realizzata degli ultimi h giorni; media storica dei target maturati; EWMA (λ = 0,94 come specifica candidato, non risultato ottimizzato); GARCH(1,1) se stima e disponibilità dati lo permettono. HAR usa variazioni a più orizzonti (1, 7, 30 giorni).
- Stessa finestra e stesse date eleggibili per ciascuna coppia di confronto. Separare un HAR autonomo senza altri input da un confronto incrementale matched-sample con diversi blocchi.
- Valutazione QLIKE = log(v̂) + V/v̂ (v̂ > 0) e MSE della log-volatilità; confrontare direttamente con la persistenza. Stimare incertezza della differenza di loss mediante blocchi temporali almeno dell'orizzonte; riportare anche target non sovrapposti e sottoperiodi predefiniti. Se non batte la persistenza robustamente, non promuovere HAR.
- Non dedurre capacità di trading, direzione o livello di prezzo dalla capacità di stimare volatilità.

Riferimenti: [Corsi (2009), HAR-RV](https://academic.oup.com/jfec/article-abstract/7/2/174/856522); [Patton (2011), volatilità e funzioni di loss](https://public.econ.duke.edu/~ap172/Patton_vol_proxies_JoE_2011.pdf); [Hansen e Lunde (2005)](https://onlinelibrary.wiley.com/doi/full/10.1002/jae.800).

## 2. Intervalli di prezzo e probabilità di raggiungere livelli

Due problemi diversi:

**Prezzo terminale.** Per ciascun h, benchmark prezzo invariato come centro e quantili empirici dei rendimenti passati h-giorni il cui esito era già interamente noto all'emissione. Confrontare con distribuzioni che scalano residui storici standardizzati mediante varianza prevista (persistenza/HAR). Stimare quantili 5%, 25%, 50%, 75%, 95%. Valutare pinball loss per quantile, CRPS se viene prodotta una distribuzione completa, interval score (ampiezza più penalità per sforamenti) al 50% e 90%, frequenza di copertura e ampiezza: un intervallo enorme non è una buona previsione solo perché contiene quasi sempre il prezzo.

**Barriere.** Fissare prima del test distanze dal prezzo iniziale in unità di volatilità o livelli calcolabili senza futuro. Classi: barriera superiore prima, inferiore prima, nessuna toccata; conservare esplicitamente ambiguità se entrambe toccate sulla stessa barra e non abbiamo dati più granulari ammissibili. Non dedurre l'ordine da una candela OHLC. Usare una finestra intera, decisione di censura uguale per tutti gli esiti e benchmark empirico per distanza su sole finestre storiche maturate; valutare Brier multiclass sulle classi osservabili e sensibilità all'ambiguità. Non confondere intervallo terminale e min/max lungo il percorso.

Riferimento: [Gneiting e Raftery (2007), proper scoring rules](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf).

## 3. Aspettative macro, non il semplice livello del dato

- Per CPI/PCE, mercato del lavoro e decisioni USA, UE, Giappone, archiviare **prima** dell'evento un consenso/aspettativa pubblicabile, unità, orario UTC, fonte e vintage. Poi registrare prima pubblicazione e ora effettiva, revisioni separatamente. Sorpresa = prima release − aspettativa archiviata; normalizzare usando solo eventi precedenti comparabili. Nessun consenso storico inventato, nessuna revisione usata come se nota prima.
- Event study descrittivo: rendimento BTC da −5 a +30/+60 minuti, confronto con finestre non-evento omogenee per orario/giorno. Separare dal test veramente predittivo emesso dopo la release: ad esempio rendimenti nelle 24 ore successive a partire dal primo prezzo osservabile dopo l'annuncio.
- Verificare regimi predefiniti e interazioni con rischio, tassi reali, dollaro e liquidità; non presumere una relazione stabile. Il [lavoro NY Fed 2023](https://www.newyorkfed.org/research/staff_reports/sr1052) motiva il confronto empirico, non garantisce un segnale.
- Solo fonti e strumenti coerenti e autorizzati. Per future/carry crypto verificare coppia, sottostante, venue, orario di funding, spread e costi effettivi. Non aggiungere funding BTCUSDT di un perpetuo ai rendimenti spot BTC/USD di un altro mercato. Lavorare sulla relazione carry e rischio di coda solo quando input e diritti sono verificati; [BIS Crypto Carry](https://www.bis.org/publications/working-paper-1087-crypto-carry).

## 4. Validazione e confronto fra molte regole

- Congelare prima dell'esperimento una manifestazione riproducibile: hash del codice e degli input ammissibili, timezone, timestamp di disponibilità e di estrazione, regole di missingness, orizzonti, split temporali, seed e funzione obiettivo.
- Purge sui target non ancora maturati; preprocessori addestrati sul solo training interno, poi refit dopo scelta iperparametri. Walk-forward esterno; niente normalizzazione o scelta soglie sulla finestra di test.
- Confronti omogenei: stesso strumento, valuta, orizzonte, data, frequenza, ammissibilità, costi e benchmark. Copertura dei segnali separata dalla posizione flat. Stress ritardo di 24 ore su barre 4h = sei barre consecutive, non una.
- Correggere la molteplicità su tutte le ipotesi dichiarate: bootstrap stazionario comune del vettore di loss differenziali, blocchi predefiniti, ad esempio 7/14/30 giorni come sensibilità e 10.000 repliche quando fattibile. Non ricampionare singole barre in presenza di dipendenza. Test SPA come alternativa al reality check, da implementare e validare prima dell'uso. [Hansen (2005)](https://www.tandfonline.com/doi/abs/10.1198/073500105000000063). Mostrare anche sottoperiodi e stabilità: una correzione statistica non elimina la non stazionarietà.
- Conservare il lavoro già pubblicato come archivio pre-correzione. Il precedente cutoff non garantisce che tutto il progetto non abbia esaminato alcuna data successiva: il report correlazioni usava una data diversa. Per conferma indipendente, fissare una nuova valutazione **prospettica**. Non modificare la specifica dopo aver visto gli esiti senza dichiarare una nuova versione.

## 5. Verifiche per i modelli BTC già presenti e per gli altri asset

Power Law, Stock-to-Flow, Rainbow HPR e Cycle Repeat: rifit a ogni data di emissione con soli input allora disponibili; nessuna retro-datazione di parametri stimati oggi. Confronto su h = 1, 7, 30 giorni con prezzo invariato, MAE/RMSE e disponibilità. Valutare separatamente i riferimenti Realized Price/MVRV, SMA200/Mayer e mining difficulty: non sono automaticamente previsioni a scadenza. Testare l'apporto dei singoli blocchi (cross asset, macro, sentiment, on-chain, derivati) solo dopo la baseline autonoma e sulle medesime date. Scenari Nasdaq, S&P500, oro, argento, FX ed energia restano archivi distinti; eventuale correlazione con BTC non implica causalità o capacità predittiva.

## Registrazione prospettica e decisione

Ogni forecast conservato in modo append-only deve contenere almeno `model_id`, versione/configurazione, hash input, `issued_at`, `input_available_at`, `target_at`, orizzonte, valore/quantili previsti, benchmark e stato copertura. L'esito si aggiunge solo a maturazione e la previsione originale non si riscrive. Loggare motivi di una data non valutabile. Prima implementare e verificare HAR/persistenza e la validazione del protocollo; solo dopo passare a intervalli, eventi e nuovi blocchi. Nessun risultato aggiornato è dichiarato in questa nota.
