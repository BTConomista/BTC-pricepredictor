# Variabili esterne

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

- **CFTC (COT)**: venerdì alle 15:30 ET dopo il martedì di riferimento. Se tra mercoledì e venerdì cade una festività federale, slitta al lunedì successivo. La regola coincide con tutte le 52 uscite del calendario ufficiale CFTC 2026.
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
- **CPI, CPI core, payrolls, disoccupazione, salari orari, M2** e le serie dello stesso comunicato (CPI abitazione, prezzo dell'elettricità): **data e ora reali della prima uscita**, prese dalle versioni ALFRED (`SAME_RELEASE` in `point_in_time.py`).
  - Prima si usava "entro il 20 del mese successivo" per il CPI: confrontata con le uscite reali 2005–2026, la regola era **in anticipo in 10 mesi su 261, fino a 6 giorni** (es. CPI di gennaio 2015, uscito il 26 febbraio).
  - Per le serie senza versioni ALFRED (PPI e mesi non coperti) la regola di riserva è ora il 27 del mese successivo: mai in anticipo sulle uscite reali del CPI.
  - `check_point_in_time.py` ripete il confronto regola contro uscita reale a ogni esecuzione.

  Anche qui, durante le chiusure del governo, margine di 10 settimane.
- **On-chain, stablecoin, Fear & Greed, Wikipedia**: giorno successivo. **Geopolitical Risk**: 7 giorni (il file viene aggiornato settimanalmente). **Fasi lunari**: note in anticipo.

### Stato delle serie (`pit_status` nel catalogo)

- **`ok` (277)**: regola di disponibilità definita e dato non rivisto (prezzi di mercato, tassi, on-chain di base, COT).
  - Attenzione: tranne il COT 2026 e le serie con data di uscita ALFRED, le regole sono *stime prudenti* dei ritardi di pubblicazione, non date di uscita verificate una per una.
- **`serve_vintage` (70)**: serie FRED **riviste dopo la prima pubblicazione** (PIL, payrolls, CPI destagionalizzato, produzione industriale, M2, NFCI, ecc.). Il valore scaricato oggi non è quello noto all'epoca. Vanno sostituite con i *vintage* di ALFRED, che danno anche la data di pubblicazione esatta (scaricabili senza chiave API). **Fatto per CPI, CPI core, M2 e payrolls** (sezione seguente); le altre **non vanno usate per addestrare** finché non si scaricano le loro versioni.
- **`rivista_senza_vintage` (21)**: serie riviste da fonti che non conservano le versioni passate (Coin Metrics, DefiLlama, Geopolitical Risk, macchie solari). Utilizzabili con cautela, sapendo che il passato può essere stato ritoccato.
- **`vintage` (4)**: tabelle di tutte le versioni pubblicate di CPI, CPI core, M2 e payrolls (ALFRED). Non si uniscono con `asof()` (l'ultima riga pubblicata può essere la revisione di un mese vecchio): si usa `as_known_at()`, che per ogni istante ricostruisce la serie come era nota allora.
- **`rischio_hindsight` (4)**: serie ricostruite col senno di poi. Sono i flussi da e verso gli exchange e i BTC sugli exchange di Coin Metrics (gli indirizzi degli exchange vengono identificati in seguito e applicati all'indietro) e il TVL della DeFi (protocolli aggiunti e riempiti a ritroso). **Da escludere dall'addestramento** o da sostituire con dati raccolti in tempo reale.

Controlli automatici (da rilanciare dopo ogni download): `python scripts/check_point_in_time.py`.

## Versioni storiche (vintage ALFRED)

`scripts/download_alfred.py` scarica tutte le versioni pubblicate dal 2004 di CPI, CPI core, M2 e payrolls (nessuna chiave API; massimo 12 versioni per richiesta).

- `alfred/<ID>_vintages.csv`: una riga per ogni prima pubblicazione o revisione, con tre campi: periodo di riferimento (`date`), istante di pubblicazione (`available_at`, ora del comunicato in UTC), valore di quella versione (`value`).
- `alfred/<ID>_first_release.csv`: solo la prima pubblicazione di ogni mese. È `ok`: si usa con `load_pit()` e `asof()`.
- `as_known_at(file, istanti)`: per ogni istante, il mese più recente già pubblicato e il valore di 12 mesi prima **nella versione nota allora**, per calcolare variazioni annue senza senno di poi.

Quanto contano le revisioni (dal 2005 al 2025):
- CPI e CPI core: la variazione annua cambia di pochi centesimi di punto (al massimo 0,3).
- M2: in mediana 0,3 punti sulla variazione annua, fino a 1,7.
- Payrolls: la variazione mensile viene rivista in mediana di 70.000 occupati, fino a 1,4 milioni.
- Il CPI di ottobre 2025 non è mai stato pubblicato (chiusura del governo): manca anche nelle versioni.

## Aggiornamento quotidiano dei dati

Il controllo quotidiano è pianificato **fuori da GitHub**: niente GitHub Actions in questo repository.

- Riusa gli script di download del repository dove possibile.
- I download verificati restano in una copia di lavoro separata: la pianificazione **non fa commit né push dei CSV**.

A ogni esecuzione, quattro passi.

1. **Rileggere il perimetro.**
   - Partire dal ramo di default del repository (oggi `claude/market-data-brainstorm-aui21l`: non esiste un ramo `main`) e registrare il commit usato.
   - Confrontare [l'inventario](../INVENTARIO.md), [il catalogo](catalog.csv) e i file presenti in `data/`, compresi [i dati BTC](../btc/).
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
   - Non sovrascrivere una versione storica con l'ultima revisione, né colmare una pubblicazione mancata con dati inventati.

### Archivio giornaliero: derivati, ETF e versioni crypto

Dal **11 dicembre 2026** il controllo quotidiano comprende anche un archivio separato per le fonti che hanno finestre corte o riscrivono lo storico. [Lo script](../../scripts/collect_btc_priority.py) salva le risposte originali: non sostituisce i downloader esistenti, non modifica il catalogo e non carica dati su GitHub.

- **Funding e open interest BTC perpetui.** [Binance](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History): `BTCUSDT`, funding pubblicato e open interest a 5 minuti (ultime 500 osservazioni, finestre sovrapposte). [OKX](https://www.okx.com/docs-v5/en/): `BTC-USDT-SWAP`, storico recente del funding e un'istantanea dell'open interest. Conservare le unità originali e non sommare BTC, contratti e controvalori; distinguere USD da USDT. Le metriche recenti e l'[archivio Binance](https://github.com/binance/binance-public-data) sono fonti distinte.
- **Liquidazioni.** [Kraken Pro](https://support.kraken.com/articles/analytics-widgets-on-kraken-pro), perpetual `PF_XBTUSD`: rileggere tre giorni UTC chiusi di barre orarie `liquidation-volume`. È il volume del solo strumento su Kraken, non il totale di mercato né un feed di singoli eventi. Non assumere l'unità di misura o la composizione long/short dalla risposta numerica. Uno zero esplicito del fornitore è diverso da un'ora mancante. Altri exchange richiedono una fonte storica verificata o un processo continuo (per esempio [il WebSocket di Bybit](https://bybit-exchange.github.io/docs/v5/websocket/public/all-liquidation)); un prelievo al giorno non ricostruisce un flusso live.
- **ETF spot BTC USA.** [The Commoner Bitcoin ETF Tracker by TFTC](https://www.tftc.io/bitcoin-etf-flows/methodology), via [JSON CC BY 4.0](https://www.tftc.io/bitcoin-etf-flows/data.json): totale e dettaglio per fondo quando disponibili. La data è quella della seduta USA, non l'ora di pubblicazione. Conservare separatamente annuncio e versione vista, accettare revisioni solo in un nuovo snapshot, non trasformare i fondi non riportati o le sedute non ancora pubblicate in zeri.
- **Copie delle serie revisionabili.** CoinMarketCap: storico globale da cui deriva la dominance, a blocchi annuali. Coin Metrics Community: le metriche BTC già previste dal catalogo e `CapMrktCurUSD` di ETH. DefiLlama: stablecoin totali, USDT, USDC e TVL globale. Conservare i valori mancanti e non trattare ETH o stablecoin assenti come quota zero nel calcolo della dominance delle altcoin.

Per ripetere la raccolta (Python 3.10+ e `curl`, nessuna chiave):

```sh
python3 scripts/collect_btc_priority.py --out /percorso/privato/btc-priority
```

Ogni esecuzione produce un ZIP distinto con risposte, `manifest.json`, timestamp UTC per risposta e hash SHA-256. Conservare il primo file valido e aggiungere copie successive senza sovrascrivere. `captured` indica che la risposta è stata archiviata, non che siano usciti dati nuovi o che tutta la storia sia completa. Confrontare per fonte, strumento e data dell'osservazione; registrare a parte revisioni, paginazione incompleta e buchi. Per un backtest non rendere disponibile una revisione prima dell'ora in cui è stata acquisita, salvo una prova indipendente della sua disponibilità. Le copie private non entrano ancora nel caricatore point-in-time. Prima di pubblicare dati grezzi o derivati, verificare i diritti di riuso delle singole fonti.

## Contenuto (376 serie)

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
- **Blockchain.com (14 serie)**: hashrate, difficulty, ricavi dei miner, fee, transazioni, indirizzi, mempool, supply, dal 2009.
- **Coin Metrics (16 serie)**: indirizzi attivi, MVRV, flussi da e verso gli exchange, BTC sugli exchange, emissione, hashrate.
- **DefiLlama (4 serie)**: capitalizzazione stablecoin (totale, USDT, USDC), TVL della DeFi.
- **Alternative.me**: Crypto Fear & Greed Index (dal 2018).
- **CFTC (24 serie)**: report COT settimanali con **open interest** e posizioni per categoria di operatore.
  - Finanziari (asset manager, hedge fund, dealer): BTC, Micro BTC, Ether, S&P 500, Nasdaq 100, VIX, Treasury 2/5/10/30 anni, Dollar Index, euro, yen, sterlina, franco svizzero.
  - Materie prime (produttori, swap dealer, managed money): oro, argento, rame, platino, WTI, gas naturale, mais, grano, soia.
- **Altri**:
  - Geopolitical Risk Index giornaliero;
  - fallimenti bancari USA (FDIC);
  - visualizzazioni Wikipedia ("Bitcoin" in inglese e italiano, "Cryptocurrency");
  - statistiche della Lightning Network.
- **Placebo**: macchie solari e fasi lunari (vedi sezione 8.9 del README principale).

## Limiti e buchi noti

- **Open interest giornaliero e volumi totali dei futures**: non gratuiti. L'open interest è settimanale (COT); il volume Yahoo dei futures è quello del solo contratto continuo (front month), non del totale delle scadenze.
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

- **Derivati crypto**: funding rate, open interest e long/short ratio di Binance (archivio pubblico, dal 2020); DVOL di Deribit (dal 2021).
- **Grayscale GBTC**: premio/sconto sul NAV (2015–2024). Si calcola dal prezzo di GBTC e dai BTC per quota.
- **Flussi giornalieri degli ETF spot BTC.**
- **M2 globale** dalle banche centrali.
- **Elettricità ad alta frequenza**: prezzi ERCOT (Texas), EIA (chiave gratuita); meteo Texas (NOAA).
- **Attenzione**: Google Trends, volume di notizie GDELT.
- **Polymarket**: storico delle probabilità dei mercati su BTC e sugli eventi macro.
- **Archivio datato di eventi**: regolamentazione, hack, fallimenti, vendite governative, ecc. (sezioni 8.2–8.5 del README principale). Va costruito a mano.
- **Versioni e date di pubblicazione delle altre serie macro** (ALFRED): PCE, PIL, jobless claims, produzione industriale, vendite al dettaglio. Fatto per CPI, CPI core, M2 e payrolls; disoccupazione e salari orari usano già la data dei payrolls.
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
