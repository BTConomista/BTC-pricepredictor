# Variabili esterne

Generato da `scripts/download_external.py` (elenco delle serie in `scripts/external_catalog.py`).
Rilanciare lo script per aggiornare; `--only fred,yahoo,...` per scaricare solo alcune fonti.

`catalog.csv` contiene una riga per serie: fonte, file, categoria, descrizione, frequenza, prima e ultima data, numero di righe.

## Aggiornamento quotidiano dei dati

Il controllo quotidiano è pianificato fuori da GitHub. Gli script di download del repository sono riutilizzati dove possibile; questo repository non avvia il controllo tramite GitHub Actions. I download verificati restano in una copia di lavoro separata: la pianificazione non fa commit o push dei CSV.

1. **Rileggere il perimetro a ogni esecuzione.** Usare il ramo principale e registrare il commit di riferimento; confrontare [l'inventario](../INVENTARIO.md), [il catalogo](catalog.csv) e i file presenti in `data/`, inclusi [i dati BTC](../btc/). Non usare una lista fissa presa il giorno prima. Se, per esempio, entra la dominance, iniziare a controllarla dal primo giro utile senza aspettare una modifica alla pianificazione.
2. **Controllare tutte le serie già raccolte.** Il perimetro include M2 e liquidità, CPI, immobiliare, oro, prezzi e altre serie di mercato, on-chain, calendari e versioni storiche già presenti. Riutilizzare le fonti e gli script documentati (anche [ALFRED](../../scripts/download_alfred.py)); preferire download incrementali quando disponibili. Frequenza del controllo e frequenza della fonte sono diverse: un dato mensile non deve cambiare ogni giorno.
3. **Registrare un esito per serie.** Distinguere *dato nuovo o revisione scaricata*, *nessuna nuova pubblicazione verificata* e *fonte non verificata o in errore*. Conservare l'ultimo file valido se il download non riesce. Nel riepilogo indicare il totale inventariato, la copertura effettiva, le eccezioni e l'ultima data utile per le fonti rimaste indietro.
4. **Validare prima di usare.** Controllare duplicati, buchi e candele ancora aperte. Tenere separate la data di riferimento e la disponibilità effettiva (`available_at`), preservare prime uscite e revisioni e rilanciare [i controlli point-in-time](../../scripts/check_point_in_time.py). Non sovrascrivere una versione storica con l'ultima revisione né colmare una mancata pubblicazione con dati inventati.

## Fonti candidate: aspettative sui tassi USA

L'obiettivo è misurare il **cambiamento delle aspettative** sulla politica monetaria, non il livello del tasso già in vigore. Tenere separati serie giornaliere di aspettative, sorprese durante gli annunci e tassi osservati.

| Fonte | Che cosa misura | Copertura verificata / uso |
|---|---|---|
| [Atlanta Fed – Market Probability Tracker](https://www.atlantafed.org/research-and-data/data/market-probability-tracker) · [XLSX](https://www.atlantafed.org/-/media/Project/Atlanta/FRBA/Documents/research-and-data/data/market-probability-tracker/mpt_histdata.xlsx) | Distribuzioni implicite nelle opzioni CME sul SOFR a tre mesi, per data di osservazione e finestra futura | File verificato: 29/03/2023–09/12/2026. Candidato giornaliero: foglio `DATA`, campo `Rate: mean` in punti base. È SOFR atteso, non Fed Funds atteso; la media implicita non è una previsione certa né una probabilità fisica. |
| [San Francisco Fed – USMPD](https://www.frbsf.org/research-and-insights/data-and-indicators/us-monetary-policy-event-study-database/) · [XLSX](https://www.frbsf.org/wp-content/uploads/USMPD.xlsx) | Variazioni intraday di futures Fed Funds (`FF1`–`FF6`), altre scadenze e sorprese `MP1`/`MP2`, in punti percentuali | Il foglio `Statements` inizia il 04/02/1994; versione verificata aggiornata il 30/10/2026. Adatto allo studio degli eventi FOMC, non a ricostruire livelli giornalieri. Non sommare `Monetary Events` con i fogli che lo compongono. |
| [CME – Fed Funds Futures](https://www.cmegroup.com/markets/interest-rates/stirs/30-day-federal-fund/specs.html) · [DataMine](https://www.cmegroup.com/datamine.html) | Prezzi di regolamento per ciascun contratto mensile: tasso medio implicito del mese = `100 - prezzo` | Fonte diretta per la curva Fed Funds. Lo storico completo delle singole scadenze e i diritti di redistribuzione non sono stati verificati per una fonte gratuita; l'archivio CME è offerto in licenza. Non acquistato e non incluso. Un future continuo di prima scadenza non sostituisce la curva a tre e sei mesi. |

**Primo test giornaliero.** Nel file Atlanta mantenere `date`, `reference_start`, `target_range`, `field`, `value`. Selezionare `Rate: mean` e calcolare la variazione tra due osservazioni sullo **stesso** `reference_start` prima di scegliere le finestre più vicine a tre e sei mesi. Esprimere la variazione in punti base; non usare un cambio di contratto come se fosse una revisione delle aspettative. Non trascinare l'ultima variazione nei giorni senza osservazioni. La data di osservazione non certifica l'orario di pubblicazione: l’uso predittivo resta escluso dal caricatore fino a una regola di disponibilità verificata e allineata in UTC.

**Studio FOMC separato.** Misurare la reazione di BTC nella finestra coerente con l'evento e, se si testa il rendimento successivo, farlo partire *dopo* la fine della finestra che produce la sorpresa. Convertire gli orari con il fuso indicato dalla fonte; non assegnare la sorpresa alla mezzanotte del giorno dell'annuncio.

Fonti scaricate e ispezionate il 10 dicembre 2026. I file originali non sono ripubblicati qui: prima di aggiungere copie o serie derivate pubbliche occorre verificare le condizioni di riuso. Non è stato eseguito un backtest.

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
  - CPI: entro il 20 del mese successivo;
  - PIL: 4 mesi dopo l'inizio del trimestre.

  Anche qui, durante le chiusure del governo, margine di 10 settimane.
- **On-chain, stablecoin, Fear & Greed, Wikipedia**: giorno successivo. **Geopolitical Risk**: 7 giorni (il file viene aggiornato settimanalmente). **Fasi lunari**: note in anticipo.

### Stato delle serie (`pit_status` nel catalogo)

- **`ok` (277)**: regola di disponibilità definita e dato non rivisto (prezzi di mercato, tassi, on-chain di base, COT).
  - Attenzione: tranne il COT 2026, le regole sono *stime prudenti* dei ritardi di pubblicazione, non date di uscita verificate una per una.
- **`serve_vintage` (70)**: serie FRED **riviste dopo la prima pubblicazione** (PIL, payrolls, CPI destagionalizzato, produzione industriale, M2, NFCI, ecc.). Il valore scaricato oggi non è quello noto all'epoca. Vanno sostituite con i *vintage* di ALFRED, che danno anche la data di pubblicazione esatta (richiede una chiave API FRED, gratuita). **Non usarle per addestrare finché non lo facciamo.**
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

## Contenuto (376 serie)

Elenco completo, serie per serie e per area: [`data/INVENTARIO.md`](../INVENTARIO.md) (generato da `scripts/make_inventory.py`).

- **FRED (122 serie)**:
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
- **Date di pubblicazione dei dati macro**, per allineare correttamente CPI, payrolls, ecc. (ALFRED/FRED vintage).
- **M2 delle altre banche centrali** (BCE, BoJ, PBoC) per l'M2 globale; capitalizzazione azionaria mondiale (World Bank, annuale).
