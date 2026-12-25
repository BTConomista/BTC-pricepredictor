# Probabilità di raggiungimento BTC/USD, touch-v1.0

**Ricerca sperimentale, non previsione validata dal vivo né consiglio di investimento.** 
Questa pipeline è separata dai risultati V1–V6: non modifica previsioni, esiti o specifiche precedenti.
Lo storico è stato già studiato ripetutamente; anche la nuova prova cronologica qui sotto è esplorativa, non un test indipendente.

## Evento e orologio

Si definisce un livello esatto in dollari e la direzione rispetto al prezzo di riferimento. 
Per un livello inferiore, l'evento vale 1 se il minimo di almeno una candela completa UTC è minore o uguale al livello; per uno superiore, vale 1 se il massimo è maggiore o uguale al livello.
Una candela giornaliera prova che il prezzo ha raggiunto o oltrepassato la soglia, non l'ordine intraday né l'esecuzione di una transazione al dollaro esatto.
Due livelli possono essere raggiunti nella stessa finestra, anche su lati opposti. Quindi **non sommare** le probabilità, non leggerle come probabilità di chiusura in una fascia e non dedurne quale livello viene raggiunto per primo.
Il prezzo uguale al riferimento non ha una direzione definita: astensione.
Un intervallo di prezzi può essere studiato tramite le sue soglie; la probabilità di entrare nella fascia non è necessariamente la differenza delle probabilità di raggiungimento delle due estremità (dipende dall'evento).

Orizzonti di 1, 3, 7, 14, 30, 60 e 90 **giorni UTC interi**, con livelli assoluti 40.000, 45.000, 50.000 e 55.000 USD e griglia relativa ±0,5/1/2/5/10/15/20/30/40/50%.
I livelli assoluti sono valutati direttamente sulla distribuzione empirica, non arrotondati alla griglia. La griglia serve per il supporto di calibrazione (due celle che delimitano la distanza relativa, o una se coincide esattamente); non implica prova di calibrazione sulla soglia arbitraria esatta.

Se la chiusura dell'ultima candela completa è alle 00:00 UTC del giorno D, il prezzo di riferimento è quella chiusura. 
Si può emettere solo nel giorno D prima delle 00:00 UTC di D+1, attendendo verifica e cattura del nuovo dato.
**L'intera candela del giorno D è esclusa**: è il gap fisso di informazione, identico anche in ogni simulazione storica. 
La prima candela valutabile è D+1, ore 00:00 UTC; la finestra termina dopo h giorni interi, all'esclusiva.
Esempio: chiusura di riferimento 24 dicembre alle 00:00 del 25 UTC, emissione 25 dicembre alle 13:00 UTC, finestra 1 giorno = 26 dicembre 00:00 fino a 27 dicembre 00:00 esclusiva.
Non è una probabilità di tocco nelle prossime 24 ore immediatamente dall'emissione. Si rinuncia al giorno in cui si emette per evitare che una parte della finestra sia già nota.
Con soli dati giornalieri non si può risolvere la sequenza dei tocchi o valutare correttamente finestre arbitrarie intraday.

La chiave immutabile è versione/mercato/inizio finestra UTC: un tentativo ripetuto non pubblica una seconda previsione. 
La cattura, la verifica, l'emissione effettiva, la chiusura di riferimento e la finestra sono distinti; se l'origine è futura, incompleta o obsoleta, oppure l'emissione supera l'inizio della finestra, il comando si ferma.
Questo vale a prescindere dal fuso orario locale e dall'ora legale. Se il trigger locale 02:00 viene saltato o duplicato, non inventare un'emissione arretrata: verificare la giornata UTC, effettuare un solo tentativo valido dopo la chiusura, ed eventualmente saltare.
Il processo di pubblicazione su GitHub deve verificare il vero istante di emissione/pubblicazione e terminare prima dell'inizio finestra. Non attribuire valore prospettico a un file pubblicato tardivamente.

## Metodo, congelamento e prova cronologica

Modello principale fisso: **FREQ**, frequenza di superamento storico del livello espresso come distanza logaritmica dal prezzo origine.
Per ogni origine storica, si misura l'estremo della finestra (dopo il giorno di gap), usando un insieme identico di origini per tutti gli orizzonti e i due lati: occorrono quindi anche 90 giorni futuri completi per includere un'origine.
Stima smussata (successi + 0,5)/(campioni + 1), per evitare probabilità esattamente 0 o 1 con campioni finiti.
La stessa distribuzione cumulativa e lo stesso insieme di origini per ogni orizzonte garantiscono monotonia in livello e orizzonte: a parità di lato e origine la probabilità non cresce allontanandosi dal riferimento e non diminuisce allungando la finestra; i punti senza supporto restano null (non sono zero).
Si considera un secondo metodo **VOL30**, con le distanze logaritmiche divise per la volatilità RMS dei 30 rendimenti completamente noti al momento dell'origine; floor 0,001. 
Non si usa alcuna serie macro, sentiment, indicatore o altro mercato senza prova incrementale. 
VOL30 è solo un confronto diagnostico storico: **questa versione emette esclusivamente FREQ come baseline di ricerca**, anche nel caso in cui VOL30 superi lo screening. 
Il modello e la griglia non si scelgono dopo aver visto i risultati del periodo successivo al cutoff.

- Esportazione di addestramento troncata fisicamente dalla fonte al 07/12/2025 (ultima data di **apertura** della candela; ultima chiusura 08/12/2025 00:00 UTC).
- Primo giorno 18/08/2011; 5.226 candele; hash SHA-256 dei cinque campi UTC OHLC originali, LF: `4b7841fdb89eacc9700e9f2ca2ed6f35c7a068f0151347de2e1ffb7a8c677b47`.
- Prova walk-forward su origini dal 01/01/2019, con esclusione rigorosa di origini il cui esito a 90 giorni non sia già noto alla chiusura di riferimento. Anche i risultati finali della prova sono limitati all'esportazione troncata. Nessun input successivo usato per il congelamento o lo screening.
- Vengono riportati Brier, log loss, probabilità media, frequenza osservata, errore di calibrazione assoluto, numero di origini e successi/insuccessi separatamente per due lati, dieci distanze e sette orizzonti. Per ogni cella si riportano anche origini con finestre disgiunte (distanziate h+1 giorni). Finestre disgiunte non dimostrano indipendenza statistica: regimi possono persistere.
- Si astiene se entrambe le celle di griglia adiacenti non sono supportate: almeno 20 origini disgiunte, almeno 3 successi e 3 insuccessi fra esse, scarto calibrato ≤ 15 punti percentuali sia su tutte le origini sia su quelle disgiunte. Questi sono controlli di qualità minimi, non garanzie di accuratezza. Nessuna extrapolazione oltre griglia.
- Per le stime pubblicabili si conserva un intervallo Wilson descrittivo al 95% della frequenza nel sottocampione storico a finestre disgiunte (gap + massimo orizzonte). Non è un intervallo di confidenza per la vera probabilità in futuro, né un intervallo di previsione del prezzo. Volatilità e livelli del mercato possono cambiare.

### Prima prova storica, 25 dicembre 2026

Il test ha usato la sola esportazione approvata sopra. 2.442 origini walk-forward per cella, non tutte indipendenti. Brier medio descrittivo sulle 20 celle di ciascun orizzonte, non una garanzia per il singolo livello:
 
| Giorni | Finestre disgiunte | Celle FREQ con supporto su 20 | Brier FREQ | Brier VOL30 |
|---:|---:|---:|---:|---:|
| 1 | 1.221 | 14 | 0,09262 | 0,09089 |
| 3 | 611 | 15 | 0,09919 | 0,09712 |
| 7 | 306 | 16 | 0,10736 | 0,10538 |
| 14 | 163 | 18 | 0,11871 | 0,11667 |
| 30 | 79 | 18 | 0,13690 | 0,13531 |
| 60 | 41 | 17 | 0,15274 | 0,15054 |
| 90 | 27 | 14 | 0,15593 | 0,15373 |

VOL30 non supera lo screening globale predefinito; non viene promosso. 
Le differenze aggregate non provano miglioramenti affidabili, specialmente sui 60–90 giorni. 
Dati e risultati di anni già ripetutamente studiati; la prova su storia ricostruita non è la verifica prospettica.
Il confronto giornaliero del modello principale FREQ contro il suo benchmark FREQ è per costruzione identico: serve ad avviare un archivio di base, non a dimostrare vantaggio. 
Una versione futura può introdurre un candidato congelato, in parallelo e su finestre identiche, dopo sufficiente evidenza prospettica.

## Input e diritti: nessuno scaricamento implicito

La CLI non effettua richieste di rete, non legge CSV del repository per default e non apre dati dell'holdout per la scelta del modello.
L'operatore deve fornire un'esportazione fuori dal repo, autorizzata per **ricerca non commerciale con soli risultati derivati**, e un manifest di verifica riferito all'hash esatto dei byte canonici. 
Un'approvazione nel manifest non sostituisce la verifica indipendente della fonte. 
Dati Explore21 BTC/USD Bitstamp: [pagina prezzo e OHLC](https://charts.explore21.com/bitcoin-price), [data](https://charts.explore21.com/data), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
[Documentazione Bitstamp](https://www.bitstamp.net/api/): uso commerciale richiede accordo Data License; nessuna licenza commerciale upstream è stata verificata. Non ripubblicare file grezzi, non chiamare Bitstamp direttamente, non estendere a uso commerciale.
Il giorno di pubblicazione effettiva degli OHLC storici prima del 2026 non è provato: lo storico è ricostruito; il digest coincide con il registro V2 troncato ma non crea un vintage dell'epoca. 
Input prospettici invece richiedono cattura effettiva, hash, controllo dei diritti, data/ora UTC e verifica prima dell'emissione; si devono verificare nuovi termini e API nel tempo. 
Se un input cambia fonte, valuta, exchange, calendario, formato, digest, licenza, timestamp o è incompleto, stop; mai sostituire USD con USDT, mai usare il giorno ancora aperto.

Formato canonico CSV (solo i cinque campi, nell'ordine esatto, timestamp data di apertura UTC; tutte le date consecutive e OHLC coerenti):
```text
date,btc_open_usd,btc_high_usd,btc_low_usd,btc_close_usd
```

Campi manifest (valori specifici vanno verificati, non copiati per autorizzare un nuovo file):
- `source_id`, `provider`, `source_url`, `instrument:"BTC/USD"`, `currency:"USD"`, `exchange`, `bar_calendar:"UTC-1d"`, `date_label:"open-date"`.
- `purpose`: training / forecast / evaluation; `approval:"verified"`, `analysis_allowed:true`, `derived_publication_allowed:true`, `provider_rights_verified:true`, `upstream_commercial_rights_verified:false`, `use_scope:"noncommercial_derived_research"`.
- `license`, `attribution`, `rights_evidence`, `vintage_evidence`, `verified_by`, `captured_at_utc`, `verified_at_utc`, `sha256`, `first_open_date`, `last_open_date`, `rows`. Per training: `vintage_class:"historical_reconstructed"`, `physically_truncated_at_source:true`. Per forecast/evaluation: `vintage_class:"actual_capture"`, `vintage_verified:true`.
- La verifica dei diritti deve corrispondere al nuovo file, e la cattura dei dati non può precedere la chiusura della sua candela finale. Il manifest delle valutazioni deve identificare la vera cattura dell'estratto con i giorni maturati.

## Riproduzione e routine

Python 3.12 e NumPy. I comandi falliscono esplicitamente con codice 2 su input non ammessi.
```sh
python scripts/live_touch.py freeze --training /esterno/history.csv --training-manifest /esterno/history.json --spec /esterno/spec.json
python scripts/live_touch.py forecast --training /esterno/history.csv --training-manifest /esterno/history.json --current /esterno/recent.csv --current-manifest /esterno/recent.json --spec /esterno/spec.json --out analysis/live-touch
python scripts/live_touch.py score --realized /esterno/realized.csv --realized-manifest /esterno/realized.json --out analysis/live-touch
python scripts/live_touch.py weekly --out analysis/live-touch --report analysis/live-touch/reports/AAAA-MM-GG.json
python -m unittest discover -s tests -p test_live_touch.py -v
```
Il congelamento registra hash di codice, manifest e training, politica e metriche. Non ricongelare in modo silenzioso: modifica di codice o specifica impone nuova verifica/versione, non riscrittura dei file preesistenti.
`forecasts/touch-v1.0/AAAA-MM-GG.json` è identificato dal **giorno di inizio finestra**. Contiene l'hash della specifica, l'istante d'emissione e i campi per livello/orizzonte; per un retry identico ritorna il file originale. Input e output diversi per la stessa finestra sono un conflitto da verificare.
`outcomes/touch-v1.0/<forecast_id>-hNN.json` si crea soltanto a finestra completa. Un livello non supportato non entra nelle metriche. L'esito usa l'high/low della vera finestra, confrontato con la soglia immutabile (non ricalcola origine/soglia). Il primo vintage dell'esito non viene riscritto; eventuali revisioni vanno registrate separatamente con nuova evidenza, senza mescolarle con il primo punteggio. Il runner registra l'hash del file relativo.
Il report settimanale aggrega gli esiti disponibili, separando celle di livello assoluto e bin di distanza relativa, e raggruppando livelli dello stesso giorno prima di calcolare media e finestre disgiunte. È una valutazione cumulativa effettiva, **non** un altro backtest né un sistema di riaddestramento automatico. Non promuovere in base a un singolo esito; eventuale candidato futuro deve essere congelato e testato su periodi nuovi e comparabili.

## Test e limiti

Otto test sintetici: gap escluso, soglie esatte, monotonia, orologi UTC/DST, astensione e specifica, blocco delle fonti non ammesse, esiti maturi/immaturi e immutabilità, aggregazione senza duplicazione. I prezzi sintetici non sono dati di mercato. 
Il comando freeze è stato eseguito separatamente sull'esportazione reale autorizzata e troncata, senza consultare dati successivi per scelta del modello.
Prima di dichiarare l'operatività occorrono ancora verifica della fonte corrente e del primo snapshot, test dell'integrazione con la pubblicazione, monitoraggio dei mancati aggiornamenti e verifica dei punteggi veramente prospettici. 
Per 180/365 giorni non si emettono probabilità nella versione corrente: campioni disgiunti limitati e insufficiente evidenza.
