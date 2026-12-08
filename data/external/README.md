# Variabili esterne

Generato da `scripts/download_external.py` (elenco delle serie in `scripts/external_catalog.py`).
Rilanciare lo script per aggiornare; `--only fred,yahoo,...` per scaricare solo alcune fonti.

`catalog.csv` contiene una riga per serie: fonte, file, categoria, descrizione, frequenza, prima e ultima data, numero di righe.

## Convenzioni

- Colonna `date` in UTC (formato `YYYY-MM-DD`).
- Serie FRED, Blockchain.com, Coin Metrics, DefiLlama: colonna `value`.
- Yahoo: `open, high, low, close, volume, adj_close` (giornaliero).
- **Finestra: dal 2005** per tutte le serie, anche se l'analisi parte dal 2010. I 5 anni in più servono a calcolare già nel 2010 variazioni annue, medie mobili lunghe e z-score. Le serie on-chain partono dal 2009.
- **Attenzione alla data:** per i dati macro (CPI, payrolls, ecc.) FRED indica il **periodo di riferimento**, non il giorno di pubblicazione. Il CPI di ottobre è datato 1° ottobre ma esce a metà novembre: prima dell'analisi va spostato alla data di rilascio, per evitare il look-ahead bias.

## Contenuto (262 serie)

- **FRED (105 serie)**:
  - curva Treasury completa e tassi reali (TIPS), breakeven e term premium;
  - liquidità: bilancio Fed, TGA, Reverse Repo, riserve, M2, bilanci BCE e BoJ;
  - inflazione, lavoro, crescita, fiducia, immobiliare, fiscale;
  - spread creditizi e indici di stress;
  - valute, petrolio, gas, carbone, uranio, rame, elettricità retail USA;
  - indici di incertezza; Nasdaq Composite.
- **Yahoo Finance (111 serie)**:
  - indici azionari USA ed esteri (Europa, Asia, America Latina), VIX, VVIX, SKEW, MOVE, DXY;
  - futures su metalli, energia e agricoltura;
  - valute, comprese quelle emergenti con forte adozione crypto;
  - ETF obbligazionari, ETF su oro e argento;
  - settori (tecnologia, banche regionali, semiconduttori, utility);
  - azioni legate a BTC, miner, produttori di ASIC, ETF su BTC, futures BTC del CME;
  - altre crypto.
- **Blockchain.com (14 serie)**: hashrate, difficulty, ricavi dei miner, fee, transazioni, indirizzi, mempool, supply, dal 2009.
- **Coin Metrics (16 serie)**: indirizzi attivi, MVRV, flussi da e verso gli exchange, BTC sugli exchange, emissione, hashrate.
- **DefiLlama (4 serie)**: capitalizzazione stablecoin (totale, USDT, USDC), TVL della DeFi.
- **Alternative.me**: Crypto Fear & Greed Index (dal 2018).
- **CFTC (3 serie)**: report COT settimanali sui futures BTC del CME e sullo yen (posizionamento del carry trade).
- **Altri**:
  - Geopolitical Risk Index giornaliero;
  - fallimenti bancari USA (FDIC);
  - visualizzazioni Wikipedia ("Bitcoin" in inglese e italiano, "Cryptocurrency");
  - statistiche della Lightning Network.
- **Placebo**: macchie solari e fasi lunari (vedi sezione 8.9 del README principale).

## Limiti e buchi noti

- **Spread creditizi ICE BofA** (high yield, investment grade, emergenti): FRED ora fornisce solo gli ultimi 3 anni per limiti di licenza. Alternativa per lo storico: differenza di rendimento tra ETF creditizi (HYG, LQD) e Treasury (IEF).
- **M2 di area euro, Giappone e Cina**: le serie su FRED si fermano tra il 2017 e il 2019. Per costruire l'M2 globale servono le fonti delle banche centrali (BCE Data Portal, BoJ, PBoC).
- **Economic Policy Uncertainty Cina e Giappone**: su FRED si fermano (2019, 2016). Le versioni aggiornate sono sul sito degli autori.
- **Bloomberg Commodity Index**: non disponibile gratis; usato l'ETF DBC.
- **Indici e valute cinesi**: lo storico Yahoo del CSI 300 e dello yuan offshore non è disponibile; sostituiti da ETF ASHR (dal 2013) e USD/CNY.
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
