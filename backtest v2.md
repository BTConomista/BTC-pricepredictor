# Backtest V2 — istruzioni operative per l'AI

**Repository:** BTConomista/BTC-pricepredictor  
**Branch di lavoro:** `claude/sharp-planck-1ynyy3`  
**Punto di partenza verificato:** commit `b8b374afe99f38caf57044d72f2997e606b551c7` (audit e correzioni del 23 dicembre 2026).

## Mandato

Implementa ed esegui, nei limiti dei dati effettivamente utilizzabili, i cinque gruppi di esperimenti qui sotto. Non cercare di dimostrare a priori che Bitcoin sia prevedibile: vogliamo scoprire **quali metodi migliorano davvero una baseline semplice**, su quali orizzonti e con quale incertezza. Il risultato negativo è utile quanto quello positivo. Non limitarti a suggerire altre ipotesi o a descrivere il codice: consegna implementazione, test, risultati verificabili, limiti e priorità successive.

Procedi nell'ordine indicato. Se un esperimento richiede dati ancora indisponibili o non autorizzati, implementa e verifica la parte sintetica, documenta il blocco e prosegui con le parti indipendenti. Non inventare osservazioni, consenso storico, risultati o autorizzazioni.

## 0. Prima di iniziare

1. Leggi [README](README.md), [protocollo ed errata](analysis/backtest_protocollo.md), [piano dettagliato V2](analysis/backtest_proposte_v2.md), [integrità dei dati](data/INTEGRITY.md) e il [rapporto storico pre-correzione](analysis/backtest.md). Controlla il branch e il suo HEAD attuale; conserva le modifiche successive di altri collaboratori. Non fare merge nel ramo principale, non creare branch ulteriori senza indicazione e non usare push forzati.
2. Il vecchio studio delle 160 regole è **esplorativo e non riconvalidato**. Il suo cutoff 08/12/2025 è distinto dalle date usate in altre analisi del repo. Non aprire quel campione per scegliere parametri, variabili o regole, non chiamarlo sicuramente «mai visto». Confrontare storici pre-cutoff solo se ammissibili; per una conferma indipendente costruire un nuovo esperimento prospettico e congelarne il protocollo prima della prima previsione. Non rigenerare né sovrascrivere i vecchi CSV, grafici, snapshot o rapporti.
3. Esegui le verifiche di codice e i test sintetici offline prima di usare dati reali: `python scripts/run_backtests.py --synthetic-smoke`, `python scripts/check_point_in_time.py`, `python -m pytest -q`. All'audit erano passati 273 test, 24 test storici erano esclusi esplicitamente, non falliti; sette controlli strutturali/calendari/sintetici erano passati. Non usare dati storici vietati per riabilitare quei test. Usa fixture sintetiche equivalenti dove possibile.
4. Il runner reale è volutamente **fail-closed**. Il registro delle esportazioni approvate è vuoto finché non sono verificati diritti, provenienza, vintage, cutoff e checksum SHA-256. La modalità `--har-only` usa una sola esportazione giornaliera OHLCV validata, senza altri blocchi. Non aggirare il controllo, non aggiungere al registro un file soltanto perché esiste nel repo. Mantieni separati input, output nuovi e campioni di verifica. I test su dati inventati non sono risultati di mercato.
5. Ricerca e usa fonti gratuite quando possibile, ma distingui gratuità, diritto di accesso, ricerca automatizzata/ML e diritto di pubblicazione. FRED/ALFRED e Yahoo non sono ammessi al backtest corretto; Blockchain.com è in quarantena, così come i vendor/exchange e i relativi derivati con diritti o vintage non verificati. Non scaricare, elaborare o ripubblicare tali dati per questo lavoro senza verifica e autorizzazione adeguate. Valuta prima le fonti pubbliche dirette (Fed, Treasury, BLS, BEA, CFTC, EIA, BCE, banche centrali), alle condizioni applicabili; i CSV già presenti non costituiscono prova di licenza. Non inventare equivalenze tra proxy e serie originali. Se un input non è verificato, escludilo e spiega perché. Non pubblicare dati privati, credenziali, chiavi o raw data soggetti a restrizioni.

## 1. Volatilità: confronto HAR, persistenza, EWMA e GARCH

**Obiettivo:** stimare quanto Bitcoin potrà muoversi, prima di provare a stimare la direzione.

- Costruisci un esperimento autonomo solo BTC/USD con barre giornaliere UTC chiuse, consecutive, senza interpolazioni e con emissione a fine giornata t. Orizzonti 1, 7 e 30 giorni di calendario. Specifica una sola convenzione target per tutte le varianti: ad esempio rendimenti close-to-close da t+1 a t+h. Per il confronto con la convenzione storica HAR (offset di una candela), crea un esperimento separato: non confrontare target diversi.
- Target: varianza realizzata annualizzata sui prossimi h rendimenti logaritmici, V(t,h) = (365/h) × somma dei quadrati; volatilità = radice quadrata della varianza.
- Benchmark 1: persistenza della varianza degli ultimi h giorni, nota al momento dell'emissione. Benchmark 2: media storica dei target già maturati. Candidati: EWMA (λ = 0,94 come candidato dichiarato), HAR a 1/7/30 giorni, GARCH(1,1) se stima e input ammissibili lo consentono. Specifica la parametrizzazione e la frequenza di refit prima di conoscere gli esiti.
- Confronta tutte le varianti su date identiche per ciascun orizzonte; mostra a parte la copertura di ogni modello. Riparti dal codice HAR/persistenza corretto, adattando esplicitamente orizzonte e metrica quando serve. Separare HAR autonomo senza altri input da un secondo confronto matched-sample con altre feature (solo dopo il test base).
- Metriche: QLIKE sulla varianza positiva (log(v̂) + V/v̂), MAE/RMSE e MSE della log-volatilità, R² out-of-sample rispetto a persistenza e media storica; intervalli di incertezza sulle differenze di loss con blocchi temporali. Mostra stabilità su sottoperiodi e sensibilità a target non sovrapposti.
- **Criterio per promuovere un modello:** miglioramento robusto rispetto alla persistenza, non semplicemente R² positivo contro la media storica. Se nessuno la batte, conserva il benchmark più semplice. Non confondere accuratezza della volatilità con capacità di prevedere prezzo o rendimento.

Riferimenti: [Corsi (2009)](https://academic.oup.com/jfec/article-abstract/7/2/174/856522), [Patton (2011)](https://public.econ.duke.edu/~ap172/Patton_vol_proxies_JoE_2011.pdf), [Hansen e Lunde (2005)](https://onlinelibrary.wiley.com/doi/full/10.1002/jae.800).

## 2. Intervalli di prezzo e probabilità di raggiungere livelli

**Obiettivo:** produrre previsioni probabilistiche valutabili, non solo un singolo prezzo.

### 2A. Prezzo terminale

- Per h = 1, 7, 30 giorni, costruisci il benchmark con prezzo invariato come centro e quantili empirici dei rendimenti passati h-giorni il cui esito era già interamente noto all'emissione. Confrontalo con intervalli che scalano residui storici standardizzati mediante varianza prevista dai modelli del punto 1.
- Produci quantili 5%, 25%, 50%, 75%, 95%, monotoni e con unità USD; mostra intervalli 50% e 90%. Nessun uso di residui non ancora maturati. Niente ipotesi di normalità senza verificarne le conseguenze.
- Misura pinball loss per quantile, interval score (ampiezza più penalità per sforamenti), copertura empirica, ampiezza media e coverage per sottoperiodo; CRPS se viene prodotta una distribuzione completa. Un intervallo molto largo non è buono solo perché contiene quasi sempre il prezzo. Confronta punteggi e copertura con il benchmark su identiche date.
- Consegna almeno tabella per orizzonte e modello, grafico di calibrazione e un esempio di previsione realmente formulata prima dell'esito (quando disponibile).

### 2B. Barriera superiore o inferiore toccata per prima

- È un target diverso dal prezzo terminale. Prima della valutazione fissa distanze in unità di volatilità o livelli tecnici calcolabili solo col passato. Considera quattro stati di valutazione: superiore prima, inferiore prima, nessuna toccata, ordine ambiguo. Se entrambe sono toccate nella medesima candela OHLC e non disponi di granularità autorizzata sufficiente, non inventare l'ordine.
- Richiedi la finestra intera per tutti gli eventi, anche per perdite o esiti immediati; escludi e conta le finestre censurate. Evita doppio conteggio degli eventi sovrapposti.
- Benchmark: frequenze storiche condizionate a distanza, orizzonte e direzione, stimate solo sulle finestre già maturate. Valuta probabilità con Brier multiclass sulle classi osservabili, sensibilità alle ambiguità, calibrazione e copertura. Eventuali ipotesi conservative sull'ordine vanno dichiarate come sensibilità, non dati osservati.

Riferimento: [Gneiting e Raftery (2007), proper scoring rules](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf).

## 3. Sorprese macroeconomiche e aspettative

**Obiettivo:** capire se Bitcoin reagisce alla differenza tra ciò che il mercato si aspettava e ciò che è realmente uscito, e se la sorpresa contiene informazioni per il futuro.

- Parti da CPI/PCE, mercato del lavoro, decisioni e comunicazioni delle banche centrali USA, UE e Giappone. Raccogli il consenso o una misura delle aspettative con fonte, unità, timestamp UTC effettivo e vintage, archiviata **prima** dell'evento. Non sostituire il consensus con il dato precedente o con una previsione odierna retrodatata. Documenta separatamente prezzi impliciti dei futures, survey e previsioni ufficiali: non sono la stessa cosa.
- Registra prima pubblicazione effettiva, eventuale revisione con timestamp separato, sorpresa = prima release − aspettativa. Normalizza usando esclusivamente eventi comparabili precedenti; distingui pubblicazione, periodo di riferimento e momento in cui il dato era utilizzabile.
- Event study descrittivo: rendimento BTC da −5 a +30/+60 minuti rispetto alla release, contro finestre non-evento omogenee per orario/giorno. In un secondo studio misura soltanto la capacità predittiva dopo la pubblicazione, ad esempio per le 24 ore successive a partire dal primo prezzo osservabile dopo l'evento. La reazione contemporanea non è una previsione.
- Verifica stabilità nei regimi predeterminati e controlli semplici di tassi reali, dollaro, liquidità, volatilità, indicatori di rischio. Se mancano dati o consensus autorizzati, inizia a strutturare l'archivio prospettico invece di fingere uno storico completo.
- Più avanti fai lo stesso per basis, futures, funding, open interest e carry: sempre stesso contratto/venue, valuta, istanti di pagamento e metodologia; mai rendimenti spot BTC/USD di Bitstamp più funding Binance BTCUSDT. Liquidazioni e posizioni mancanti non sono zero.

Riferimenti: [New York Fed, Bitcoin e annunci macro](https://www.newyorkfed.org/research/staff_reports/sr1052), [BIS, Crypto Carry](https://www.bis.org/publications/working-paper-1087-crypto-carry).

## 4. Verifica i sette modelli BTC già presenti

**Obiettivo:** sapere se i modelli già mantenuti quotidianamente forniscono informazioni aggiuntive, senza attribuire loro una capacità predittiva che non è stata dimostrata.

1. Power Law.
2. Stock-to-Flow.
3. Rainbow HPR.
4. Cycle Repeat.
5. Realized Price/MVRV.
6. SMA200/Mayer Multiple.
7. Mining Difficulty Regression.

Per i primi quattro, quando producono prezzi a scadenza, ricostruisci i parametri usando esclusivamente ciò che era noto alla data di emissione; ad esempio i prezzi dei futuri halving non possono entrare nei precedenti fit. Nessun fit globale sui dati futuri mascherato da previsione storica. Registra esattamente data/ora di emissione, orizzonte 1/7/30 giorni, prezzo di riferimento BTC/USD, prezzo previsto e target della chiusura UTC del giorno target. Benchmark principale: prezzo invariato; riporta MAE, RMSE, R² OOS rispetto a questo riferimento, hit rate direzionale contro baseline elementari e copertura. Non confrontare una previsione end-of-day con un rendimento esatto a 24 ore senza riallineare emissione/target.

Gli ultimi tre sono **riferimenti di valutazione**, non automaticamente previsioni di prezzo. Testa la distanza dal loro valore, calcolata con soli input già disponibili, come feature per rendimento futuro, volatilità e probabilità di coda. Confronta prezzo-only con prezzo + singolo riferimento sullo stesso campione; predefinisci le soglie oppure stimale esclusivamente sul training, senza scegliere in base ai risultati finali.

I dati attualmente raccolti ogni mattina sono snapshot, non previsioni storiche retrodatabili. Se mancano vintage verificati, valuta prospetticamente le informazioni conservate dal momento effettivo della raccolta. Non sovrascrivere gli snapshot dei sette modelli già archiviati.

## 5. Test prospettici e contributo dei blocchi informativi

**Obiettivo:** dopo una baseline credibile, verificare se le informazioni aggiuntive migliorano effettivamente risultati fuori campione.

- Congela una specifica di base e salva ogni nuova previsione prima che l'esito sia osservabile. Non iniziare facendo tuning sulle date più recenti. Se cambi modello o ipotesi, assegna una nuova versione e conserva anche le previsioni precedenti.
- Sequenza incrementale: prezzo/volatilità BTC; livelli e riferimenti BTC; macro e liquidità; asset esterni; microstruttura/derivati; on-chain; sentiment/notizie/aspettative. Testa separatamente ciascun blocco e poi combinazioni limitate dichiarate prima, con la stessa baseline e lo stesso campione, non il confronto tra stime su periodi diversi.
- Per gli altri asset (Nasdaq-100, S&P 500, oro, argento, petrolio, gas, FX, Treasury, elettricità ecc.) mantieni archivi di scenari separati. Testa eventualmente segnali disponibili ex ante da quei mercati come feature BTC, senza modificare automaticamente i loro modelli né assumere una correlazione stabile.
- Per sentiment usa timestamp reale di pubblicazione/capture, entità e fonte, separa aspettative e fatti, non usare analisi retrospettive come notizie contemporanee. Fear & Greed di Bitcoin non rappresenta indistintamente gli altri ticker. Dati non raccolti o non controllati sono mancanti, non neutri.
- Archivia per ciascuna previsione, in modo append-only, almeno: `experiment_id`, `model_id`, versione/configurazione, hash codice/input, `issued_at_utc`, `input_available_at_utc`, `target_at_utc`, orizzonte, valuta/strumento, previsione e quantili, baseline, stato/causa di copertura. L'esito reale va aggiunto separatamente a maturazione; conserva la previsione originale.
- Verifica le prestazioni su serie di previsioni effettivamente archiviate e su finestre non sovrapposte come sensibilità. Non dichiarare successo su un solo giorno, un unico regime o un risultato trovato dopo molti tentativi. Consegna anche un piano per automatizzare raccolta e valutazione delle nuove previsioni senza introdurre auto-tuning o sovrascritture; non alterare autonomamente le routine di pubblicazione già funzionanti.

## Regole comuni di implementazione e validazione

- **Point-in-time:** per ogni valore la data di disponibilità deve essere ≤ del timestamp decisionale. Un valore rivisto non diventa vintage solo assegnandogli la data originale. Per i timeframe verifica calendario, fuso, chiusura del periodo, osservazioni essenziali, duplicati e buchi interni; escludi i periodi non certificati. Non trattare i festivi come buchi su mercati chiusi, né assumere un calendario di borsa se non verificato.
- **Walk-forward:** prima di scegliere iperparametri congela split e finestre; purga target che non sono ancora maturati alla decisione. Scaler, imputazione, selezione feature e tuning devono essere stimati unicamente sul training interno ammissibile; poi refit su tutto il training temporale consentito. Mai preprocessing globale su validation/test.
- **Tempi ed esecuzione:** indicare momento decisionale, prezzo utilizzabile ed eventuali ritardi. Su 4h un giorno significa sei barre consecutive (24 ore), non una. Benchmark, posizioni, return, costi e drawdown devono condividere frequenza e date. Distingui indisponibilità e posizione flat; non comprimere buchi temporali.
- **Statistica:** dichiarare prima famiglie e confronti; bootstrap stazionario comune del vettore di loss differenziali, ad esempio 10.000 repliche con lunghezze medie di blocco dichiarate prima (7/14/30 giorni come sensibilità, adeguate all'orizzonte). Non ricampionare barre indipendenti in presenza di dipendenza. Correggi i test multipli (FWER/Holm, SPA se implementato e validato; distingui risultati esplorativi). Mostra numero di osservazioni, periodo, coverage, IC e dimensione economica/statistica delle differenze, non solo p-value. [Hansen (2005), SPA](https://www.tandfonline.com/doi/abs/10.1198/073500105000000063).
- **Riproducibilità:** salva manifest di fonti/diritti, checksum, unità, data di cattura, vintage, scelta degli split e dei candidati, commit di esecuzione, dipendenze, seed, parametri, test e log. Isola dati riservati; file e risultati pubblicati solo se riuso consentito. Indica chiaramente se un risultato è sintetico, storico esplorativo o prospettico.
- **Nessun bias di selezione:** preregistra la soglia per procedere (miglioramento della loss contro baseline con incertezza/stabilità), riporta anche fallimenti e candidati esclusi. Non eliminare risultati scomodi, non aggiungere feature solo perché correlano ex post e non cercare parametri fino a ottenere un p-value favorevole. Non riciclare il vecchio holdout.

## Deliverable richiesti

- Codice modulare, test sintetici di regressione e comandi CLI documentati per riprodurre ciascun esperimento separatamente.
- Protocollo per ogni esperimento con target, orizzonte, fonte, timestamp, split, benchmark, metriche, regola di successo/fallimento, costi se applicabili e criteri di esclusione.
- Tabelle e grafici leggibili dei risultati realmente verificati, con date, sample size, baseline, incertezza, coverage e sottoperiodi. Se mancano input autorizzati, lascia esplicitamente «non eseguito: motivo»; non pubblicare grafici numerici fittizi se non chiaramente etichettati come test sintetici. Nessuna riscrittura di risultati pre-audit.
- Un riepilogo finale per tutti e cinque i punti: stato (implementato/testato/eseguito/da sbloccare), input mancanti, risultati positivi e negativi, nuovi errori trovati, test passati/esclusi e prossimi passi in ordine di priorità. Non nascondere errori o limitazioni.
- Scrivi la documentazione nel branch corrente, in una cartella dedicata ai risultati V2 (per esempio `analysis/backtest-v2/`), senza sovrascrivere il rapporto originale; per le esecuzioni usa directory nuove e separate come previsto dal runner, pubblicando soltanto output ammissibili. Testa prima del commit, verifica il diff e scrivi un messaggio di commit preciso. Se il branch è avanzato, integra solo le tue modifiche senza perdere lavoro altrui. Nessun merge automatico.

**Priorità:** completa per primi volatilità (1) e intervalli/barriere (2); continua con macro (3), valutazione dei sette modelli (4) e validazione prospettica/incrementale (5), considerando che gli ultimi due richiedono soprattutto maturazione e conservazione corretta delle previsioni. Non correre ad aggiungere altre decine di serie prima di aver stabilito se una baseline semplice è già difficile da battere.

Questo è un incarico di ricerca, non un sistema di trading o una promessa di rendimento.
