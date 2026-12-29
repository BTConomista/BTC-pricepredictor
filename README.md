# BTC Price Predictor

Progetto per costruire un modello di forecast del prezzo di Bitcoin (BTC) combinando dati **macro**, **cross-asset**, **micro (market microstructure)**, **fondamentali di Bitcoin (mining, energia, on-chain)**, **sentiment** e **analisi tecnica**, partendo da uno studio storico di come ciascuno di questi fattori ha influenzato BTC in passato.

> **Stato:** fase di brainstorming. Questo documento elenca *cosa* vogliamo monitorare e studiare, e *perché*.
> Le fonti dei dati (API, provider, scraping) verranno decise in una fase successiva.

> **Audit backtest, 23 dicembre 2026.** Il rapporto precedente e i suoi grafici/CSV rimangono archiviati come risultati esplorativi pre-correzione, non come risultati convalidati. Sono state introdotte correzioni a ritardi, dati mancanti, finestre, validazione e controllo degli input. Non si apre il precedente holdout né si rilancia lo storico con fonti non autorizzate: la pipeline si ferma se mancano esportazioni specifiche con diritti e disponibilità verificati. Vedi [protocollo ed errata](analysis/backtest_protocollo.md) e [piano dei backtest V2](analysis/backtest_proposte_v2.md).

---

## Indice

1. [Principi metodologici](#1-principi-metodologici)
2. [Orizzonti temporali e ciclo di Bitcoin](#2-orizzonti-temporali-e-ciclo-di-bitcoin)
3. [Macro](#3-macro)
4. [Altre asset class (cross-asset)](#4-altre-asset-class-cross-asset)
5. [Micro: struttura del mercato BTC](#5-micro-struttura-del-mercato-btc)
6. [Fondamentali di Bitcoin: mining, energia, on-chain](#6-fondamentali-di-bitcoin-mining-energia-on-chain)
7. [Sentiment e dati alternativi](#7-sentiment-e-dati-alternativi)
8. [Altri fattori: offerta, eventi, geopolitica, attenzione, calendario](#8-altri-fattori-offerta-eventi-geopolitica-attenzione-calendario)
9. [Analisi tecnica](#9-analisi-tecnica)
10. [Studio storico: cosa ha mosso BTC in passato](#10-studio-storico-cosa-ha-mosso-btc-in-passato)
11. [Priorità proposta](#11-priorità-proposta)
12. [Domande aperte e prossimi passi](#12-domande-aperte-e-prossimi-passi)

---

## 1. Principi metodologici

Prima ancora della lista dei dati, alcune regole che influenzano *quali* dati ha senso raccogliere e *come*.

- **L'orizzonte del forecast decide quali dati contano.** Su un orizzonte intraday (minuti/ore) domina la microstructure: order book, funding, liquidazioni. Su un orizzonte di settimane/mesi dominano liquidità globale, tassi reali, dollaro e cicli on-chain. Un dato macro mensile è quasi inutile per prevedere le prossime 4 ore, e viceversa.
- **Data di pubblicazione ≠ periodo di riferimento.** Il CPI di ottobre esce a metà novembre: nel dataset deve "esistere" solo dal giorno di pubblicazione, altrimenti il modello usa informazioni che nel passato non erano disponibili (*look-ahead bias*).
- **Point-in-time: ogni dato porta con sé l'istante in cui era disponibile (`available_at`).** Il backtest aggancia i dati solo tramite `available_at`, mai tramite la data di riferimento. Esempio: storicamente i report COT della CFTC fotografavano le posizioni del martedì e uscivano il venerdì alle 15:30 ET (con eccezioni di calendario). Dal 14/12/2026 è cambiata la frequenza: si deve verificare il calendario effettivo, non ancorare la posizione alla data di osservazione. Le regole sono in `scripts/point_in_time.py` e i controlli automatici in `scripts/check_point_in_time.py`. Il catalogo descrive lo stato della temporalità (`pit_status`), ma non certifica da solo diritti, completezza o autenticità del vintage; valgono anche i controlli al caricamento.
- **Revisioni dei dati.** GDP, payrolls e altri dati vengono rivisti più volte. Per un backtest onesto servono i *vintage* (il valore così come era noto in quella data), non solo il valore finale.
- **Frequenze miste.** Si va da tick/minuto (order book) a trimestrale (GDP). Serve una strategia di allineamento (forward-fill fino alla nuova release, modelli mixed-frequency, ecc.).
- **BTC è 24/7, le borse no.** Weekend e festività creano buchi nei dati tradizionali; i fusi orari (sessione Asia / Europa / USA) vanno gestiti esplicitamente.
- **Stazionarietà.** Lavorare su rendimenti, variazioni e spread più che su livelli assoluti: due serie che salgono entrambe nel tempo risultano "correlate" anche senza alcun legame (*spurious correlation*).
- **Fonti gratuite e diritti verificati.** Accesso gratuito o presenza nel repository non implicano permesso di riuso, pubblicazione o ricerca automatizzata/ML. FRED/ALFRED e Yahoo non sono ammessi al nuovo backtest; per exchange, vendor e dati on-chain con diritti o vintage non verificati vale la quarantena. Le serie già archiviate non vengono cancellate né interpretate come utilizzabili per default.
- **Periodo di verifica tenuto da parte (holdout).** Prima di ogni nuovo esperimento si fissa un cutoff e si separano fisicamente gli input di addestramento. Il cutoff del vecchio backtest era 08/12/2025, ma altri studi descrittivi del repository usavano date diverse. Per una conferma indipendente si registra un nuovo test prospettico; non si usa il vecchio holdout per scegliere i modelli.
- **Ridondanza e overfitting.** Molte variabili sono fortemente correlate tra loro (es. DAX e CAC 40). Più feature non significa modello migliore: servirà una fase di feature selection e validazione out-of-sample rigorosa.

---

## 2. Orizzonti temporali e ciclo di Bitcoin

### 2.1 Struttura a tre livelli

L'idea è non avere un unico modello, ma tre livelli che si parlano: il livello lungo non prevede un prezzo, ma dice **in che fase del ciclo siamo**; questa informazione diventa poi un input (o un filtro) per i modelli di medio e breve periodo. Un segnale rialzista a 4h ha un significato diverso a 6 mesi dall'halving rispetto a 6 mesi dopo il top del ciclo.

- **Lungo periodo (il ciclo):** l'orizzonte è la fine del ciclo in corso. Obiettivo: classificare la fase (accumulazione, espansione post-halving, euforia/top, bear market) e stimare quanto manca, in tempo e in prezzo, ai punti di svolta tipici. Non ha senso guardare oltre il ciclo corrente.
- **Medio periodo:** 1 settimana, e in prospettiva 1 mese.
- **Breve periodo:** 1 giorno e 4 ore.

### 2.2 Orizzonti da testare per primi

Distinzione utile: l'**orizzonte** è quanto avanti prevediamo; il **timeframe** è la durata della candela con cui guardiamo i dati. Si può prevedere la prossima settimana usando dati giornalieri.

- **1 day: il livello di riferimento con cui partire.** È il miglior compromesso: quasi tutte le fonti (macro, ETF, on-chain, derivati) hanno almeno frequenza giornaliera, il rumore è minore che a 4h e lo storico è ampio (dal 2014 circa 4.700 osservazioni).
- **1 week:** è l'orizzonte in cui macro, liquidità e flussi ETF dovrebbero contare di più. Limite: dal 2014 ci sono solo circa 670 candele settimanali, quindi il rischio di overfitting è alto e il modello deve restare semplice.
- **4 h:** tantissime osservazioni (circa 28.000 dal 2014) ma molto più rumore; qui contano soprattutto derivati e microstructure, il cui storico affidabile parte solo dal 2019–2020. Da affrontare dopo che il daily funziona.
- **Aggiunta proposta, 1 month:** fa da ponte tra il medio periodo e il ciclo, ed è il naturale livello per studiare la stagionalità mensile.
- **Più avanti, eventualmente, 1 h:** solo se i dati micro dimostrano di avere potere predittivo.

Dettagli pratici da fissare:

- **Chiusura delle candele:** daily alle 00:00 UTC (convenzione crypto), weekly domenica alle 00:00 UTC, 4h su 00/04/08/12/16/20 UTC. I dati tradizionali chiudono in orari diversi (es. 16:00 New York): va deciso come allinearli.
- **Gap del CME:** i futures CME non scambiano nel weekend, e i "gap" tra chiusura del venerdì e riapertura sono seguiti da molti trader.
- **Cosa prevedere ai vari orizzonti:** probabilmente rendimento o direzione per 1d/1w, ma anche **volatilità**, che è storicamente molto più prevedibile del rendimento.

### 2.3 Il ciclo: cosa dicono i dati

Le date principali dei cicli passati (date e prezzi indicativi):

- **Halving:** 28/11/2012, 09/07/2016, 11/05/2020, 20/04/2024. Il prossimo è atteso intorno a primavera 2028 (blocco 1.050.000).
- **Top di ciclo:** dicembre 2013 (~1.150 $), dicembre 2017 (~19.700 $), novembre 2021 (~69.000 $), ottobre 2025 (~126.000 $). Distanza dall'halving: circa 371, 526, 548, 534 giorni.
- **Minimi del bear market:** gennaio 2015 (~−86%), dicembre 2018 (~−84%), novembre 2022 (~−77%). Distanza dal top: circa 406, 363, 376 giorni.
- **Presidenziali USA:** novembre 2012, 2016, 2020, 2024.

Osservazioni critiche, da tenere presenti prima di costruirci sopra:

- **Campione minuscolo.** Abbiamo 3 cicli completi e uno in corso. Qualsiasi regolarità su 3–4 osservazioni può essere caso: è un'ipotesi da monitorare, non una legge.
- **Halving e presidenziali sono confusi statisticamente.** Finora ogni halving è caduto nello stesso anno delle presidenziali USA, quindi con i dati non si può distinguere quale dei due faccia cosa. L'ipotesi "l'halving dà l'impulso, le elezioni lo alimentano" è plausibile, ma non verificabile separatamente. L'intervallo tra halving si sta allungando verso 4 anni pieni (3,6 → 3,8 → 3,9 anni), quindi i due eventi resteranno allineati ancora a lungo (anche nel 2028).
- **Spiegazioni alternative da testare:**
  - **ciclo della liquidità globale** (espansioni e contrazioni dei bilanci delle banche centrali e del credito, con una periodicità non lontana dai 4 anni);
  - **ciclo dei tassi della Fed**;
  - **profezia autorealizzante**: molti partecipanti credono nel ciclo e si comportano di conseguenza.
- **L'impulso dell'halving si sta riducendo.** Dopo il 2024 l'emissione è di 450 BTC al giorno (3,125 BTC × circa 144 blocchi). In molti giorni gli ETF spot comprano più BTC di quanti ne vengano emessi: il peso relativo dell'offerta nuova è sempre più piccolo, e la domanda istituzionale pesa sempre di più.
- **Il ciclo 2024 ha già mostrato un'anomalia:** per la prima volta BTC ha fatto un nuovo massimo storico *prima* dell'halving (marzo 2024), spinto dai flussi ETF.
- **Rendimenti decrescenti:** ogni ciclo ha avuto un moltiplicatore dal minimo al massimo più basso del precedente, e drawdown più contenuti.
- **Test in corso:** se la regolarità storica si ripetesse, il minimo del bear market cadrebbe intorno a 12–13 mesi dopo il top di ottobre 2025, cioè circa fine 2026. Siamo esattamente nella finestra in cui l'ipotesi del ciclo viene messa alla prova.

### 2.4 Indicatori della fase del ciclo

Feature costruibili per dire al modello "dove siamo":

- giorni dall'ultimo halving e giorni al prossimo;
- giorni dall'ultimo massimo storico e drawdown dal massimo;
- rapporto tra prezzo e medie di lungo periodo (200 settimane, realized price);
- metriche on-chain di ciclo (MVRV, Puell Multiple, quota di supply dei Long-Term Holder; vedi sezione 6);
- **ciclo sovrapposto:** prezzo normalizzato e allineato al giorno dell'halving (o al minimo del bear market), per confrontare il ciclo attuale con quelli passati.

### 2.5 Stagionalità

- **Mensile:** rendimento medio e mediano per mese, e percentuale di mesi positivi (es. il cosiddetto "Uptober" e la debolezza di settembre).
- **Per anno del ciclo:** anno dell'halving, anno successivo, anno del bear, anno di accumulazione. Confronto con il *ciclo presidenziale* noto nell'azionario USA (dove storicamente il terzo anno del mandato è il più forte).
- **Settimanale:** giorno della settimana, weekend vs giorni lavorativi.
- **Intraday:** ora del giorno, sessione Asia / Europa / USA, apertura di Wall Street.
- **Attorno agli eventi:** scadenze delle opzioni, FOMC, CPI, fine trimestre (ribilanciamenti).
- **Attenzione:** con 12 mesi × 12 anni ogni media mensile si basa su circa 12 osservazioni; testando molte stagionalità, qualcuna risulterà "significativa" per caso. Serve guardare anche la mediana e la dispersione, non solo la media.

### 2.6 Dati storici di BTC

- **Prezzo giornaliero** dal 2010 (i dati 2010–2013 vengono quasi solo da Mt. Gox e sono poco affidabili).
- **Prezzo intraday (minuto/ora)** dal 2013–2014 circa sui principali exchange (Bitstamp, Coinbase, Kraken).
- **Problema del wash trading:** molti exchange hanno gonfiato i volumi in passato; meglio usare un insieme ristretto di exchange affidabili.
- **Dati on-chain completi dal 2009:** sono tutti nella blockchain. Gestendo un **nostro nodo Bitcoin** potremmo calcolare in autonomia hashrate, difficulty, fee, flussi, età dei coin e metriche di valutazione, senza dipendere da provider a pagamento.

---

## 3. Macro

### 3.1 Perimetro geografico

- **USA** come area principale: il dollaro è la valuta di riferimento di BTC, la Fed guida la liquidità globale e i flussi degli ETF spot sono quotati negli USA.
- **Estensione proposta:** G7 + area euro + Cina.
  - Nota: il G8 non esiste più dal 2014 (esclusione della Russia); oggi si parla di **G7** (USA, Canada, UK, Francia, Germania, Italia, Giappone).
  - La **Cina** va inclusa anche se non è nel G7: è la seconda economia mondiale e la PBoC è uno dei principali motori della liquidità globale.
  - Il **Giappone** è importante per un motivo specifico: lo yen è la valuta di finanziamento del *carry trade*, e un suo unwind (es. agosto 2024) colpisce tutti gli asset rischiosi, BTC compreso.
- Per i paesi non-USA probabilmente basta un set ridotto per paese: tasso di policy, CPI, PMI, rendimento 10y, valuta, bilancio della banca centrale.

### 3.2 Politica monetaria e liquidità (probabilmente il blocco macro più importante per BTC)

- **Fed funds rate** (target range e effective rate).
- **Aspettative sui tassi**: probabilità implicite nei Fed funds futures, dot plot del FOMC.
- **Bilancio della Fed** (total assets): fasi di QE / QT.
- **Treasury General Account (TGA)**: il "conto corrente" del Tesoro presso la Fed; quando sale drena liquidità dal sistema.
- **Overnight Reverse Repo (RRP)**: liquidità parcheggiata presso la Fed.
- **Net liquidity** = bilancio Fed − TGA − RRP: indicatore molto seguito nel mondo crypto.
- **Riserve bancarie** presso la Fed.
- **Money supply M2** USA e **M2 globale** (somma delle principali economie convertita in USD).
- **Tassi di mercato monetario**: SOFR, spread SOFR − Fed funds (segnale di tensione sul funding).
- **Banche centrali estere**: tassi e bilanci di BCE, BoJ, BoE, PBoC (incluse operazioni come RRR cuts e iniezioni di liquidità della PBoC).
- **Calendario**: date delle riunioni FOMC/BCE/BoJ, verbali (minutes), discorsi del presidente Fed, Jackson Hole.

### 3.3 Inflazione

- **CPI** headline e core (MoM e YoY).
- **PCE** headline e core (la misura preferita dalla Fed).
- **PPI** (inflazione alla produzione, anticipa parzialmente il CPI).
- **Aspettative di inflazione**:
  - di mercato: breakeven inflation 5y e 10y, 5y5y forward;
  - da survey: University of Michigan (1y e 5–10y).
- **Inflation nowcast** (es. Cleveland Fed).
- **Salari**: Average Hourly Earnings, Employment Cost Index (ECI).
- **Sorpresa rispetto al consensus**: più del dato in sé, il mercato reagisce allo scarto *actual − forecast*. Conviene salvare anche il consensus.

### 3.4 Crescita e mercato del lavoro

- **GDP** (advance, second, third estimate) e **GDPNow** (nowcast Atlanta Fed).
- **Lavoro**: Non-Farm Payrolls, unemployment rate, initial e continuing jobless claims (settimanali, quindi più tempestive), JOLTS (job openings).
- **PMI / survey**: ISM manufacturing e services, S&P Global PMI; equivalenti per area euro, Cina (Caixin e NBS), Giappone, UK.
- **Consumi**: retail sales, personal income & spending.
- **Produzione**: industrial production.
- **Fiducia**: Conference Board Consumer Confidence, University of Michigan Sentiment.
- **Immobiliare**: housing starts, building permits, Case-Shiller, tassi sui mutui.
- **Leading indicators**: Conference Board LEI.
- **Recession probability** (es. modello NY Fed basato sulla curva).

### 3.5 Politica fiscale e Tesoro USA

- **Deficit e debito federale.**
- **Aste dei Treasury**: bid-to-cover, *tail*, quota di acquirenti esteri (indirect bidders).
- **Quarterly Refunding Announcement (QRA)**: mix di emissioni tra T-bill e coupon; influisce su liquidità e term premium.
- **Debt ceiling**: durante gli scontri sul tetto il TGA si svuota (liquidità in ingresso), dopo la risoluzione si riempie (liquidità drenata).

### 3.6 Credito e stress finanziario

- **Spread creditizi**: High Yield OAS, Investment Grade OAS.
- **Indici di condizioni finanziarie**: Chicago Fed NFCI, St. Louis Fed Financial Stress Index.
- **MOVE index**: volatilità implicita dei Treasury (il "VIX dei bond").
- **Credito bancario**: Senior Loan Officer Survey (SLOOS), crescita dei prestiti.
- **Utilizzo delle facility di emergenza Fed** (es. discount window), utile in episodi come la crisi bancaria del marzo 2023.

### 3.7 Eventi e regolamentazione (variabili dummy / calendario)

- Date di release dei dati macro principali (CPI, NFP, FOMC).
- Elezioni USA (presidenziali e midterm) e decisioni politiche rilevanti per il settore crypto.
- Regolamentazione: SEC/CFTC, approvazioni di ETF, MiCA in Europa, decisioni su stablecoin.
- Eventi specifici crypto: fallimenti di exchange, hack, halving.

---

## 4. Altre asset class (cross-asset)

### 4.1 Curva dei Treasury USA

- **Scadenze**: 1m, 3m, 6m, 1y, 2y, 3y, 5y, 7y, 10y, 20y, 30y.
  - Sì, ha senso andare oltre i 2–4 anni: il **10y** è il benchmark globale per il costo del capitale e il **30y** riflette i timori fiscali e il term premium.
  - Nota: non esiste un Treasury benchmark a 4 anni; le scadenze standard sono 2, 3, 5, 7 anni.
- **Spread della curva**: 2s10s e 3m10y (inversione / disinversione come segnale di ciclo), 5s30s.
- **Rendimenti reali**: TIPS 5y e 10y. Storicamente il tasso reale 10y è uno dei driver più chiari dell'oro e, in parte, di BTC (correlazione negativa).
- **Term premium** (es. stima ACM della NY Fed).
- **Curve estere**: Bund 2y/10y, BTP 10y e spread BTP-Bund, JGB 10y (soprattutto per la politica di yield curve control della BoJ), Gilt 10y, Cina 10y.

### 4.2 ETF obbligazionari

- **ETF a scadenza fissa (iShares iBonds)**: negli USA esistono dal 2010 (Treasury iBonds dal 2020); in Europa le versioni UCITS sono arrivate nel 2023. Utili perché si comportano come un singolo bond che invecchia, quindi il loro rendimento è facilmente interpretabile.
- **ETF a duration costante**: SHY (1–3y), IEF (7–10y), TLT (20y+), BIL (T-bill).
- **ETF creditizi**: HYG / JNK (high yield), LQD (investment grade).
- Cosa monitorare: prezzo, ma soprattutto **flussi** (creazioni/rimborsi) come misura del risk appetite.
- Osservazione: per il livello dei tassi il rendimento del Treasury è un dato più pulito del prezzo dell'ETF. Gli ETF servono di più per i flussi e per avere prezzi intraday.

### 4.3 Metalli

- **Oro**: spot, flussi negli ETF (GLD, IAU), acquisti delle banche centrali. È il confronto naturale per la narrativa "digital gold".
- **Argento** e **rapporto oro/argento**.
- **Rame** e **rapporto rame/oro**: proxy della crescita globale, storicamente correlato con il rendimento 10y.
- **Platino / palladio**: probabilmente marginali, da valutare.

### 4.4 Energia e materie prime

- **Petrolio** WTI e Brent: impatto su inflazione e quindi su aspettative di politica monetaria.
- **Gas naturale** ed **elettricità**: trattati in dettaglio nella sezione 6.2, perché legati direttamente al costo del mining.
- **Indice materie prime** (es. Bloomberg Commodity Index) come sintesi.

### 4.5 Azionario USA

- **S&P 500** e **Nasdaq 100**: la correlazione BTC–equity è variabile nel tempo, quindi conviene monitorare la *rolling correlation* oltre agli indici.
- **Russell 2000**: le small cap sono molto sensibili a liquidità e tassi, spesso si muovono in modo simile a BTC.
- **Settori**: semiconduttori (SOX), tech growth.
- **Volatilità**: VIX, VVIX, term structure del VIX (contango/backwardation).
- **Azioni legate a BTC**: Strategy (MSTR), Coinbase (COIN), miner e produttori di hardware (vedi sezione 6.3). Il premio di Strategy rispetto al BTC detenuto (mNAV) misura la domanda "leveraged" di esposizione a BTC.
- **Put/call ratio** sull'azionario.

### 4.6 Indici esteri

- **Europa**: Euro Stoxx 50, DAX (Germania), CAC 40 (Francia), FTSE MIB (Italia), FTSE 100 (Londra), IBEX 35 (Spagna), SMI (Svizzera).
  - Sono molto correlati tra loro: probabilmente basta Euro Stoxx 50 + FTSE 100, con gli altri come riserva.
- **Asia**: Nikkei 225 / TOPIX (Giappone), CSI 300 / Shanghai Composite (Cina continentale), **Hang Seng** (Hong Kong, dove esistono ETF spot su BTC), **KOSPI** (Corea del Sud, mercato retail crypto molto attivo), Nifty 50 (India), ASX 200 (Australia).
- **Altri**: Bovespa (Brasile), TSX (Canada).
- **Aggregati**: MSCI World, MSCI Emerging Markets.
- Utilità specifica: BTC scambia anche quando Wall Street è chiusa. Le sessioni asiatiche ed europee danno informazioni durante la notte USA.

### 4.7 Valute

- **DXY** (indice del dollaro): storicamente correlazione negativa con BTC.
- **EUR/USD**, **USD/JPY** (carry trade), **USD/CNH** (yuan offshore, segnale di stress / svalutazione cinese), GBP/USD, USD/CHF.
- **Valute emergenti** in paesi con alta adozione di BTC/stablecoin (ARS, TRY, NGN): svalutazioni locali possono spingere la domanda.

### 4.8 Altre crypto e stablecoin

- **ETH** e rapporto **ETH/BTC**, SOL, capitalizzazione totale del mercato crypto.
- **BTC dominance**: quota di BTC sulla capitalizzazione totale (rotazione verso/da altcoin).
- **Stablecoin**: capitalizzazione di USDT e USDC, emissioni (mint) e rimborsi (burn). Nuove emissioni = "polvere da sparo" in ingresso nel mercato crypto.

---

## 5. Micro: struttura del mercato BTC

### 5.1 Prezzi e volumi spot

- Prezzo e volume **per exchange** (Coinbase, Binance, Kraken, Bitstamp, OKX, Bybit, ecc.), non solo aggregato.
- **Taker buy/sell volume** e **Cumulative Volume Delta (CVD)**: chi aggredisce il book, compratori o venditori.
- **Coinbase premium**: differenza di prezzo Coinbase (USD) vs Binance (USDT), proxy della domanda USA / istituzionale.
- **Kimchi premium**: premio sugli exchange coreani, proxy della domanda retail asiatica.
- **Stagionalità intraday e settimanale**: vedi sezione 2.5.

### 5.2 Order book e grandi ordini

- **Profondità** del book entro ±0,5% / ±1% / ±2% dal mid price.
- **Bid-ask spread.**
- **Order book imbalance**: rapporto tra liquidità in bid e in ask.
- **"Muri" di liquidità**: grandi ordini limite a livelli specifici, con monitoraggio di quanto durano (gli ordini che appaiono e spariscono possono essere *spoofing*).
- **Large trades / whale trades**: eseguiti sopra una soglia (es. > 1 M$), con direzione.
- **Iceberg orders** (ordini grandi spezzati in tranche) e **block trade OTC** dove osservabili.

### 5.3 Derivati

- **Futures perpetui**: open interest, **funding rate** (positivo = long pagano gli short, eccesso di leva rialzista), long/short ratio.
- **Liquidazioni** long e short: le cascate di liquidazioni amplificano i movimenti.
- **Basis** dei futures a scadenza (incluso CME) rispetto allo spot, annualizzato: misura la domanda di leva e il *cash-and-carry*.
- **CME**: open interest e report **COT della CFTC** (posizioni di leveraged funds vs asset manager).
- **Opzioni** (Deribit, CME, opzioni su IBIT):
  - volatilità implicita (es. indice DVOL) e sua term structure;
  - **skew 25-delta** (quanto il mercato paga per protezione al ribasso vs al rialzo);
  - put/call ratio, open interest per strike, *max pain*;
  - date di scadenza mensili/trimestrali e stima della **gamma exposure** dei market maker.

#### Come i derivati influenzano il prezzo spot

- **Collegamento tramite arbitraggio.** Futures e perpetual non sono un mercato separato: se il perpetual quota sopra lo spot, gli arbitraggisti vendono il perpetual e comprano lo spot, trascinando lo spot verso l'alto (e viceversa). Una pressione che nasce sui derivati si trasmette quindi allo spot in pochi secondi o minuti.
- **Dove si forma il prezzo.** I volumi sui perpetual sono un multiplo dei volumi spot, e diversi studi trovano che, su orizzonti di minuti, il prezzo si forma prima sui derivati (perpetual e CME) e poi sullo spot.
- **Leva e funding.** I derivati non creano domanda netta (per ogni long c'è uno short), ma permettono di esprimere molta più domanda o offerta con poco capitale. Un funding molto positivo segnala un mercato affollato di long a leva: è fragile, perché basta un calo per innescare vendite forzate.
- **Liquidazioni.** Sono l'unico punto in cui i derivati generano flussi direzionali *obbligati*: quando una posizione a leva viene liquidata, l'exchange chiude con un ordine a mercato. Un calo liquida i long, gli ordini di vendita fanno scendere ancora il prezzo, che liquida altri long (*cascata*). Esempio: il 10 ottobre 2025 sono state liquidate posizioni crypto per circa 19 miliardi di dollari in un giorno, il record storico. Dopo una cascata la leva è "ripulita" (open interest in forte calo) e spesso si forma un minimo locale.
- **Open interest.** Da solo non dice la direzione. Va letto con il prezzo: prezzo e OI in salita = nuovi long entrano; prezzo in salita e OI in calo = short che chiudono (*short squeeze*). OI molto alto rispetto alla capitalizzazione = mercato fragile in entrambe le direzioni.
- **Long/short ratio.** Misura il posizionamento degli account (spesso retail): valori estremi vengono usati come segnale contrarian.
- **Basis trade e ETF.** Molti fondi comprano l'ETF spot e vendono il futures CME per incassare la differenza di prezzo, senza alcuna visione sul mercato. Parte dei flussi ETF non è quindi domanda "vera": quando la basis si comprime, questi fondi chiudono e gli ETF registrano deflussi senza che nessuno sia diventato ribassista.
- **Opzioni e copertura dei market maker.** Chi vende opzioni si copre comprando o vendendo BTC (*delta hedging*):
  - se i market maker sono *long gamma*, comprano sui cali e vendono sui rialzi, quindi smorzano la volatilità e tendono a "inchiodare" il prezzo vicino agli strike con molto open interest, soprattutto verso la scadenza;
  - se sono *short gamma*, vendono sui cali e comprano sui rialzi, quindi amplificano i movimenti.

  Le scadenze mensili e trimestrali di Deribit (ultimo venerdì del mese, 08:00 UTC) sono momenti da monitorare.
- **Quanto pesano?** Non c'è un numero unico, dipende dall'orizzonte:
  - nell'intraday (minuti-ore) i derivati sono spesso il fattore dominante;
  - su settimane e mesi tendono più ad *amplificare* e a *dare il tempo* ai movimenti guidati da flussi e macro che a determinarne la direzione.

  Lo misureremo noi con event study sulle cascate di liquidazione, sui crolli di open interest e sui funding estremi.
- **Dati gratuiti disponibili:**
  - archivio Binance futures: funding rate dal 2020; open interest, long/short ratio e taker buy/sell ratio a 5 minuti dal 2020;
  - indice di volatilità implicita DVOL di Deribit dal 2021;
  - statistiche di OKX (solo periodo recente);
  - report COT della CFTC sui futures BTC del CME, settimanali dal 2017 e due volte a settimana dal 14/12/2026.
- **Liquidazioni storiche:** non esiste una fonte gratuita affidabile. Si possono registrare da ora in avanti dai flussi in tempo reale degli exchange.

### 5.4 Flussi istituzionali

- **ETF spot BTC USA** (IBIT, FBTC, GBTC, ecc.): flussi netti giornalieri, AUM, volumi, premio/sconto sul NAV. Dal 2024 è uno dei dati più seguiti.
- **Flussi ETF espressi in BTC confrontati con l'emissione giornaliera** (450 BTC/giorno): misura quanto la domanda istituzionale assorbe l'offerta nuova.
- **ETP europei e asiatici** su BTC.
- **Tesorerie aziendali**: acquisti di BTC da parte di società quotate (Strategy e simili).
- **Holdings governative** (es. vendite di BTC sequestrati, riserve strategiche).

### 5.5 Volatilità realizzata

- Volatilità realizzata su più finestre (1d, 7d, 30d).
- Confronto **volatilità implicita vs realizzata** (volatility risk premium).

---

## 6. Fondamentali di Bitcoin: mining, energia, on-chain

Dati unici di BTC: la blockchain è pubblica, quindi si possono osservare direttamente comportamenti di miner, exchange e holder.

### 6.1 Mining e sicurezza della rete

- **Hashrate** (potenza di calcolo totale) e **difficulty**, con il suo aggiustamento ogni 2.016 blocchi (circa ogni due settimane).
- **Hash price**: ricavo per unità di hashrate al giorno (es. $/PH/giorno). Sintetizza in un solo numero prezzo, difficulty e fee: è il dato che guida le decisioni dei miner.
- **Miner revenue**: block reward + fee, e **quota delle fee** sul totale (con ricompense sempre più basse, le fee diventano strutturalmente più importanti).
- **Costo di produzione di 1 BTC**: stimato da costo dell'energia, efficienza media della rete (J/TH) e difficulty. Storicamente funziona da "pavimento morbido": sotto il costo, i miner meno efficienti spengono le macchine o vendono.
- **Prezzo di breakeven per modello di ASIC** (es. generazioni S19, S21): quando il prezzo scende sotto il breakeven delle macchine vecchie, l'hashrate cala.
- **Miner reserves e flussi in uscita** verso gli exchange: vendite dei miner.
- **Miner capitulation**: Puell Multiple, Hash Ribbons (incrocio tra medie dell'hashrate), cali di hashrate dopo l'halving.
- **Tempo medio di blocco** e **distribuzione dell'hashrate per mining pool**.
- **Distribuzione geografica dell'hashrate**: dopo il divieto cinese del 2021 la quota USA è cresciuta molto; spostamenti geografici hanno causato in passato cali bruschi di hashrate.

### 6.2 Energia

Ipotesi da studiare: il prezzo dell'energia influenza soprattutto i **margini dei miner** e quindi l'**hashrate**; l'effetto sul prezzo di BTC è probabilmente indiretto e debole. È anzi plausibile che la causalità vada principalmente nell'altra direzione: è il prezzo di BTC a guidare l'hashrate ("hashrate follows price"), con ritardo di settimane o mesi. Lo studio storico deve testare entrambe le direzioni.

- **Prezzi dell'elettricità** nelle principali aree di mining:
  - Texas (**ERCOT**): prezzi spot e real-time; i miner partecipano al *demand response* e spengono le macchine nei picchi estivi, causando cali di hashrate visibili.
  - altre aree USA (Georgia, New York, ecc.), Canada, paesi nordici, Paraguay, Etiopia, Kazakistan, Russia.
- **Gas naturale** (Henry Hub USA, TTF europeo): in Texas è spesso il combustibile marginale che fissa il prezzo dell'elettricità; inoltre esiste il mining con gas di torcia (*flare gas*).
- **Petrolio**: canale indiretto via inflazione e politica monetaria.
- **Stagionalità storica:** prima del 2021, la stagione delle piogge nel Sichuan (energia idroelettrica a basso costo) spostava i miner cinesi e muoveva l'hashrate. Oggi la stagionalità è più legata ai picchi estivi in Texas.
- **Shock energetici** da usare come casi di studio: crisi energetica europea 2022, tempesta invernale in Texas (febbraio 2021), divieto cinese (2021).

### 6.3 Aziende dell'hardware e del mining

Domanda da studiare: le aziende legate al mining **anticipano** BTC, lo **seguono** con leva, o si muovono per conto loro?

- **Produttori di ASIC:**
  - **Bitmain** (leader di mercato) e **MicroBT**: non quotate, quindi niente prezzi di borsa; si possono seguire solo notizie, prezzi delle macchine e indiscrezioni su ordini.
  - **Canaan** (CAN, Nasdaq) ed **Ebang** (EBON): quotate, ma piccole e poco liquide.
  - **Bitdeer** (BTDR): miner che produce anche i propri ASIC.
- **Fornitori di chip:** TSMC e Samsung producono i chip degli ASIC, ma il mining è una frazione minima del loro fatturato: correlazione attesa quasi nulla.
- **Miner quotati:** MARA, RIOT, CleanSpark (CLSK), Cipher (CIFR), Hut 8 (HUT), IREN, Core Scientific (CORZ), Bitfarms (BITF), TeraWulf (WULF). ETF tematico: WGMI.
- **Prezzo di mercato degli ASIC** ($/TH): molto legato all'hash price, è un buon termometro della fiducia dei miner.
- **Osservazione importante:** dal 2024 molti miner quotati stanno convertendo parte dei data center in infrastruttura per **AI/HPC**. Questo cambia il loro profilo: il loro titolo dipende sempre più dal settore AI e sempre meno da BTC. La correlazione storica va quindi studiata **per periodi** (prima e dopo questa svolta).
- **Dati trimestrali**: produzione di BTC, costo per BTC prodotto, BTC venduti/trattenuti, ordini di macchine (dai report dei miner e dei produttori di ASIC).
- **Test lead-lag:** i titoli scambiano solo in orario USA mentre BTC scambia sempre; va verificato se i movimenti dei titoli all'apertura contengono informazione su BTC o se si limitano a recepire quanto BTC ha fatto nella notte.

### 6.4 Exchange

- **Riserve di BTC sugli exchange** e **netflow** (afflusso = potenziale pressione in vendita, deflusso = accumulo in self-custody).
- **Stablecoin sugli exchange** (potere d'acquisto pronto all'uso).

### 6.5 Attività della rete

- Indirizzi attivi, numero di transazioni, volume trasferito.
- **Fee** e dimensione della **mempool** (congestione).

### 6.6 Comportamento degli holder

- **Long-Term Holder vs Short-Term Holder supply** e loro *realized price*.
- **HODL waves** (distribuzione dei BTC per età dell'ultimo movimento).
- **Coin Days Destroyed**: movimento di coin vecchi (vendite di holder storici).
- **Coorti di wallet** per dimensione (es. indirizzi con > 1.000 BTC).
- **Illiquid supply**: BTC detenuti da wallet che storicamente non vendono.

### 6.7 Metriche di valutazione

- **Realized cap** e **realized price** (prezzo medio a cui i BTC si sono mossi l'ultima volta).
- **MVRV** e **MVRV Z-score**.
- **NUPL** (net unrealized profit/loss).
- **SOPR** (spent output profit ratio).
- **NVT** (network value to transactions).
- Modelli di lungo periodo (stock-to-flow, regressione logaritmica / *power law*): da trattare con molta cautela, ma da conoscere perché molti partecipanti li seguono.

---

## 7. Sentiment e dati alternativi

- **Crypto Fear & Greed Index.**
- **Google Trends** ("bitcoin", "buy bitcoin").
- **Social media**: volume e sentiment su X, Reddit, Telegram (NLP).
- **News sentiment**: analisi testuale dei titoli finanziari e crypto.
- **Ranking delle app** (Coinbase, Binance) negli store: proxy dell'ingresso di retail nuovo.
- **Wikipedia pageviews** della voce Bitcoin.
- **Mercati predittivi (Polymarket)**: da monitorare in futuro. Le API pubbliche sono gratuite, e lo storico dei prezzi è disponibile per ogni mercato. Usi possibili:
  - **distribuzione di probabilità del prezzo di BTC**: i mercati del tipo "BTC sopra X $ il giorno Y" e "BTC tocca X $ entro il mese" danno, strike per strike, la probabilità che il mercato assegna a ogni livello. È confrontabile con quella implicita nelle opzioni;
  - **eventi macro e politici**: decisioni della Fed, recessione, elezioni, regolamentazione crypto (es. riserva strategica USA di BTC);
  - **eventi specifici di Bitcoin**: data dell'halving, aggiornamenti del protocollo, rischio quantistico, fallimenti di società con BTC in bilancio;
  - **verifica storica**: le probabilità di Polymarket sono state ben calibrate? Hanno anticipato i movimenti di BTC?
- **Discorsi e testi delle banche centrali**: tono *hawkish/dovish* misurato con NLP.

---

## 8. Altri fattori: offerta, eventi, geopolitica, attenzione, calendario

Seconda tornata di brainstorming: fattori che non rientrano nelle sezioni precedenti ma che in passato hanno mosso BTC, o che potrebbero anche solo mostrare una piccola correlazione. Il criterio è largo per scelta: è lo studio storico (sezione 10) che dirà cosa tenere.

### 8.1 Finestra temporale della raccolta

- **Analisi dal 2010**, come da scelta di progetto.
- **Download dal 2005** per le variabili esterne. Il motivo è tecnico: molte feature si calcolano su finestre passate. Per avere il CPI su base annua a gennaio 2010 serve il CPI di gennaio 2009; per uno z-score a 5 anni del rendimento del 10y a gennaio 2010 servono i dati dal 2005. Senza questo "riscaldamento" i primi anni dell'analisi andrebbero persi.

### 8.2 Offerta: grandi detentori e vendite forzate

Il prezzo si muove anche quando grandi quantità di BTC "dormienti" tornano sul mercato. Sono eventi rari ma pesanti, e spesso annunciati in anticipo.

- **Stati che vendono o comprano BTC sequestrati**: governo USA (Silk Road, hack di Bitfinex), Germania (circa 50.000 BTC venduti tra giugno e luglio 2024), Regno Unito, Bhutan, El Salvador (acquisti), riserve strategiche.
- **Procedure fallimentari che restituiscono BTC**: rimborsi di Mt. Gox (2024), FTX, Genesis, Celsius.
- **Truffe e hack con vendite successive**: PlusToken (2019), hack di exchange.
- **Tesorerie aziendali**: acquisti settimanali di Strategy (annunciati con documenti SEC, di solito il lunedì) e delle altre società con BTC in bilancio. Il loro premio sul valore dei BTC detenuti (mNAV) conta: se scende sotto 1, queste società potrebbero diventare venditrici invece che compratrici.
- **Monete di Satoshi** (circa 1 milione di BTC mai mosse) e wallet storici "dormienti" che si risvegliano.
- **Fonti gratuite possibili**: archivio SEC EDGAR per gli acquisti delle società quotate, elenchi pubblici delle tesorerie, movimenti di wallet noti ricavabili dalla blockchain.

### 8.3 Ecosistema crypto

- **Premio/sconto di Grayscale GBTC (2015–2024)**: prima degli ETF era il principale veicolo istituzionale. Il premio enorme del 2017 e del 2020, poi lo sconto del 2022, raccontano la domanda istituzionale; anche le scadenze dei vincoli di vendita (*lock-up* di 6 mesi) hanno creato pressione in vendita.
- **Basis dei futures CME** (dal dicembre 2017): differenza tra futures e spot, segnale della domanda istituzionale con leva.
- **Rischio di controparte degli exchange**: crollo dei token degli exchange (es. FTT prima del fallimento di FTX), blocchi dei prelievi, *proof of reserves*.
- **Appetito per il rischio dentro il mondo crypto**: rapporto ETH/BTC, DeFi TVL, volumi NFT (2021), manie su memecoin, "altcoin season".
- **Stablecoin oltre la capitalizzazione**: premio dell'USDT sui mercati P2P di paesi con controlli sui capitali (Cina, Argentina, Nigeria). Un USDT pagato più di 1 dollaro in valuta locale segnala fuga di capitali verso il dollaro digitale.
- **Infrastruttura di Bitcoin**: capacità della Lightning Network, fee legate a Ordinals/Runes (dal 2023), attività degli sviluppatori sul codice di Bitcoin Core.

### 8.4 Regolamentazione, politica e diritto

Più che serie numeriche, sono eventi da raccogliere in un **archivio datato** (con data, paese, tipo, segno atteso):

- divieti cinesi (dicembre 2013, settembre 2017, maggio–settembre 2021);
- restrizioni in Corea (gennaio 2018) e India;
- decisioni SEC e CFTC (cause contro exchange, approvazione degli ETF spot a gennaio 2024);
- leggi sulle stablecoin (es. GENIUS Act, luglio 2025) e MiCA in Europa;
- ordine esecutivo USA sulla riserva strategica di bitcoin (marzo 2025) e proposte di riserve statali;
- El Salvador moneta a corso legale (settembre 2021);
- elezioni e nomine rilevanti (presidenza SEC, Fed, Tesoro);
- cambi di regole fiscali (es. tassazione delle plusvalenze crypto in vari paesi).

### 8.5 Geopolitica, crisi bancarie e valutarie

BTC è nato dopo una crisi bancaria e ha più volte reagito a crisi locali. Da misurare:

- **Indici di rischio geopolitico e incertezza**: Geopolitical Risk Index (giornaliero, gratuito), Economic Policy Uncertainty per USA, Europa, Cina, Giappone, Trade Policy Uncertainty.
- **Crisi bancarie**: bail-in di Cipro (marzo 2013, forte rialzo di BTC), fallimenti bancari USA (SVB, marzo 2023: BTC +40% in poche settimane). Fonte gratuita: elenco dei fallimenti bancari della FDIC.
- **Controlli sui capitali e svalutazioni**: Grecia 2015, svalutazione dello yuan nel 2015–2016, Turchia 2018 e 2021, Argentina, Libano 2019, Nigeria, Venezuela.
- **Guerre e sanzioni**: invasione dell'Ucraina (febbraio 2022) ed esclusione della Russia da SWIFT, conflitti in Medio Oriente.
- **Guerre commerciali e dazi**: escalation USA-Cina del 2018–2019, dazi di aprile 2025.

### 8.6 Mining ed energia (estensione della sezione 6)

- **Prezzi dell'elettricità ad alta frequenza**: prezzi orari e giornalieri del mercato ERCOT in Texas (archivi pubblici dal 2010 circa), prezzi industriali per stato USA (EIA, gratuito con registrazione).
- **Meteo nelle aree di mining**: ondate di calore e gelate in Texas (dati NOAA gratuiti) causano spegnimenti e cali di hashrate.
- **Distribuzione geografica dell'hashrate**: indice di Cambridge (CBECI), disponibile per 2019–2022.
- **Shock all'infrastruttura**: blackout di internet in Kazakistan (gennaio 2022), alluvioni nel Sichuan.
- **Prezzo del carbonio** (EU ETS) e pressione ESG: a maggio 2021 Tesla smise di accettare BTC per ragioni ambientali, e il prezzo crollò.
- **Concorrenza dell'AI per l'energia**: domanda dei data center, titoli dei produttori di energia (Vistra, Constellation) e di Nvidia.

### 8.7 Attenzione e adozione

- **Ricerche e consultazioni**: Google Trends ("bitcoin", "buy bitcoin", ma anche "inflation", "bank run", "recession"), visualizzazioni della pagina Wikipedia (dal 2015).
- **Volume di notizie**: GDELT (archivio gratuito di notizie globali, dal 2015), con conteggio degli articoli e tono.
- **Social**: iscritti e attività dei subreddit, menzioni su X (a pagamento, quindi per ora escluso).
- **Segnali di euforia**: pubblicità crypto al Super Bowl (febbraio 2022, a ridosso del top), copertine dei giornali, celebrità e loro post (es. tweet di Elon Musk su BTC e Dogecoin nel 2021).
- **Adozione reale**: numero di ATM Bitcoin nel mondo, numero di indirizzi con saldo, esercenti che accettano BTC.

### 8.8 Calendario

- giorno della settimana, mese, fine trimestre e fine anno (ribilanciamenti dei portafogli);
- festività USA (Wall Street chiusa, BTC aperto);
- **Capodanno cinese**: storicamente associato a debolezza di BTC nelle settimane precedenti (vendite di miner e trader cinesi per esigenze di liquidità);
- scadenza delle tasse USA (aprile) e vendite di fine anno per motivi fiscali;
- scadenze delle opzioni (Deribit, CME) e dei futures CME;
- cambio dell'ora legale USA ed europea (sposta di un'ora l'apertura di Wall Street rispetto all'UTC);
- giorni di aggiustamento della difficulty e conto alla rovescia all'halving;
- giorni degli annunci di Strategy e dei flussi ETF (solo giorni lavorativi USA);
- ribilanciamenti degli indici azionari (es. decisioni MSCI sulle società con tesorerie in BTC).

### 8.9 Variabili placebo

Proposta metodologica: inserire di proposito alcune variabili **senza alcun legame plausibile** con BTC, come le fasi lunari, le macchie solari o serie generate a caso. Se lo studio storico trova "correlazioni significative" anche per queste, capiamo quanto spesso il nostro metodo produce falsi positivi, e possiamo alzare l'asticella per le variabili vere.

---

## 9. Analisi tecnica

Osservazione importante: gli indicatori tecnici sono trasformazioni del prezzo e del volume stessi, quindi non aggiungono informazione *nuova*. Possono però aiutare il modello a catturare relazioni non lineari, e contano anche perché molti trader li usano (effetto autorealizzante su livelli molto seguiti). L'obiettivo non è "credere" all'analisi tecnica né scartarla a priori, ma **misurare** sullo storico se ciascuno strumento ha funzionato davvero, e su quali timeframe.

### 9.1 Cosa testare

- **Supporti e resistenze**:
  - massimi e minimi locali (*swing high/low*) su più timeframe;
  - zone in cui il prezzo ha reagito più volte (numero di tocchi, età del livello);
  - livelli psicologici (numeri tondi: 10.000, 50.000, 100.000 $);
  - massimi storici precedenti (vecchio ATH che diventa supporto);
  - apertura del mese/settimana/anno, chiusure di candele mensili e settimanali;
  - **volume profile**: POC (prezzo con più scambi) e value area;
  - supporti dinamici: medie mobili molto seguite (200 giorni, 200 settimane), anchored VWAP da massimi/minimi importanti, trendline.
- **Fibonacci**:
  - ritracciamenti 0,236 / 0,382 / 0,5 / 0,618 / 0,786 tra swing significativi;
  - estensioni 1,272 / 1,618 / 2,618 come target;
  - domanda chiave: il prezzo reagisce ai livelli di Fibonacci più che a livelli scelti a caso?
- **Pattern armonici** (Gartley, Bat, Butterfly, Crab, Deep Crab, Shark, Cypher, AB=CD):
  - sono strutture a 4–5 punti (X, A, B, C, D) definite da rapporti di Fibonacci tra le "gambe" del movimento;
  - il punto D individua una *Potential Reversal Zone* (PRZ), in cui ci si aspetta un'inversione.
- **Pattern grafici classici**: testa e spalle, doppio/triplo massimo e minimo, triangoli, bandiere, cunei, canali.
- **Pattern di candele**: engulfing, pin bar/hammer, doji, inside bar; da testare soprattutto su candele 1d e 1w.
- **Indicatori**:
  - trend: medie mobili SMA/EMA (20, 50, 200 giorni; 200 settimane), golden/death cross, ADX, Ichimoku;
  - momentum: RSI, MACD, stocastico, rate of change, **divergenze** prezzo/RSI;
  - volatilità: Bollinger Bands (incluso lo *squeeze*), ATR, Keltner Channels;
  - volume: OBV, VWAP, CVD (dai dati taker di Binance).
- **Confluenza**: punteggio di quanti strumenti indicano lo stesso livello (es. supporto orizzontale + 0,618 + media a 200 giorni). Spesso è la confluenza, più del singolo strumento, a essere seguita dai trader.
- **Multi-timeframe**: gli stessi strumenti su 1h, 4h, 1d, 1w, 1M. Un livello visibile sul settimanale dovrebbe pesare più di uno sull'orario.
- **Esclusi per ora**: onde di Elliott e Wyckoff, perché troppo soggettivi per essere tradotti in regole automatiche senza enormi margini di interpretazione.

**Stato al 29/12/2026.** L'elenco è stato provato quasi tutto, su candele da 1 ora a 1 mese.

- **V1** ([`analysis/backtest.md`](analysis/backtest.md)): medie, MACD, RSI, stocastico, Supertrend, ADX, Ichimoku, Bollinger, OBV, 14 tipi di supporto e resistenza contro livelli finti.
- **V6** ([`analysis/backtest-v6/`](analysis/backtest-v6/README.md)): quasi tutte le funzioni di TA-Lib, candele, figure, armonici, divergenze, Fibonacci, trendline, volume profile, VWAP, confluenze, più timeframe (4 ore, giorno, settimana), da soli e combinati con gli altri dati.
- **V7** ([`analysis/backtest-v7/`](analysis/backtest-v7/README.md)): CVD, candele orarie e mensili, estensioni di Fibonacci, numeri tondi, e gli stessi segnali su altri 125 mercati.
- **V8** ([`analysis/backtest-v8/`](analysis/backtest-v8/README.md)): gli stessi strumenti come regole da seguire, con costi, stop e obiettivi, più Smart Money Concepts, sessioni, orari, sequenze di candele e 46 metodi famosi, da gennaio 2024 e su otto anni.
- **V9** ([`analysis/backtest-v9/`](analysis/backtest-v9/README.md)): tutti i metodi da V1 a V8, più notizie e sentiment, ognuno con 164 regole su quanto budget usare, dal 2023, dal 2024 e su otto anni.
- **Risultato:** su candele giornaliere e più lunghe nessuno strumento supera il confronto con la fortuna. Su candele orarie il prezzo tende a proseguire, ma il vantaggio è più piccolo dei costi e si sta spegnendo. L'unica eccezione è un modello che guarda da 6 a 24 ore avanti e compra di rado: dal 2018 copre i costi, da confermare dal vivo.

### 9.2 Come testarli in modo oggettivo

1. **Tradurre ogni strumento in una regola automatica.** Esempio: uno swing high è un massimo più alto degli N massimi precedenti e successivi, oppure un punto di inversione dello *ZigZag* con soglia X%. Un pattern armonico è valido se ogni rapporto tra le gambe cade entro una tolleranza fissata dei valori teorici.
2. **Fissare i parametri prima del test** (N, soglia ZigZag, tolleranze): ogni parametro libero aumenta il rischio di trovare risultati che funzionano solo sul passato. Questo vale soprattutto per i pattern armonici, che hanno moltissimi gradi di libertà.
3. **Usare solo informazione disponibile in quel momento.** Uno swing high si "conferma" solo N candele dopo: il livello va reso disponibile al modello da quel momento, non prima.
4. **Event study su ogni tocco di livello.** Per ogni volta che il prezzo arriva a un livello si misura cosa succede dopo (1, 3, 5, 10 candele): rimbalzo o rottura, ampiezza del movimento, tempo di reazione.
5. **Confronto con un benchmark casuale.** Lo stesso test va ripetuto su livelli casuali alla stessa distanza dal prezzo. Uno strumento funziona solo se la reazione ai suoi livelli è significativamente diversa da quella a livelli qualsiasi. Senza questo confronto ogni livello "sembra" funzionare, perché il prezzo prima o poi rimbalza ovunque.
6. **Stabilità nel tempo e out-of-sample.** Il risultato deve reggere in periodi diversi (2014–2019, 2020–2023, dal 2024) e su un periodo finale tenuto da parte.
7. **Gli strumenti che superano il test diventano feature** del modello: distanza dal supporto/resistenza più vicino, forza del livello (tocchi, timeframe), presenza di un pattern armonico completato, punteggio di confluenza.

### 9.3 Primi risultati: medie mobili

Studio descrittivo in [`analysis/medie_mobili.md`](analysis/medie_mobili.md) (indicatori in `data/btc/indicators/`, ultimi 12 mesi esclusi). In sintesi:

- **Golden e death cross** (50/200 giorni): solo 10–13 eventi dal 2011. Arrivano quando il prezzo si è già mosso del 10–30% nei 90 giorni precedenti, e i rendimenti successivi non sono diversi da quelli di un giorno qualunque.
- **Prezzo sopra la media 100 o 200 giorni**: nei 30 giorni successivi BTC è andato meglio che sotto la media. L'effetto però viene quasi tutto dal 2011–2017; dal 2018 la differenza è di pochi punti.
- **Mayer multiple sopra 2,4** (prezzo più di 2,4 volte la media 200 giorni): ha preceduto rendimenti negativi a 6–12 mesi, ma in soli 7 anni diversi.
- **Media 200 settimane**: vicina ai minimi del 2015 e del 2018; nel 2022 il prezzo è sceso del 35% sotto. Tre cicli soltanto.
- **La media come supporto**: non tiene più di linee di controllo parallele. **Come resistenza sul 4h** tiene 6–8 punti in più delle linee di controllo, con lo stesso segno su 50, 100 e 200 candele. Solo il caso della media 50 (z = 3,6) supera la correzione per i test multipli: è il primo candidato da verificare.

### 9.4 Piano per supporti e resistenze

Stesso schema dello studio sulle medie, esteso ai livelli orizzontali:

1. **Catalogo dei livelli, ognuno con l'istante da cui era noto.**
   - Swing high/low con N candele di conferma (N = 3, 5, 10), su 4h, 1d, 1w.
   - Numeri tondi (multipli di 1.000, 5.000, 10.000 $), massimo storico precedente, apertura di mese, trimestre e anno.
   - Volume profile: POC e value area su finestre fisse (mese, trimestre).
   - Ritracciamenti di Fibonacci tra gli ultimi due swing confermati.
2. **Proprietà di ogni livello**: età, numero di tocchi precedenti, timeframe che lo ha generato, distanza dal prezzo, confluenza con altri livelli (entro lo 0,5–1%).
3. **Event study su ogni avvicinamento**: rimbalzo o rottura dopo 1, 3, 5, 10 candele, ampiezza della reazione, velocità.
4. **Livelli di controllo**: livelli finti alla stessa distanza dal prezzo, oppure gli stessi livelli spostati nel tempo. Conta solo la differenza tra livelli veri e livelli finti.
5. **Correzione per i test multipli** (si registrano tutti i confronti fatti) e stabilità tra periodi diversi; l'holdout si apre una sola volta, alla fine.
6. Ciò che supera i test diventa feature: distanza dal supporto e dalla resistenza più vicini, loro forza, confluenza.

### 9.5 Primi backtest

**Backtest V9** (29/12/2026, tutti i metodi da V1 a V8 più notizie e sentiment, ognuno con 164 regole su quanto budget usare; esplorativo fino al 07/12/2025): [`analysis/backtest-v9/`](analysis/backtest-v9/README.md).

- **Decidere quanto puntare, da solo, non porta in positivo.** 9,7 milioni di metodi: dal 2023 sono in guadagno 36 su 100 puntando sempre tutto e 32 in media con le regole di budget. Con segnali tirati a sorte, 42 e 38.
- **Una regola sola ne porta tanti in guadagno, il ciclo dell'halving:** 67 su 100 dal 2023. Ma porta in guadagno anche 91 segnali a sorte su 100: è una previsione sul mercato, e si appoggia su tre cicli.
- **Puntare di più quando la previsione è più sicura non cambia niente:** in 16 modi di farlo guadagnano sempre tra 42 e 45 modelli su 100.
- **Il budget serve a perdere meno:** la caduta peggiore tipica scende dal 47% al 21%. Conta di più da che parte si sta: dal 2023 chi compra e basta guadagna 77 volte su 100, chi vende e basta 4.
- **L'halving è anche l'unica regola che supera il controllo della fortuna** (1 volta su 100 per caso, in otto anni). Ma è stata scritta conoscendo già i crolli del 2018 e del 2022, e questo giro va male: è rientrata il 21/10/2026 a 82.946 $ e da allora Bitcoin ha perso il 41%, mentre nell'anno dopo gli altri tre rientri non era mai sceso più del 16%.
- **Nessun metodo, con nessun budget, supera quel controllo.** Notizie e sentiment non cambiano il risultato.
- **Dal vivo:** che cosa dicono oggi le regole di budget è in [`OGGI.md`](analysis/backtest-v9/OGGI.md), e i budget di ogni giorno si registrano in [`dal_vivo.csv`](analysis/backtest-v9/dal_vivo.csv).

**Backtest V8** (29/12/2026, quanti più metodi possibili da gennaio 2024 e quanto è probabile che siano coincidenze; esplorativo fino al 07/12/2025): [`analysis/backtest-v8/`](analysis/backtest-v8/README.md).

- **5.567.518 metodi, da gennaio 2024 nessuno si distingue dalla fortuna.** Il migliore ha fatto +595% contro il +114% di chi tiene, ma se fossero tutti inutili il migliore farebbe almeno così bene 84 volte su 100.
- **Su otto anni uno è interessante:** un modello a ore che compra solo quando è convinto. Dal 2018 +806% dopo i costi contro +551%, con cadute fino al 29% invece dell'82%; tra 2 e 5 probabilità su 100 che sia fortuna. Dal 2024 però +27% contro +114%.
- **Bitcoin sale più del solito tra le 21 e le 23 UTC,** ma di circa lo 0,1%: i costi se lo mangiano.
- **Metodi famosi:** 4 su 46 hanno battuto chi tiene dal 2024, nessuno in modo dimostrato.
- **Prospettico:** il modello a ore è congelato e seguito dal 30/12/2026: [`ULTIMA.md`](analysis/backtest-v8/prospettico/ULTIMA.md).

**Backtest V7** (28/12/2026, dati mai usati prima e un solo simulatore per tutte le previsioni; esplorativo fino al 07/12/2025): [`analysis/backtest-v7/`](analysis/backtest-v7/README.md).

- **45.000 o 55.000 $ dal 28/12/2026:** 45.000 prima, 57 a 42. Dal 2017, da distanze quasi uguali, 56 volte su 100 (da 48 a 63). Sopra i 49.360 $ torna favorito 55.000.
- **Le prossime ore si prevedono, ma i costi si mangiano il vantaggio:** 54,8% a 1 ora e 54,0% a 4 ore dal 2018, circa 52% nel 2025.
- **Analisi tecnica su 126 mercati, Fibonacci e numeri tondi:** nessun segnale regge.
- **Il ciclo di 4 anni si vede anche nella borsa USA dal 1926:** +16,5% nell'anno dopo le elezioni di metà mandato, contro +8,5%. Il numero col ciclo si pubblica accanto a quello principale.
- **Prospettico:** la v7.0 emette una previsione al giorno, che parte sempre dall'ora successiva: [`ULTIMA.md`](analysis/backtest-v7/prospettico/ULTIMA.md). Le emissioni di V2, V3 e V4 sono sospese dal 25/12.

**Backtest V6** (25/12/2026, quale livello arriva prima, con tutti i dati, l'analisi tecnica e tutte le combinazioni; esplorativo fino al 07/12/2025): [`analysis/backtest-v6/`](analysis/backtest-v6/README.md).

- **3,2 miliardi di prove su circa 1.350 indicatori, nessuna supera la soglia fissata prima.** Aggiungere indicatori alza anche la fortuna da battere.
- **45.000 o 55.000 $ dal 24/12/2026:** 55.000 prima, ma 51 a 49. Il metodo ha indovinato il 56% dei giorni dal 2014, contro il 50% di una scelta fissa. Nei giorni con una lettura come questa, 53%.
- **Chi vince prima non vince dopo:** gli indicatori migliori fino a una certa data, dopo hanno fatto peggio della media in 26 confronti su 27.
- **Sentiment, politica, aspettative, economia:** tolgono al massimo l'1% dell'errore sui livelli vicini, fino al 2,7% su quelli lontani. Politica e aspettative hanno cambiato segno dal 2023.
- **Analisi tecnica:** 114 segnali, nessuno regge.
- **Due indizi da confermare su dati nuovi:** la curva dei tassi USA tra 5 e 30 anni, e la distanza dalla Power Law.

**Backtest V5** (25/12/2026, due o tre indicatori insieme e con altri mercati; esplorativo fino al 07/12/2025): [`analysis/backtest-v5/`](analysis/backtest-v5/README.md).

- **Quasi 700.000 combinazioni, nessuna supera la soglia fissata prima.** Fino a un mese la migliore di migliaia non supera quella che si trova per fortuna in un mercato senza direzione.
- **Indizio più forte: ciclo + dollaro.** A 90 giorni azzecca il 71% dal 2017 e il 75% dal 2021, contro il 60% e il 57% di «sempre su». p corretto 0,04 e 0,11, soglia 0,01.
- **Il ciclo a 90 giorni batte «sempre su» grazie al 2018 e al 2022.** Negli altri sette anni 66,6% contro 71,5%.
- **Posizioni degli speculatori su Nasdaq, S&P 500, oro e VIX:** aggiunte a zone di prezzo, sentiment, ciclo o posizioni su Bitcoin aiutano in 43 casi su 120, e nessun miglioramento regge. Il dollaro aiuta in 27 su 30.
- **Correzione a V4:** il «tempo dal massimo storico» non supera più la correzione, la fase del ciclo a 90 giorni sì (p corretto 0,04).

**Backtest V4** (25/12/2026, probabilità di toccare un livello, eventi noti, valore economico, quattro ingredienti; esplorativo fino al 07/12/2025): [`analysis/backtest-v4/`](analysis/backtest-v4/README.md).

- **Probabilità di toccare un livello**: riuscita da 1 a 90 giorni, scarto medio tra 1 e 3 punti. Per 45.000 $ dal 24/12/2026: 34% entro 7 giorni, 54% entro 30, 66% entro 90 ([lettura del giorno](analysis/backtest-v4/lettura_2026-12-24.md)).
- **Zone di prezzo, sentiment, ciclo e posizioni insieme**: direzione giusta nel 51%, 47% e 51% dei casi a 7, 30 e 90 giorni, meno di «sempre su». Da solo il ciclo a 90 giorni arriva al 70% contro il 57%, ma non supera la correzione per il numero di prove.
- **Livelli già visitati, FOMC, scadenze, festivi**: nessun effetto dimostrato.
- **Regole di V3 con i costi**: Sharpe tra 1,33 e 1,46 contro 1,08 di comprare e tenere, sugli stessi anni in cui sono state trovate.
- **Prospettico**: specifica v4.0 emessa ogni giorno, in [`STATO.md`](analysis/backtest-v2/prospettico/STATO.md).

**Backtest V3** (23/12/2026, direzione, cicli e fasce al 70%, esplorativo fino al 07/12/2025): [`analysis/backtest-v3/`](analysis/backtest-v3/README.md).

- **Direzione ogni giorno, da 1 giorno a 2 mesi**: il 70% non si raggiunge, né con circa 467.000 combinazioni di condizioni né con i modelli.
- **Segnale di forza** (oltre 2 deviazioni standard sopra la media a 50 giorni): dopo 14 giorni più alto nel 72% dei casi contro il 56%. Acceso 1 giorno su 7, scelto dopo i risultati: da confermare.
- **Direzione a 3 mesi**: la fase del ciclo di quattro anni arriva al 70,0% (sempre «su»: 60,1%) e passa il protocollo per un soffio. Pochi cicli: candidato, non prova. A 6 mesi e 1 anno 78% e 86%, non confermabili.
- **Fasce di prezzo vere 7 volte su 10**: riuscite da 1 a 60 giorni.
- **Prospettico**: specifiche v3.0 e v3.1 emesse ogni giorno, riassunto in [`STATO.md`](analysis/backtest-v2/prospettico/STATO.md).

**Backtest V2** (23/12/2026, su una sola fonte con diritti verificati, esplorativo fino al 07/12/2025): [`analysis/backtest-v2/`](analysis/backtest-v2/README.md).

- **Volatilità**: HAR e GARCH battono persistenza e media storica a 1 e 7 giorni (QLIKE), non a 30. In errore assoluto medio il vantaggio non c'è.
- **Intervalli di prezzo**: adattarli alla volatilità aiuta a 1 giorno (−2,5% di errore), non è dimostrato a 7 e 30.
- **Barriere, supporti e resistenze, direzione, Power Law, S2F, Rainbow, Cycle Repeat**: nessuno batte il proprio benchmark semplice.
- **Prospettico**: specifica congelata e prima previsione archiviata, da emettere ogni giorno.

Archivio **pre-correzione** (160 regole, 14 tipi di supporto e resistenza e un modello multi-variabile): [`analysis/backtest.md`](analysis/backtest.md). I risultati riportati originariamente, non riconfermati dopo l'audit, erano:

- **Nessuna regola supera la soglia** corretta per il numero di tentativi. Le più vicine sono quelle di trend, ma dal 2024 il loro vantaggio è quasi zero.
- **Supporti e resistenze**: i livelli veri non tengono più di quelli finti. La media 50 su 4h come resistenza (candidata della sezione 9.3) non è confermata: +5 punti, z = 1,7.
- **Altri asset, macro e on-chain** non migliorano la previsione del rendimento a 1 e 7 giorni.
- **Volatilità**: R² fuori campione del 26% sul log della volatilità realizzata a 7 giorni contro la media storica, non contro persistenza, e su date condizionate dagli altri input. È un'indicazione preliminare, non una conferma di capacità predittiva. Il test di rendimento riportava circa 0,3% di R² a 1 giorno. Il prossimo passo è confrontare HAR autonomo e persistenza su date identiche, prima di aggiungere feature.

---

## 10. Studio storico: cosa ha mosso BTC in passato

Prima di costruire il modello, l'idea è studiare per ogni variabile delle sezioni precedenti **se**, **quando** e **come** ha influenzato BTC. Questo studio serve anche a scartare le variabili inutili prima di darle al modello.

### 10.1 Domande da porsi per ogni variabile

- **Correlazione:** si muove insieme a BTC? Con che segno e che intensità?
- **Stabilità nel tempo:** la relazione è costante o cambia? Esempio: la correlazione BTC–Nasdaq era vicina a zero prima del 2020 ed è diventata forte dopo; con BTC–oro è successo il contrario in vari periodi.
- **Lead-lag:** la variabile anticipa BTC, lo segue o si muovono insieme? Con quale ritardo? (Esempio molto citato: BTC seguirebbe l'M2 globale con circa 10–12 settimane di ritardo. Da verificare, non da dare per buono.)
- **Asimmetria:** l'effetto è uguale quando la variabile sale e quando scende? (Es. stress del credito: forse conta solo quando esplode.)
- **Dipendenza dal regime:** l'effetto cambia tra fasi del ciclo, tra bull e bear market, tra periodi di tassi alti e bassi?

### 10.2 Strumenti di analisi

- **Rolling correlation** su più finestre (30, 90, 365 giorni).
- **Cross-correlation** a diversi ritardi, per gli effetti lead-lag.
- **Test di Granger causality**: verifica se il passato di una variabile aiuta a prevedere BTC oltre al passato di BTC stesso (non è causalità in senso stretto, solo potere predittivo).
- **Cointegrazione**, per relazioni di lungo periodo tra livelli (es. BTC e liquidità).
- **Event study**: comportamento di BTC nelle ore/giorni attorno a release macro (CPI, FOMC, NFP), halving, approvazioni di ETF, crolli di exchange.
- **Regressioni per regime** e modelli a cambio di regime (*Markov switching*).
- **Test di rottura strutturale** per individuare i momenti in cui le relazioni cambiano.

### 10.3 Rotture strutturali e periodi da distinguere

- **2010–2013:** mercato minuscolo, dati poco affidabili (era Mt. Gox).
- **2014–2019:** mercato retail, BTC poco legato ai mercati tradizionali.
- **2020–2023:** ingresso istituzionale, Covid e liquidità record, poi rialzo dei tassi; correlazione forte con l'azionario tech.
- **Dal 2024:** ETF spot USA, nuovi grandi acquirenti (ETF, tesorerie aziendali), svolta AI dei miner.

### 10.4 Archivio degli eventi eccezionali

Un elenco datato di shock da etichettare nel dataset, per non confonderli con relazioni normali: crollo di Mt. Gox (2014), ban cinesi (2017 e 2021), crollo del marzo 2020 (Covid), collasso di Terra/Luna e Celsius (2022), fallimento di FTX (novembre 2022), crisi bancaria USA (marzo 2023), approvazione degli ETF spot (gennaio 2024), unwind del carry trade sullo yen (agosto 2024).

### 10.5 Rischi da evitare

- **Data snooping / multiple testing:** testando centinaia di variabili, alcune risulteranno correlate con BTC per puro caso. Contromisure: tenere da parte un periodo di test mai guardato durante l'analisi, correggere per test multipli, preferire relazioni con una spiegazione economica.
- **Correlazioni spurie tra trend:** lavorare su rendimenti e variazioni, non su livelli.
- **Survivorship bias:** includere anche exchange e asset che non esistono più, dove rilevante.

---

## 11. Priorità proposta

Per non partire con centinaia di variabili, una prima classificazione (da discutere).

- **Tier 1, da avere subito**: storico prezzo/volume BTC (daily dal 2010, intraday dal 2013–2014); indicatori di fase del ciclo (giorni dall'halving, drawdown dall'ATH); hashrate, difficulty, hash price; net liquidity Fed; M2 globale; DXY; rendimenti Treasury 2y e 10y e tasso reale 10y; S&P 500 e Nasdaq 100; VIX; oro; flussi ETF spot BTC; funding rate e open interest; date FOMC/CPI/NFP con relative sorprese; capitalizzazione stablecoin.
- **Tier 2, da aggiungere poi**: resto della curva e spread; credit spread e MOVE; USD/JPY e USD/CNH; indici esteri principali; opzioni (IV, skew); liquidazioni; Coinbase premium; metriche on-chain principali (exchange netflow, MVRV, LTH/STH, Puell Multiple); prezzi energia (ERCOT, gas naturale); titoli dei miner e dei produttori di ASIC.
- **Tier 3, esplorativo**: order book a livello di tick; sentiment social/news via NLP; macro dettagliata dei singoli paesi non-USA; metriche on-chain di nicchia; prezzi dell'elettricità nelle aree di mining non USA.

---

## 12. Domande aperte e prossimi passi

- **Orizzonti:** proposta attuale 4h, 1d, 1w (+ 1M e il ciclo come livello lungo), partendo dal 1d. Da confermare.
- **Target per ciascun orizzonte:** rendimento, direzione (su/giù) o volatilità?
- **Profondità storica:** da quando? (ETF spot solo dal 2024, molte metriche di derivati solo dal 2019–2020.)
- **Storico prezzi BTC: fatto.** Candele 1M, 1w, 1d, 4h e 1h da 8 piattaforme gratuite: CoinMarketCap dal 2010, Bitstamp dal 2011, Bitfinex dal 2013, Coinbase dal 2015, Binance dal 2017, OKX dal 2018, più Coin Metrics, Blockchain.com e Yahoo. Il confronto tra piattaforme distingue gli errori di una singola piattaforma dai movimenti reali del mercato. Dettagli e risultati in [`data/btc/README.md`](data/btc/README.md).
- **Prossimo: analisi tecnica** secondo il metodo della sezione 9.2, partendo da supporti/resistenze e Fibonacci.
- **Poi: variabili esterne** (sezioni 3–8), da raccogliere con lo storico più lungo possibile. **Raccolta fatta**: 467 serie da fonti gratuite (FRED e versioni ALFRED, Yahoo, Binance, Blockchain.com, Coin Metrics, DefiLlama, CoinMarketCap, CFTC, BCE, Bundesbank, Ministero delle Finanze giapponese, Tesoro USA, SEC, sondaggio della Fed di New York, calendario FOMC, Fear & Greed, Wikipedia, rischio geopolitico, fallimenti bancari, placebo), dal 2005. Contenuto, limiti e cosa manca ancora in [`data/external/README.md`](data/external/README.md). **Altri timeframe**: candele orarie e 4h di tutti i ticker Yahoo (dal 12/12/2024, raccolte ogni giorno per allungare lo storico), 1w e 1M di ogni serie giornaliera, 1d/1w/1M di Binance: 810 file in `data/external/timeframes/`. Aggiornamento quotidiano: `python scripts/daily_update.py`.
- **Nodo Bitcoin proprio**: escluso. I dati on-chain verranno da fonti pubbliche gratuite.
- **Uso del modello**: trading su tutti i timeframe (breve, medio, lungo), sia spot sia a leva. Il quadro di lungo periodo serve anche al trading di breve: evita, per esempio, di aprire short su timeframe alti vicino ai minimi del ciclo.
- **Target**: quali range di prezzo verranno toccati e in che direzione si muoverà il mercato, per ogni orizzonte. In pratica: una distribuzione di probabilità dei prezzi futuri (es. quantili), più la probabilità di toccare un livello prima di un altro.
- **Exchange di riferimento**: non ancora scelto. Per questo confrontiamo più piattaforme (vedi `data/btc/README.md`).
- **Dove girerà il progetto**: da decidere. Per ora la priorità è capire quali e quanti dati gratuiti si possono raccogliere.
- **Fonti dei dati**: prossimo step, mappare per ogni variabile una fonte gratuita o a pagamento, frequenza, storico disponibile e ritardo di pubblicazione.

### Piano concordato per il primo modello (rendimento BTC/USD del giorno dopo)

Una prima batteria di backtest esplorativi è stata fatta il 23/12/2026 ([`analysis/backtest.md`](analysis/backtest.md)). Per il primo modello vale ancora quest'ordine.

1. **Date di rilascio e revisioni, su poche serie.** Per ogni osservazione si salvano tre campi:
   - il periodo a cui si riferisce il dato;
   - il momento in cui era disponibile;
   - la versione del valore nota in quel momento.

   Spostare il CPI alla data di uscita risolve il primo problema; usare il valore rivisto mesi dopo reintroduce il senno di poi. Il progetto aveva raccolto vintage ALFRED. Il nuovo backtest non li usa per le restrizioni di riuso: si dovranno ottenere vintage autorizzati direttamente dalle fonti ufficiali e archiviare prospetticamente le release. Poi si costruisce il backtest di base, prima di raccogliere altro.
   - **Fatto per 11 serie**: CPI, CPI core, payrolls, disoccupazione, M2, PCE, PCE core, PIL reale, jobless claims, produzione industriale, vendite al dettaglio (`data/external/alfred/`, vedi `data/external/README.md`).
   - Le date reali di uscita ora sostituiscono le regole stimate per queste serie e per quelle dello stesso comunicato. La vecchia regola del CPI (entro il 20 del mese dopo) era in anticipo in 10 mesi su 261, fino a 6 giorni.
   - **Data verificata, ora assegnata**: la data viene da ALFRED, l'ora è quella abituale del comunicato, non verificata uscita per uscita. Per i test intraday si usa l'opzione prudente (`unverified_time="end_of_day"`).
   - Il backtest corretto richiede versioni storiche di valori **ammissibili per la ricerca**; i file ALFRED archiviati non sono una fonte abilitata per il nuovo test.
2. **Primo gruppo da aggiungere: funding rate e open interest**, testati insieme su una finestra comune e confrontati con lo stesso modello senza derivati. **Storico raccolto** per il perpetuo BTCUSDT di Binance: funding dal 2020, open interest e rapporti long/short in barre di 4 ore da settembre 2020 (`data/external/binance/`). Subito dopo i **flussi degli ETF spot**, solo sul periodo in cui esistono e dal momento in cui sono effettivamente noti.
3. **Il resto in coda.**
   - L'M2 globale va in un modello a settimane o mesi, non nel giornaliero.
   - Il premio di GBTC e l'archivio degli eventi meritano un'analisi dedicata.
   - Elettricità del Texas, Google Trends e Polymarket restano fuori dalla prima versione.

**Proxy**: le serie sostitutive (ASHR per il CSI 300, DBC al posto del Bloomberg Commodity Index, ETF creditizi al posto degli spread ICE) restano nel catalogo come variabili a sé. Non si usano per prolungare artificialmente la serie originale.
- **Storage e pipeline**: formato, frequenza di aggiornamento, gestione dei vintage.

### Dove sono i dati e la prima esplorazione

- **Inventario completo** dei dati raccolti, per area: [`data/INVENTARIO.md`](data/INVENTARIO.md).
- **Dominance e aspettative macro** (descrittivo): [`analysis/dominance_aspettative.md`](analysis/dominance_aspettative.md).
- **Prima esplorazione delle correlazioni** (descrittiva, non un backtest; ultimi 12 mesi esclusi): [`analysis/correlazioni.md`](analysis/correlazioni.md), con il grafico [`analysis/correlazione_mobile_52s.png`](analysis/correlazione_mobile_52s.png). Si rigenera con `python scripts/explore_correlations.py` e `python scripts/plot_rolling_corr.py`.
