# Variabili esterne

> **Correzione del 25/12/2026 — branch dei backtest.** Le istruzioni storiche di download e gli stati `ok` sotto non autorizzano l'uso dei dati nei modelli. Il caricatore blocca ora esplicitamente le fonti in quarantena e le dipendenze, indipendentemente dallo stato PIT. Le serie ufficiali sono candidate, non approvate automaticamente: servono diritti, export fisicamente pre-cutoff, hash, disponibilità e versioni verificati. Non eseguire i vecchi runner o i downloader non validati. Vedi [audit fonti e revisioni](../../analysis/source-vintage-audit/README.md) e [inventario dei soli metadati](../../analysis/source-vintage-audit/catalog-metadata.json). Le routine quotidiane separate e touch-v1.0 non sono cambiate.

Generato da `scripts/download_external.py` (elenco delle serie in `scripts/external_catalog.py`).
Rilanciare lo script per aggiornare; `--only fred,yahoo,...` per scaricare solo alcune fonti.

`catalog.csv` contiene una riga per serie: fonte, file, categoria, descrizione, frequenza, prima e ultima data, numero di righe.

## Convenzioni

- Colonna `date` in UTC (formato `YYYY-MM-DD`).
- Serie FRED, Blockchain.com, Coin Metrics, DefiLlama: colonna `value`.
- Yahoo: `open, high, low, close, volume, adj_close` (giornaliero).
- **Finestra: dal 2005** per tutte le serie, anche se l'analisi parte dal 2010. I 5 anni in più servono a calcolare già nel 2010 variazioni annue, medie mobili lunghe e z-score. Le serie on-chain partono dal 2009.
- **`date` è la data di riferimento, NON il giorno in cui il dato era noto.** Per addestrare e fare backtest si usa solo `available_at` (vedi sotto).

## Point-in-time: quando ogni dato era disponibile

**Non usare il catalogo per addestrare modelli senza passare da `scripts/point_in_time.py`.**

Il caricatore è **restrittivo per default (fail-closed)**:

- `load_pit()` accetta solo serie con `pit_status = ok`. Il CPI, i payrolls e le altre serie riviste o ricostruite a posteriori fanno **fallire** il caricamento con un errore, non un semplice avviso.
- Anche una serie assente dal catalogo viene rifiutata.
- Per l'esplorazione si può sbloccare esplicitamente un altro stato (`allow={...}`). Anche così `asof()` la rifiuta, a meno di ripetere lo stesso permesso.
- `asof()` rifiuta anche i DataFrame letti direttamente dal CSV invece che con `load_pit()`.
- `adj_close` di Yahoo viene scartato, perché i suoi livelli passati vengono ricalcolati a ogni dividendo.

Test: `python -m pytest tests/`.

```python
from point_in_time import load_pit, asof
df = load_pit("cftc/cot_cme_bitcoin.csv")     # aggiunge/legge available_at (UTC)
X = asof(df, decision_times, ["lev_money_positions_short"])  # solo valori già pubblicati
```

Come si calcola `available_at`:

- **CFTC (COT)**: fino all'8/12/2026, venerdì alle 15:30 ET dopo il martedì di riferimento; se tra mercoledì e venerdì cade una festività federale, slitta al lunedì successivo.
  - **Dal 14/12/2026 il report esce due volte a settimana** ([comunicato CFTC 9336-26](https://www.cftc.gov/PressRoom/PressReleases/9336-26)): posizioni del lunedì il mercoledì, posizioni del mercoledì il venerdì, sempre alle 15:30 ET. Il ritardo scende da tre a due giorni.
  - La regola coincide con il [calendario ufficiale](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm): 50 uscite settimanali del 2026 e 21 uscite del nuovo formato fino a febbraio 2027. Il calendario non prevede un'uscita per le posizioni del 23/12/2026.
  - **Attenzione ai confronti**: una differenza tra due righe consecutive non è più una variazione settimanale. Confrontare righe a circa 7 giorni di distanza.
  - Durante le chiusure del governo USA (ottobre 2013, dicembre 2018–gennaio 2019, ottobre–novembre 2025) i report sono usciti in ritardo, con un calendario di recupero. Lì il dato è reso disponibile solo a recupero concluso (`release_uncertain = True`): verificato per il 2025, prudente per gli anni precedenti.
- **Yahoo**:
  - `date` è la data della seduta **locale**. Prima era la data UTC dell'apertura, che per Sydney in estate australe cadeva il giorno prima e anticipava di un giorno l'ASX 200.
  - `available_at` è la chiusura della borsa locale più 15 minuti; per i futures la fine della sessione CME (17:00 ET); per valute e crypto la fine della giornata.
  - Le sedute non ancora chiuse non vengono salvate.
- **FRED**: regole di pubblicazione per serie (in `FRED_RULES`), sempre prudenti. Alcuni esempi:
  - tassi e spread: giorno lavorativo successivo;
  - cambi H.10: lunedì della settimana dopo, perché la Fed li pubblica una volta a settimana;
  - petrolio e gas EIA: mercoledì della settimana dopo;
  - bilancio Fed: giovedì 16:30 ET;
  - jobless claims: giovedì successivo;
  - PIL: 4 mesi dopo l'inizio del trimestre.
- **Serie con versioni ALFRED** (CPI, CPI core, payrolls, disoccupazione, M2, PCE, PCE core, PIL reale, jobless claims, produzione industriale, vendite al dettaglio) e le serie dello stesso comunicato (CPI abitazione, prezzo dell'elettricità, salari orari, risparmio delle famiglie, PIL nominale): **data reale della prima uscita** presa da ALFRED (`SAME_RELEASE` in `point_in_time.py`), con l'**ora assegnata** per serie (vedi la sezione sulle versioni).
  - Cambia solo *quando* il dato era noto, non il *valore*: il CSV FRED contiene i valori rivisti di oggi e resta `serve_vintage`. **Per i backtest si usano i file `alfred/`** (prima uscita o `as_known_at()`), non il CSV FRED con le date corrette.
  - Prima si usava "entro il 20 del mese successivo" per il CPI: confrontata con le uscite reali 2005–2026, la regola era **in anticipo in 10 mesi su 261, fino a 6 giorni** (es. CPI di gennaio 2015, uscito il 26 febbraio).
  - Per le serie senza versioni ALFRED (PPI e mesi non coperti) la regola di riserva è ora il 27 del mese successivo: mai in anticipo sulle uscite reali del CPI.
  - `check_point_in_time.py` ripete il confronto regola contro uscita reale a ogni esecuzione, per tutte le 11 serie. Correzioni nate da questo confronto:
    - PCE: entro il 4 del secondo mese dopo, alle 10:00 (prima: il 1°, alle 08:30; in anticipo in 50 mesi su 262, quasi sempre di ore o pochi giorni);
    - PIL: alle 10:00 invece delle 08:30;
    - chiusure del governo: per le statistiche mensili il recupero è durato molto più di 10 settimane. Margine portato al 01/05/2019 (chiusura 2018–19: PCE di febbraio 2019 uscito il 29 aprile) e al 15/04/2026 (chiusura 2025: PCE di febbraio 2026 uscito il 9 aprile).
  - Eccezione nota: ad ALFRED manca la versione dei claims del 22/03/2018. Lì la data ALFRED è in ritardo di una settimana (prudente): la data ALFRED è il giorno in cui FRED ha registrato la versione, di norma ma non sempre il giorno del comunicato.

  Per le serie settimanali, durante le chiusure del governo, margine di 10 settimane.
- **On-chain, stablecoin, Fear & Greed, Wikipedia**: giorno successivo. **Geopolitical Risk**: 7 giorni (il file viene aggiornato settimanalmente). **Fasi lunari**: note in anticipo.

### Stato delle serie (`pit_status` nel catalogo)

- **`ok` (342)**: regola di disponibilità definita e dato non rivisto (prezzi di mercato, tassi, on-chain di base, COT, funding e open interest di Binance, prime uscite ALFRED).
  - Attenzione: tranne il COT 2026 e le serie con data di uscita ALFRED, le regole sono *stime prudenti* dei ritardi di pubblicazione, non date di uscita verificate una per una.
- **`serve_vintage` (70)**: serie FRED **riviste dopo la prima pubblicazione** (PIL, payrolls, CPI destagionalizzato, produzione industriale, M2, NFCI, ecc.). Il valore scaricato oggi non è quello noto all'epoca. Vanno sostituite con i *vintage* di ALFRED, che danno anche la data di pubblicazione esatta (scaricabili senza chiave API). **Fatto per 11 serie** (sezione seguente); le altre **non vanno usate per addestrare** finché non si scaricano le loro versioni.
- **`rivista_senza_vintage` (40)**: serie riviste da fonti che non conservano le versioni passate (Coin Metrics, DefiLlama, Geopolitical Risk, TIC, BEA, Census, H.6, HICP, macchie solari). Dal 22/12/2026 le revisioni delle fonti ufficiali si conservano in [`revisioni.csv`](#registro-delle-revisioni). Utilizzabili con cautela, sapendo che il passato può essere stato ritoccato.
- **`vintage` (11)**: tabelle di tutte le versioni pubblicate delle 11 serie ALFRED. Non si uniscono con `asof()` (l'ultima riga pubblicata può essere la revisione di un mese vecchio): si usa `as_known_at()`, che per ogni istante ricostruisce la serie come era nota allora.
- **`rischio_hindsight` (4)**: serie ricostruite col senno di poi. Sono i flussi da e verso gli exchange e i BTC sugli exchange di Coin Metrics (gli indirizzi degli exchange vengono identificati in seguito e applicati all'indietro) e il TVL della DeFi (protocolli aggiunti e riempiti a ritroso). **Da escludere dall'addestramento** o da sostituire con dati raccolti in tempo reale.

Controlli automatici (da rilanciare dopo ogni download): `python scripts/check_point_in_time.py`.

## Versioni storiche (vintage ALFRED)

`scripts/download_alfred.py` scarica tutte le versioni pubblicate dal 2004 di 11 serie macro USA (nessuna chiave API; massimo 12 versioni per richiesta): CPI, CPI core, payrolls, disoccupazione, M2, PCE, PCE core, PIL reale (trimestrale), jobless claims (settimanali), produzione industriale, vendite al dettaglio.

- `alfred/<ID>_vintages.csv`: una riga per ogni prima pubblicazione o revisione. Campi: periodo di riferimento (`date`), istante di pubblicazione (`available_at`, UTC), valore di quella versione (`value`), giorno della versione (`vintage`), `release_time_verified`.
- `alfred/<ID>_first_release.csv`: solo la prima pubblicazione di ogni periodo. È `ok`: si usa con `load_pit()` e `asof()`.
- `as_known_at(file, istanti, lags)`: per ogni istante, il periodo più recente già pubblicato e i valori di `lags` periodi prima **nella versione nota allora**, per calcolare variazioni senza senno di poi. I ritardi sono in periodi della serie: per la variazione annua 12 (mensili), 4 (PIL), 52 (claims).

**Data verificata, ora assegnata.** Le due cose vanno tenute distinte.
- La **data** viene da ALFRED: è il giorno in cui FRED ha registrato la versione, di norma il giorno del comunicato (controllato sul CPI: per esempio gennaio 2015 uscito il 26 febbraio).
- L'**ora** non viene da ALFRED: è l'orario abituale del comunicato, **assegnato per serie** (`ALFRED_RELEASE_TIME` in `point_in_time.py`), non verificato uscita per uscita. Per questo ogni riga ha `release_time_verified = False`.
  - 08:30 ET: CPI, CPI core, payrolls, disoccupazione, jobless claims, vendite al dettaglio.
  - 09:15 ET: produzione industriale (Fed G.17).
  - 10:00 ET: PCE, PCE core, PIL. Il comunicato BEA esce di norma alle 08:30: 10:00 è una scelta prudente.
  - 16:30 ET: M2. Il comunicato H.6 usciva il giovedì alle 16:30 fino al 2021, poi alle 13:00: 16:30 è prudente.
- **Decisioni giornaliere alle 00:00 UTC**: l'ora non cambia nulla, perché tutte queste serie escono entro le 16:30 ET, prima della mezzanotte UTC.
- **Test intraday (4h)**: l'ora conta. Finché non è verificata uscita per uscita si usa `load_pit(..., unverified_time="end_of_day")` (o lo stesso argomento in `as_known_at()`): il dato diventa noto alla mezzanotte di New York del giorno di uscita.

Quanto contano le revisioni (dal 2005 al 2025):
- CPI e CPI core: la variazione annua cambia di pochi centesimi di punto (al massimo 0,3).
- M2: in mediana 0,3 punti sulla variazione annua, fino a 1,7.
- Payrolls: la variazione mensile viene rivista in mediana di 70.000 occupati, fino a 1,4 milioni.
- Disoccupazione: quasi mai (in mediana 0, al massimo 0,2 punti).
- PCE e PCE core: la variazione annua in mediana di 0,12–0,13 punti, fino a 1,1.
- **PIL reale**: la crescita trimestrale annualizzata in mediana di **1 punto**, nel 10% dei casi oltre 2,1, fino a 4,9. È la serie più rivista.
- Produzione industriale e vendite al dettaglio: la variazione mensile in mediana di 0,26 e 0,33 punti, fino a 2,3 e 2,7.
- Jobless claims: in mediana 5.000 richieste a settimana, fino a 700.000 (2020, fattori stagionali ricalcolati).
- **Jobless claims dal 28/05/2009**: ALFRED non ha versioni precedenti. Le settimane 2005–2009 sono nella tabella delle versioni come note da quella data, ma non hanno una "prima uscita".
- Il CPI di ottobre 2025 non è mai stato pubblicato (chiusura del governo): manca anche nelle versioni.

## Aggiornamento quotidiano dei dati

Il controllo quotidiano è pianificato **fuori da GitHub**: niente GitHub Actions in questo repository.

- Riusa gli script di download del repository dove possibile.
- I download verificati restano in una copia di lavoro separata: la pianificazione **non fa commit né push dei CSV**.

**Installazione**: `pip install -r requirements.txt`.

**Un solo comando per tutti gli script**: `python scripts/daily_update.py` (opzioni `--only`, `--skip`, `--archive-out <cartella privata>` per l'archivio grezzo).

**Da eseguire OGNI GIORNO** (dal 15/12/2026). Diverse fonti nuove non conservano lo storico: catena opzioni e futures Deribit, finestre di 1-6 mesi di OKX, dettaglio orario di Polymarket (circa un mese). Un giorno saltato è perso. Passi predefiniti, in ordine:
- `public_macro`: aste del Tesoro, TIC, Fed H.10/H.6, M2 BCE, NOAA, EIA-861M, orari BEA, calendario BTC (pubblici, in questo repository);
- `official`: liquidità della Fed, TGA, reverse repo, SOFR ed EFFR, curve del Tesoro, PCE, PIL, vendite, cantieri, BCE, gas, Wikimedia (pubblici, vedi [Fonti aggiunte il 22/12/2026](#fonti-aggiunte-il-22122026));
- `external`: i gruppi di `download_external.py` con riuso verificato (CFTC, NY Fed SCE, calendario FOMC, FDIC, Geopolitical Risk Index in CC BY) e la fase lunare calcolata;
- `binance_extra`, `deribit`, `crypto_markets`, `polymarket`, `private_macro`, `private_flows`: dati **privati** (vedi [l'elenco](../PRIVATE_DATASETS.md));
- `features`: variabili derivate dai dati privati (premi Coinbase e kimchi, basis, IV-RV, volatilità e ATR, Puell, hashprice, drawdown);
- `timeframes`, `indicators`, `inventory`: altri timeframe, indicatori BTC, catalogo e inventario;
- `freshness`: [controllo di aggiornamento](../../reports/data-freshness/) di tutti i file, pubblici e privati;
- `checks`: controlli point-in-time e test.

**Dal 25/12/2026 girano di norma anche**, per decisione del proprietario del repository: `markets` (FRED, Yahoo, Coin Metrics, DefiLlama, CoinMarketCap, BCE e Bundesbank, capitalizzazioni), `alfred` (solo le versioni uscite dopo l'ultima salvata), `btc` (candele delle piattaforme), `binance` (copia pubblica), `intraday` (Yahoo orario). Restano fuori Blockchain.com, ferma alla fonte, e i file aggiornati a parte dal processo di pubblicazione (Fear & Greed, Wikipedia, MoF, debito USA).

Ogni passo gira da solo: se uno fallisce, gli altri proseguono. Il download orario conserva il file precedente se il ticker fallisce. Il riepilogo separa gli orari Yahoo verificati senza dati nuovi da quelli non verificati; per le altre serie indica se il file è cambiato, perché un file invariato non dimostra che la fonte sia stata interrogata. Elenca anche le serie giornaliere ferme da più di 7 giorni.

A ogni esecuzione, quattro passi.

1. **Rileggere il perimetro.**
   - Partire dal ramo di default del repository (oggi `claude/market-data-brainstorm-aui21l`: non esiste un ramo `main`) e registrare il commit usato.
   - Confrontare [l'inventario](../INVENTARIO.md), [il catalogo](catalog.csv) e i file presenti in `data/`, compresi [i dati BTC](../btc/).
   - Includere il [catalogo dei timeframe](timeframes/catalog.csv): le candele Yahoo 1h sono fonti, gli aggregati 4h/1d/1w/1M si ricalcolano. Contarli separatamente.
   - Non usare una lista fissa presa il giorno prima: una serie nuova (per esempio la dominance) si controlla dal primo giro utile, senza modificare la pianificazione.
2. **Controllare tutte le serie già raccolte.**
   - Perimetro: M2 e liquidità, CPI, immobiliare, oro, prezzi e altre serie di mercato, on-chain, calendari, versioni storiche.
   - Riusare fonti e script documentati, compreso [ALFRED](../../scripts/download_alfred.py); preferire i download incrementali.
   - Frequenza del controllo e frequenza della fonte sono cose diverse: un dato mensile non deve cambiare ogni giorno.
3. **Registrare un esito per serie**, uno di tre:
   - *dato nuovo o revisione scaricata*;
   - *nessuna nuova pubblicazione verificata*;
   - *fonte non verificata o in errore*: si conserva l'ultimo file valido.

   Nel riepilogo: totale inventariato, copertura effettiva, eccezioni, ultima data utile delle fonti rimaste indietro.
4. **Validare prima di usare.**
   - Controllare duplicati, buchi e candele ancora aperte.
   - Tenere separate data di riferimento e disponibilità effettiva (`available_at`); conservare prime uscite e revisioni.
   - Rilanciare [i controlli point-in-time](../../scripts/check_point_in_time.py).
   - Non sovrascrivere una versione storica con l'ultima revisione, né colmare una pubblicazione mancata con dati inventati. Per le fonti scritte da `write_public` il valore sostituito finisce in [`revisioni.csv`](#registro-delle-revisioni).

### Archivio giornaliero: derivati, ETF e versioni crypto

Dal **11 dicembre 2026** il controllo quotidiano comprende anche un archivio separato per le fonti che hanno finestre corte o riscrivono lo storico. [Lo script](../../scripts/collect_btc_priority.py) salva le risposte originali: non sostituisce i downloader esistenti, non modifica il catalogo e non carica dati su GitHub.

- **Funding e open interest BTC perpetui.** [Binance](https://github.com/binance/binance-public-data), `BTCUSDT`, dall'**archivio pubblico** `data.binance.vision`, non dall'API:
  - l'API di Binance risponde **451** (paese non ammesso) da alcuni paesi, compresi i server cloud negli USA; l'archivio no. Provato dal server cloud l'11/12/2026: API 451, archivio regolare;
  - ogni giorno si salvano gli ultimi tre giorni UTC chiusi (open interest e rapporti long/short a 5 minuti, premium index a 1 minuto) e il funding ufficiale dell'ultimo mese chiuso, ciascuno verificato con il suo `CHECKSUM` sha256;
  - il file di ieri può uscire con qualche ora di ritardo: in quel caso l'esito è `not_published_yet`, non un errore. Lo stesso vale per il funding mensile nei primi 5 giorni del mese;
  - l'API resta disponibile con `--binance-api`, solo da un paese in cui Binance la consente.

  [OKX](https://www.okx.com/docs-v5/en/): `BTC-USDT-SWAP`, storico recente del funding e un'istantanea dell'open interest (raggiungibile anche dal server cloud). Conservare le unità originali e non sommare BTC, contratti e controvalori; distinguere USD da USDT. Le metriche recenti e l'[archivio Binance](https://github.com/binance/binance-public-data) sono fonti distinte.
- **Liquidazioni.** [Kraken Pro](https://support.kraken.com/articles/analytics-widgets-on-kraken-pro), perpetual `PF_XBTUSD`: rileggere tre giorni UTC chiusi di barre orarie `liquidation-volume`. È il volume del solo strumento su Kraken, non il totale di mercato né un feed di singoli eventi. L'API non dichiara l'unità: è coerente con BTC, perché in tutte le 41.673 ore scaricate dal 03/2022 al 22/12/2026 non supera mai il volume scambiato in BTC. La composizione long/short non è indicata. Uno zero esplicito del fornitore è diverso da un'ora mancante. Altri exchange richiedono una fonte storica verificata o un processo continuo (per esempio [il WebSocket di Bybit](https://bybit-exchange.github.io/docs/v5/websocket/public/all-liquidation)); un prelievo al giorno non ricostruisce un flusso live.
- **ETF spot BTC USA.** [The Commoner Bitcoin ETF Tracker by TFTC](https://www.tftc.io/bitcoin-etf-flows/methodology), via [JSON](https://www.tftc.io/bitcoin-etf-flows/data.json): totale e dettaglio per fondo quando disponibili. **La licenza CC BY 4.0 copre solo i totali calcolati, i testi e i grafici di TFTC**: flussi per fondo e patrimonio sono di SoSoValue e Farside e restano soggetti alle loro condizioni, quindi i dati restano privati (`download_private_flows.py`). Nei giorni di borsa chiusa la fonte scrive zero: quelle righe si scartano. La data è quella della seduta USA, non l'ora di pubblicazione. Conservare separatamente annuncio e versione vista, accettare revisioni solo in un nuovo snapshot, non trasformare i fondi non riportati o le sedute non ancora pubblicate in zeri.
- **Copie delle serie revisionabili.** CoinMarketCap: storico globale da cui deriva la dominance, a blocchi annuali. Coin Metrics Community: le metriche BTC già previste dal catalogo e `CapMrktCurUSD` di ETH. DefiLlama: stablecoin totali, USDT, USDC e TVL globale. Conservare i valori mancanti e non trattare ETH o stablecoin assenti come quota zero nel calcolo della dominance delle altcoin.

Per ripetere la raccolta (Python 3.10+ e `curl`, nessuna chiave):

```sh
python3 scripts/collect_btc_priority.py --out /percorso/privato/btc-priority
```

Ogni esecuzione produce un ZIP distinto con risposte, `manifest.json`, timestamp UTC per risposta e hash SHA-256. Conservare il primo file valido e aggiungere copie successive senza sovrascrivere. `captured` indica che la risposta è stata archiviata, non che siano usciti dati nuovi o che tutta la storia sia completa. Confrontare per fonte, strumento e data dell'osservazione; registrare a parte revisioni, paginazione incompleta e buchi. Per un backtest non rendere disponibile una revisione prima dell'ora in cui è stata acquisita, salvo una prova indipendente della sua disponibilità. Le copie dell'archivio ZIP non entrano nel caricatore point-in-time; i dati privati con catalogo (`data/private/catalog.csv`) sì, con il prefisso `private/` e lo stesso controllo fail-closed. Prima di pubblicare dati grezzi o derivati, verificare i diritti di riuso delle singole fonti.

## Fonti aggiunte il 15/12/2026

Script `scripts/download_public_macro.py`: solo enti pubblici con riuso verificato (governo federale USA, pubblico dominio; BCE con attribuzione "Source: ECB statistics"). `available_at` è calcolato al download e scritto nel file; dove l'ora di uscita non è verificata c'è `release_time_verified = False` e la regola è prudente.

- `treasurydirect/auctions.csv`: aste del Tesoro USA dal 2005, un'asta per riga: bid-to-cover, rendimenti, quote di primary dealer, diretti e indiretti. Esito disponibile 15 minuti dopo la chiusura delle offerte competitive (11:30 o 13:00 ET).
- `tic/slt_{totale,giappone,cina}.csv`: titoli USA a lungo termine detenuti da non residenti, consistenze e acquisti netti, dal 2020-01 (file corrente del TIC). Disponibili il 25 del secondo mese dopo, ora non verificata.
- `fed_board/h10_*.csv`: cambi H.10 (fonte primaria dei DEX* di FRED) e indici del dollaro; stessa regola di FRED (lunedì dopo la settimana, 16:15 ET). Le medie mensili hanno `date` = inizio mese e disponibilità calcolata dalla fine del mese.
- `fed_board/h6_*.csv`: M1 e M2 USA (H.6), destagionalizzati e grezzi; disponibili l'ultimo giorno del mese dopo, prudente. Valori rivisti senza vintage: `rivista_senza_vintage`.
- `ecb_bsi/m2_area_euro.csv`: M2 dell'area euro (BCE), milioni di euro; disponibile il 7 del secondo mese dopo, prudente.
- `noaa/texas_temperature.csv`: temperature di 5 stazioni in Texas e gradi-giorno di raffrescamento; disponibili 10 giorni dopo (ritardo osservato di GHCN-Daily: 9 giorni).
- `eia_861m/texas_electricity_price.csv`: prezzo medio dell'elettricità in Texas per settore; ultimi mesi preliminari.
- `eventi/bea_release_times.csv`: orari ufficiali dei comunicati BEA dal calendario ICS (08:30 ET verificato; `ALFRED_RELEASE_TIME` assegna 10:00 a PCE e PIL, più prudente: resta così).
- `eventi/calendario_btc.csv`: scadenze opzioni Deribit (ultimo venerdì, 08:00 UTC) e futures CME (ultimo venerdì lavorativo a Londra e negli USA, 16:00 di Londra: Venerdì Santo e Natale anticipano), fine mese e trimestre, chiusure della borsa USA, halving. Stessa convenzione di `fomc_meetings.csv`: `available_at` = istante dell'evento; la colonna `noto_dal` dice da quando è noto (28 giorni prima, prudente; halving all'istante).
- `eventi/giorni_dal_halving.csv`: giorni dall'ultimo halving a fine giornata ed epoca.

Non aggiunti al repository e perché: Atlanta Fed MPT (licenza solo personale), SF Fed USMPD (dati di mercato di terzi), M2 della Banca del Giappone (riuso commerciale con permesso), prezzi ERCOT (condizioni non verificate), dati di exchange e derivati, Polymarket: tutti in [dati privati](../PRIVATE_DATASETS.md). Non raccolti: flussi ETF dagli emittenti, premio GBTC e basis CME (servono Yahoo o dati con diritti di terzi), serie ALFRED aggiuntive e M2 globale da FRED (policy FRED), Google Trends (solo export manuale), BLS (403 dal server cloud), BitMEX e Farside (403).

## Fonti aggiunte il 22/12/2026

Script `scripts/download_official_sources.py`: 25 file da fonti ufficiali con riuso verificato. Sostituiscono molte serie FRED e Yahoo ferme per policy, e ne aggiungono di nuove. I file FRED restano come archivio. `available_at` è scritto nel file e `release_time_verified = False`: la regola è prudente, non un'ora certificata.

**Liquidità**
- `fed_board/h41_liquidita.csv`: H.4.1 della Fed, livelli del **mercoledì** in milioni di USD: attivo totale, Treasury, MBS, prestiti, discount window, repo, riserve, TGA, reverse repo, e `net_liquidity = attivo − TGA − ON RRP` (calcolo nostro). Le serie FRED `WTREGEN` e `WRESBAL` sono invece **medie settimanali**: non sono intercambiabili.
- `treasury_fiscale/tga_giornaliero.csv`: saldo del TGA ogni giorno lavorativo dal 03/10/2005. Il rapporto ha cambiato formato tre volte: lo script le ricompone in una serie sola.
- `treasury_fiscale/buybacks.csv` (un'operazione per riga) e `deficit_mensile.csv` (dal 03/2015).
- `nyfed_mercati/reverse_repo.csv`, `repo.csv`, `soma.csv`: operazioni giornaliere e portafoglio titoli della Fed.

**Tassi**
- `treasury_curve/nominale.csv`, `reale.csv`, `spread.csv`: curva completa, TIPS, spread e breakeven.
- `nyfed_mercati/effr.csv` (con la fascia obiettivo) e `sofr.csv` (dal 04/2018), con percentili e volumi.
- `nyfed_modelli/acm_term_premium.csv`: term premium ACM. È un **modello diverso** da `THREEFYTP10` di FRED (Kim-Wright), con livelli anche molto lontani. Ristimato ogni volta su tutto lo storico.
- `ecb_politica/tassi_bce.csv`: tassi ufficiali della BCE; `eurosistema_attivo.csv`: bilancio settimanale.

**Economia reale e inflazione**
- `bea_nipa/pce_redditi.csv` e `pil.csv`; `census/vendite_dettaglio.csv` ed `edilizia.csv`; `fed_board/g17_produzione.csv`; `ecb_politica/hicp.csv`; `nyfed_modelli/gscpi.csv`. Tutti rivisti: `rivista_senza_vintage`, rifiutati per default. Per i backtest restano i file `alfred/`.

**Energia e attenzione**
- `eia_gas/stoccaggi.csv`: stoccaggi settimanali di gas USA dal 2010.
- `wikimedia/bitcoin_10_lingue.csv` e `temi_inglese.csv`: visualizzazioni dal 07/2015.

**CFTC**: 7 contratti in più: Micro Ether, Solana e XRP del CME, Nano Bitcoin perp style di Coinbase Derivatives, Russell 2000, SOFR 3 mesi, Fed Funds.

**Verifica contro FRED** (22/12/2026, sulle date in comune). Differenza zero: curva nominale e reale (5.485 giorni), EFFR (5.508), SOFR (2.166), PCE e core PCE, risparmio, PIL, interessi federali, deficit, permessi di costruzione, tasso sui depositi e bilancio BCE, attivo della Fed. Differenze solo negli ultimi mesi, per revisioni uscite dopo l'ultimo download FRED: vendite al dettaglio, cantieri, produzione industriale. ON RRP: 9 giorni diversi su 3.357, 8 dei quali per meno di 1 miliardo.

**Attribuzioni richieste**
- NY Fed: © Federal Reserve Bank of New York. Content from the New York Fed subject to the Terms of Use at newyorkfed.org. The SOFR and EFFR data are subject to the Terms of Use posted at newyorkfed.org. The New York Fed is not responsible for publication of the SOFR and EFFR data by this repository, does not sanction or endorse any particular republication, and has no liability for your use. SOFR usa dati forniti in licenza da DTCC Solutions LLC.
- BCE: Source: ECB statistics.
- Geopolitical Risk Index: Dario Caldara e Matteo Iacoviello, CC BY.

### Registro delle revisioni

`revisioni.csv`: quando una fonte cambia un valore già salvato, il CSV della serie prende il valore nuovo e qui resta quello vecchio (`file`, `date`, `key`, `column`, `old_value`, `new_value`, `detected_at_utc`). Prima il valore precedente andava perso (restava solo nella storia di git).

- Vale per le fonti scritte da `write_public` (`download_public_macro.py` e `download_official_sources.py`) e per il Geopolitical Risk, esclusi i modelli ristimati per intero (term premium ACM, GSCPI).
- `detected_at_utc` è quando **noi** abbiamo visto la revisione, non quando è uscita: è un limite superiore prudente.
- Una riga che la fonte non restituisce più resta nel file: una risposta troncata non cancella lo storico.

## Altri timeframe (1h, 4h, 1d, 1w, 1M)

Ogni serie ha, dove i dati lo permettono, gli stessi timeframe dei prezzi BTC, con le stesse convenzioni: settimana dal lunedì 00:00 UTC, mese dal giorno 1, candele 4h allineate a 00, 04, 08, 12, 16, 20 UTC, solo periodi chiusi. File in `timeframes/<fonte>/<nome>_<tf>.csv`, elenco completo in [`timeframes/catalog.csv`](timeframes/catalog.csv) (899 file).

- **1h (138 file, raccolti)**: candele orarie Yahoo di tutti i ticker Yahoo (indici, futures, valute, ETF, azioni, crypto). `scripts/download_intraday.py`.
  - Yahoo dà le candele orarie solo per gli **ultimi 730 giorni**: oggi dal 12/12/2024. Lo script è incrementale e non riscrive mai le candele già salvate: **raccogliendo ogni giorno, lo storico cresce oltre i 730 giorni**. Un giorno saltato si recupera finché resta nella finestra di Yahoo.
  - Se Yahoo cambia una candela già salvata, si conserva quella vista per prima e la differenza viene contata.
  - `available_at` = fine della candela + 20 minuti (i prezzi gratuiti possono essere ritardati).
- **4h (138 file)**: dalle candele orarie. Ogni candela oraria va nella barra di 4 ore che contiene la sua **fine**: per esempio a New York la candela 15:30–16:30 UTC finisce nella barra 16–20, non in quella 12–16.
- **1w e 1M**: da ogni serie giornaliera (Yahoo, FRED, on-chain, stablecoin, tassi esteri, dominance, capitalizzazioni, …); 1M anche dalle settimanali (FRED, COT).
- **1d, 1w, 1M di Binance**: dal funding (8 ore) e dall'open interest (4 ore).

Come si aggrega (`scripts/build_timeframes.py`):
- candele: apertura del primo periodo, massimo, minimo, chiusura dell'ultimo, volume sommato;
- serie a valore singolo (es. tassi FRED): apertura, massimo, minimo e chiusura del valore nel periodo;
- altre colonne: ultimo valore; il funding è sommato (costo del periodo) e mediato;
- `n` = periodi inclusi; `available_at` = il più tardo fra la fine del periodo UTC e la disponibilità dei dati inclusi. Una barra 20–00 UTC non è utilizzabile alle 22:20. Prima i CSV segnavano la chiusura dell'ultima seduta (per esempio il venerdì sera per la settimana): un istante corretto per i dati contenuti, ma diverso dalla regola del caricatore. Dal 22/12/2026 i file seguono la regola del caricatore;
- l'ultimo periodo si salva solo se la serie lo copre fino in fondo. Se una fonte si ferma a metà settimana, quella settimana resta fuori;
- stato point-in-time: quello della serie di partenza (una serie rivista resta rivista). `load_pit()` legge questi file come gli altri.

Cosa non si può fare con dati gratuiti:
- **4h e 1h prima del 12/12/2024** per i mercati tradizionali: Yahoo non li dà. Esistono fonti con storico orario lungo (per esempio i prezzi CFD di un broker), ma sono quotazioni proprie del broker, non i prezzi di borsa, e hanno condizioni d'uso da verificare: non usate.
- **Timeframe intraday per serie giornaliere o più lente** (tassi FRED, on-chain, macro): il dato non esiste. Per una decisione a 4h si usa l'ultimo valore giornaliero già pubblicato (`asof()`).

## Contenuto (467 serie)

Elenco completo, serie per serie e per area: [`data/INVENTARIO.md`](../INVENTARIO.md) (generato da `scripts/make_inventory.py`).

- **FRED (133 serie)**:
  - curva Treasury completa e tassi reali (TIPS), breakeven e term premium;
  - liquidità: bilancio Fed, TGA, Reverse Repo, riserve, M2, bilanci BCE e BoJ;
  - inflazione, lavoro, crescita, fiducia, immobiliare, fiscale;
  - spread creditizi e indici di stress;
  - valute, petrolio, gas, carbone, uranio, rame, elettricità retail USA;
  - indici di incertezza; Nasdaq Composite;
  - PIL di area euro, Germania, Giappone, Regno Unito, Cina; debito/PIL (FMI) di USA, Giappone, Italia, Germania, Francia, Regno Unito, Cina; spesa USA per interessi; valore di mercato delle azioni USA (Fed Z.1).
- **Yahoo Finance (138 serie)**:
  - indici azionari USA ed esteri (Europa, Asia, America Latina), VIX, VVIX, SKEW, MOVE, DXY;
  - futures su metalli, energia e agricoltura;
  - valute, comprese quelle emergenti con forte adozione crypto;
  - ETF obbligazionari, ETF su oro e argento;
  - settori (tecnologia, banche regionali, semiconduttori, utility);
  - azioni legate a BTC, miner, produttori di ASIC, ETF su BTC, futures BTC del CME;
  - altre crypto;
  - grandi tecnologiche (Apple, Microsoft, Alphabet, Amazon, Meta, Broadcom, AMD, Oracle, Netflix, Intel, ASML, Samsung, SoftBank, Tencent, Alibaba);
  - futures su indici (S&P 500, Nasdaq 100, Dow, Russell 2000), Treasury (2, 5, 10, 30 anni), valute (euro, yen, sterlina), Ether.
- **Tassi esteri giornalieri (9 serie)**: curva AAA dell'area euro della BCE (2, 5, 10, 30 anni), Bund 10 anni (Bundesbank), JGB 2, 5, 10, 30 anni (Ministero delle Finanze giapponese).
- **Dominance** (`cmc_global/dominance.csv`, giornaliera dal 2013): capitalizzazione totale crypto (CoinMarketCap), di BTC, ETH (Coin Metrics), stablecoin (DefiLlama, dal 2017) e altcoin, con le quote in %. `rivista_senza_vintage`: CoinMarketCap può ricalcolare il passato senza conservare le versioni.
- **Aspettative**:
  - sondaggio della Fed di New York (dal 2013): inflazione attesa a 1 e 3 anni, prezzi delle case, probabilità di disoccupazione, tassi e borsa più alti, crescita del debito pubblico;
  - inflazione attesa della Fed di Cleveland (1, 2, 5, 10 anni) e attività attesa della Fed di Philadelphia (FRED);
  - immobiliare in più: vendite di case nuove, mesi di offerta, prezzo mediano, Case-Shiller destagionalizzato, CPI abitazione.
- **Calendario FOMC** (`eventi/fomc_meetings.csv`): giorno e ora di ogni comunicato delle riunioni programmate dal 2005 (le date future sono pubblicate in anticipo). Le date di uscita di CPI e payrolls sono nelle versioni ALFRED.
- **Tesoro USA**: debito federale giornaliero (Debt to the Penny): totale, detenuto dal pubblico, intragovernativo.
- **Capitalizzazioni (11 serie)**: Apple, Microsoft, Nvidia, Amazon, Tesla, Broadcom, Oracle, Netflix, AMD (azioni in circolazione dai documenti SEC, note dal giorno dopo il deposito, x prezzo non rettificato), oro (stima), Ether. BTC è già in CoinMarketCap e Coin Metrics.
- **Blockchain.com (15 serie)**: hashrate, difficulty, ricavi dei miner, fee, transazioni, indirizzi, mempool, supply, dal 2009.
- **Coin Metrics (16 serie)**: indirizzi attivi, MVRV, flussi da e verso gli exchange, BTC sugli exchange, emissione, hashrate.
- **DefiLlama (4 serie)**: capitalizzazione stablecoin (totale, USDT, USDC), TVL della DeFi.
- **Alternative.me**: Crypto Fear & Greed Index (dal 2018).
- **Binance (2 file, archivio pubblico `data.binance.vision`)**, perpetuo BTCUSDT (USDⓈ-M):
  - `funding_btcusdt.csv`: funding rate di ogni periodo di 8 ore, da gennaio 2020 fino a ieri, nessun periodo mancante. `date` = inizio del periodo, `available_at` = istante del regolamento.
    - Fino all'ultimo mese chiuso (7.578 periodi) è il **dato ufficiale**, dai file mensili.
    - Dopo, è **stimato** (`is_estimate = True`) dal premium index a 1 minuto dei file giornalieri, con la formula di Binance: media pesata del premium index nel periodo (pesi 1, 2, …, n), più la differenza dal tasso d'interesse dello 0,01% limitata a ±0,05%, il tutto entro ±0,3%.
    - Errore della stima sull'ultimo mese ufficiale: in mediana **0,015 punti base**, al massimo 0,15 (il funding tipico è 1 punto base). Lo script lo rimisura a ogni esecuzione e non stima se l'errore mediano supera 0,1 punti base.
    - Quando esce il file mensile, il valore ufficiale sostituisce la stima. Il caricatore point-in-time esclude per default sia le stime sia le barre aggregate che ne contengono almeno una.
  - `metrics_btcusdt_4h.csv`: open interest (in BTC e USD), rapporti long/short (conti e posizioni dei top trader, tutti i conti) e rapporto acquisti/vendite dei taker, in barre di 4 ore da settembre 2020 (13.744 barre).
    - Binance pubblica una fotografia ogni 5 minuti; ognuna è considerata nota 5 minuti dopo, e la barra usa l'ultima nota alla chiusura. `n_obs` conta le fotografie (48 se la barra è completa).
    - Scartate le fotografie con valori a zero (errori dell'archivio, per esempio il 07/03/2022). Mancano 2 barre (16/02/2024); i rapporti dei top trader mancano in circa 1.900 barre.
  - Ogni file scaricato è verificato con il suo checksum sha256. Script: `scripts/download_binance.py` (incrementale, con cache locale).
  - Archivio e raccolta giornaliera usano gli stessi file: il raccoglitore conserva le copie giornaliere, questo script ricostruisce le serie.
- **CFTC (31 serie)**: report COT (settimanali, due volte a settimana dal 14/12/2026) con **open interest** e posizioni per categoria di operatore.
  - Finanziari (asset manager, hedge fund, dealer): BTC, Micro BTC, Ether, Micro Ether, Solana, XRP, Nano Bitcoin perp di Coinbase, S&P 500, Nasdaq 100, Russell 2000, SOFR 3 mesi, Fed Funds, VIX, Treasury 2/5/10/30 anni, Dollar Index, euro, yen, sterlina, franco svizzero.
  - Materie prime (produttori, swap dealer, managed money): oro, argento, rame, platino, WTI, gas naturale, mais, grano, soia.
- **Altri**:
  - Geopolitical Risk Index giornaliero;
  - fallimenti bancari USA (FDIC);
  - visualizzazioni Wikipedia ("Bitcoin" in inglese e italiano, "Cryptocurrency");
  - statistiche della Lightning Network.
- **Placebo**: macchie solari e fasi lunari (vedi sezione 8.9 del README principale).

## Limiti e buchi noti

- **Errori nei valori**: [`reports/data-quality/`](../../reports/data-quality/) li elenca a ogni giro (`scripts/check_data_quality.py`), senza correggerli. I casi da conoscere:
  - `yahoo/CAN.csv` (Canaan): raggruppamento ADS **1 a 25** annunciato per il 4/12/2026 ([6-K](https://www.sec.gov/Archives/edgar/data/0001780652/000110465926124805/tm2629460d1_ex99-1.htm)), prezzi precedenti non rettificati. Il +1.839% del 4 dicembre è finto;
  - `yahoo/NGN_X.csv` e `yahoo/RUB_X.csv`: chiusure sbagliate dalla fonte (per esempio 1 invece di 199, 0,72 invece di 73). Da filtrare prima dell'uso;
  - futures su cereali e metalli prima del 2012, e molte valute: circa il 2–8% delle candele (23% per la naira) ha la chiusura fuori da minimo e massimo. Usare la chiusura, non ATR o ampiezza della candela.
- **Blockchain.com**: tre grafici danno più punti al giorno, che prima erano salvati senza l'ora: fino a 940.000 righe con date ripetute. Dal 22/12/2026 i file giornalieri hanno una riga al giorno, l'ultima.
  - Capitalizzazione e BTC in circolazione: un punto per blocco. Il dettaglio per blocco non si conserva: la prima segue il prezzo (disponibile orario in `data/btc/`), la seconda cresce del solo sussidio.
  - **Mempool**: una lettura ogni 15 minuti, e in un giorno tipico il massimo è 11 volte il minimo. `mempool-size_15m.csv` conserva tutte le letture con l'ora; `mempool-size.csv` ha l'ultima del giorno (`value`, 23:45 UTC) e la media (`value_mean`), da preferire.
  - Alla verifica del 22/12/2026 la fonte era ferma al 9/12.
- **Lightning Network**: il nostro ultimo dato è del 21/10/2026. Alla verifica del 22/12/2026 mempool.space non restituiva nulla per gli ultimi 3 mesi.

- **Open interest e funding**: gratuiti solo per Binance (sopra). Per il CME l'open interest è settimanale (COT); il volume Yahoo dei futures è quello del solo contratto continuo (front month), non del totale delle scadenze.
- **Limiti dell'archivio Binance**:
  - il funding ufficiale è in file mensili: per il mese in corso c'è solo la stima (sopra);
  - i file giornalieri escono il giorno dopo: niente dati della giornata in corso. Basta per studi e backtest; per un uso in tempo reale serve l'API, da un paese in cui Binance la consente;
  - l'API diretta (`fapi.binance.com`) dà solo gli ultimi 30 giorni di open interest e dai server cloud USA risponde 451: per questo l'[archivio giornaliero](#archivio-giornaliero-derivati-etf-e-versioni-crypto) usa l'archivio pubblico;
  - le **liquidazioni** nell'archivio esistono solo per i contratti coin-margined (BTCUSD_PERP, dal 25/06/2023 al 14/10/2024): troppo poco, non scaricate;
  - il perpetuo coin-margined ha il funding solo da luglio 2022 a giugno 2026 nell'archivio: non scaricato;
  - è un solo exchange: altri (Bybit, OKX, Deribit) andrebbero aggiunti per un open interest complessivo.
- **Capitalizzazioni mancanti**: Alphabet, Meta, Coinbase e Strategy hanno più classi di azioni e la SEC non fornisce il totale in forma semplice. L'oro è una **stima** (stock WGC interpolato, `rivista_senza_vintage`).
- **Rendimenti esteri**: BTP e altri titoli dell'area euro solo mensili (FRED, OCSE); gilt della BoE bloccati (403); nessuna fonte gratuita trovata per il decennale cinese.
- **PIL**: trimestrale, quindi ~60 osservazioni dal 2010: poca potenza statistica. Il PIL cinese su FRED si ferma al 2023. Tutti rivisti: `serve_vintage`.

- **Spread creditizi ICE BofA** (high yield, investment grade, emergenti): FRED ora fornisce solo gli ultimi 3 anni per limiti di licenza. Gli ETF creditizi (HYG, LQD, EMB) confrontati con un ETF Treasury possono segnalare stress, ma risentono anche di duration e tassi: **non ricostruiscono lo spread ICE**.
- **M2 di area euro, Giappone e Cina**: le serie su FRED si fermano tra il 2017 e il 2019. Per costruire l'M2 globale servono le fonti delle banche centrali (BCE Data Portal, BoJ, PBoC).
- **Economic Policy Uncertainty Cina e Giappone**: su FRED si fermano (2019, 2016). Le versioni aggiornate sono sul sito degli autori.
- **Bloomberg Commodity Index**: non disponibile gratis. L'ETF DBC segue un indice **diverso** (DBIQ Optimum Yield Diversified Commodity), con pesi e roll propri: è una variabile a sé, non un sostituto.
- **Indici e valute cinesi**: lo storico Yahoo del CSI 300 e dello yuan offshore non è disponibile.
  - L'ETF ASHR *cerca di replicare* il CSI 300, ma costi, tracking error e quotazione in orario USA lo rendono diverso dall'indice; esiste solo dal 2013.
  - USD/CNY (yuan onshore) non è lo yuan offshore CNH.
- **Regola sui proxy**: le serie sostitutive (colonne `proxy_of` e `proxy_note` del catalogo) restano variabili a sé. **Non vanno usate per prolungare o ricostruire artificialmente la serie originale**, né incollate a essa.
- **Bitfarms (BITF)**: nessun dato da Yahoo.
- **Crypto su Yahoo** (ETH, SOL, ecc.): solo dal novembre 2017. Per lo storico precedente usare CoinMarketCap.
- **Partenza tardiva per natura**: molte serie iniziano dopo il 2010 perché lo strumento non esisteva prima (ETF spot dal 2024, Coinbase in borsa dal 2021, Fear & Greed dal 2018, stablecoin dal 2017).

## Da raccogliere in una prossima tornata (fonti gratuite individuate o da verificare)

Già fatto, da questo elenco: DVOL, funding e open interest di altre piattaforme, volumi del perpetuo Binance, flussi ETF, M2 globale, prezzi ERCOT, meteo Texas, Polymarket (dati privati salvo il meteo).

Pronto, serve una chiave gratuita:
- **BLS** (CPI, payrolls, disoccupazione, salari dalla fonte primaria): senza chiave la quota è condivisa e risulta esaurita. Registrazione su [data.bls.gov/registrationEngine](https://data.bls.gov/registrationEngine/).
- **EIA**: elettricità oraria, scorte e prezzi del petrolio. I file .xls sono bloccati (403) dal server cloud, l'API no.

Provato e raggiungibile, senza chiave:
- **GDELT**: volume e tono delle notizie su Bitcoin dal 2017, riuso libero con citazione; massimo una richiesta ogni 5 secondi e risposte a volte interrotte.
- **World Bank, Pink Sheet**: 71 prezzi mensili di materie prime dal 1960; licenza CC BY 4.0 da confermare sulla pagina del dataset.
- **Census, vendite di case nuove** e **altre tabelle BEA**: stesso formato dei file già importati.
- **CFTC**: dollaro canadese e australiano, peso, real, Nikkei; perpetui su altre crypto di Coinbase Derivatives (storico corto, dal 2025-2026).

Da verificare o da costruire:
- **Grayscale GBTC**: premio/sconto sul NAV (2015–2024). Si calcola dal prezzo di GBTC e dai BTC per quota.
- **Attenzione**: Google Trends (solo export manuale).
- **Archivio datato di eventi**: regolamentazione, hack, fallimenti, vendite governative, ecc. (sezioni 8.2–8.5 del README principale). Va costruito a mano.
- **Versioni ALFRED di altre serie** riviste: salari orari, PPI, NFCI, vendite di case, ecc. Fatto per 11 serie.
- **Orari di uscita verificati** uscita per uscita (calendari storici di BLS, BEA, Fed), per i test intraday.
- **Aspettative sui tassi USA**: Atlanta Fed e SF Fed, vedi la sezione seguente.
- **M2 delle altre banche centrali** (BCE, BoJ, PBoC) per l'M2 globale; capitalizzazione azionaria mondiale (World Bank, annuale).

## Fonti candidate: aspettative sui tassi USA

Obiettivo: misurare il **cambiamento delle aspettative** sulla politica monetaria, non il livello del tasso già in vigore. Tre cose da tenere separate: serie giornaliere di aspettative, sorprese al momento degli annunci, tassi osservati.

- **Atlanta Fed, Market Probability Tracker** ([pagina](https://www.atlantafed.org/research-and-data/data/market-probability-tracker), [XLSX](https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/market-probability-tracker/mpt_histdata.xlsx)).
  - Cosa misura: distribuzioni implicite nelle opzioni CME sul SOFR a tre mesi, per data di osservazione e finestra futura.
  - Verificato: dal 29/03/2023 al 09/12/2026; fogli `LICENSE`, `DICTIONARY`, `DATA`.
  - Uso: candidato giornaliero, foglio `DATA`, campo `Rate: mean` in punti base.
  - Limiti: è il SOFR atteso, non il Fed Funds atteso. La media implicita non è una previsione certa né una probabilità fisica. Solo 3,7 anni di storia.
- **San Francisco Fed, US Monetary Policy Event-Study Database (USMPD)** ([pagina](https://www.frbsf.org/research-and-insights/data-and-indicators/us-monetary-policy-event-study-database/), [XLSX](https://www.frbsf.org/wp-content/uploads/USMPD.xlsx)).
  - Cosa misura: variazioni intraday dei futures Fed Funds (`FF1`–`FF6`), di altre scadenze e le sorprese `MP1`/`MP2`, in punti percentuali, orari di New York.
  - Verificato: il foglio `Statements` parte dal 04/02/1994; versione aggiornata il 30/10/2026. Altri fogli: `Press Conferences`, `Minutes`, `Monetary Events`.
  - Uso: studio degli eventi FOMC. Non serve a ricostruire livelli giornalieri.
  - Attenzione: `Monetary Events` è l'unione degli altri fogli, non va sommato con loro.
- **CME, futures sui Fed Funds a 30 giorni** ([specifiche](https://www.cmegroup.com/markets/interest-rates/stirs/30-day-federal-fund/specs.html), [DataMine](https://www.cmegroup.com/datamine.html)).
  - Cosa misura: prezzo di regolamento di ogni contratto mensile; tasso medio implicito del mese = `100 - prezzo`.
  - Fonte diretta della curva Fed Funds, ma lo storico completo delle singole scadenze è in licenza (DataMine) e i diritti di redistribuzione non sono verificati. Le pagine CME rifiutano le richieste automatiche (403).
  - Non acquistato e non incluso. Un future continuo di prima scadenza non sostituisce la curva a tre e sei mesi.

**Primo test giornaliero (Atlanta).**
- Tenere le colonne `date`, `reference_start`, `target_range`, `field`, `value`; selezionare `Rate: mean`.
- Calcolare la variazione tra due osservazioni dello **stesso** `reference_start`, poi scegliere le finestre più vicine a tre e sei mesi. Variazioni in punti base.
- Un cambio di contratto non è una revisione delle aspettative.
- Nei giorni senza osservazioni non trascinare l'ultima variazione.
- La data di osservazione non dice l'ora di pubblicazione: finché non c'è una regola di disponibilità verificata in UTC, il caricatore point-in-time non la ammette per usi predittivi.

**Studio FOMC separato (USMPD).**
- Misurare la reazione di BTC nella finestra dell'evento, convertendo gli orari di New York in UTC (orari dei comunicati già in `eventi/fomc_meetings.csv`).
- Se si studia il rendimento successivo, farlo partire *dopo* la fine della finestra che produce la sorpresa.
- Non assegnare la sorpresa alla mezzanotte del giorno dell'annuncio.

Fonti scaricate e ispezionate il 10/12/2026. I file originali non sono ripubblicati qui: prima di aggiungere copie o serie derivate in questo repository (pubblico) vanno verificate le condizioni di riuso. Nessun backtest eseguito.
