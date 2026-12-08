# Storico candele BTC

Generato da due script (rilanciarli per aggiornare i file):

- `scripts/download_btc_history.py`: Bitstamp, Binance, Coin Metrics;
- `scripts/download_btc_sources.py`: CoinMarketCap, Bitfinex, Coinbase, OKX, Yahoo Finance, Blockchain.com.

Il confronto tra piattaforme si fa con `scripts/compare_sources.py --tf 1d` (o `1h`, `4h`); i risultati vanno in `quality/`.

## Convenzioni

- `open_time` è l'**apertura** della candela, in **UTC**.
- Sono salvate solo candele **chiuse**.
- Candele settimanali: aprono il **lunedì 00:00 UTC**. Candele mensili: il giorno 1 alle 00:00 UTC.
- Quando una fonte non fornisce un timeframe, lo si ricostruisce aggregando quello inferiore (1w e 1M dal 1d; per Coinbase e CoinMarketCap il 4h dal 1h).
- La prima candela settimanale/mensile di ogni fonte può essere parziale (inizia a metà settimana o mese).
- `volume` è espresso in BTC; `volume_usd` (CoinMarketCap, Yahoo) in dollari.

## Fonti

Tutte gratuite e senza chiave API.

- **CoinMarketCap BTC/USD (aggregato)**:
  - 1d dal 13/07/2010, 1h dal 27/04/2013;
  - prezzo medio ponderato tra molti exchange, più market cap e supply circolante.
- **Coin Metrics (aggregato)**: solo close giornaliero, dal 18/07/2010.
- **Blockchain.com (aggregato)**: prezzo *medio* giornaliero tra exchange (non un close), dal 18/08/2010.
- **Bitstamp BTC/USD (exchange)**:
  - dal 01/09/2011, 1h, 4h e 1d nativi;
  - è lo storico più lungo di un singolo exchange.
- **Bitfinex BTC/USD (exchange)**: dal 31/03/2013, 1h, 4h e 1d nativi.
- **Coinbase BTC/USD (exchange)**: dal 20/07/2015, 1h e 1d nativi.
- **Binance BTC/USDT (exchange)**:
  - dal 17/08/2017, tutti i timeframe nativi;
  - include `trades` e il volume taker in acquisto (`taker_buy_volume`): la parte in vendita è `volume − taker_buy_volume`.
- **OKX BTC/USDT (exchange)**: dal 11/01/2018, 1h, 4h e 1d nativi.
- **Yahoo Finance BTC-USD (aggregato)**:
  - 1d dal 17/09/2014;
  - **non è una fonte indipendente**: coincide con CoinMarketCap nel 99,9% dei giorni. Per questo è escluso dal confronto.

Fonti provate e scartate:

- **CoinGecko**: gratis solo l'ultimo anno.
- **CryptoCompare/CoinDesk**: serve una chiave API.
- **CoinPaprika**: gratis solo le ultime 24 ore.
- **Kraken**: l'API dà solo le ultime 720 candele.
- **Gemini**: solo storico recente.
- **Bybit**: bloccato da questa rete.
- **Bitcoincharts**, l'archivio storico di Mt. Gox: non raggiungibile.

## Come leggere il confronto tra piattaforme

Per ogni candela si calcola la mediana tra le fonti disponibili (almeno 3) e lo scostamento di ciascuna fonte, separatamente per close, high e low. Con soglia 3%:

- **`single_source`**: una sola fonte si discosta, le altre concordano. È un problema di quella piattaforma: errore nei dati, exchange fermo o flash crash locale. **Questi valori non vanno usati come supporti/resistenze**, perché il mercato nel suo complesso non ha mai toccato quel prezzo.
- **`multi_source`**: più fonti si discostano. È un mercato frammentato (es. coppie USDT quando il Tether perde l'ancoraggio) o un movimento così veloce che gli exchange non riescono ad allinearsi.

## Risultati principali

In condizioni normali le piattaforme coincidono quasi perfettamente: lo scarto mediano sul close giornaliero è tra lo 0,03% e lo 0,1%. Le anomalie si concentrano in periodi e piattaforme precise.

- **Prima del 2014 i dati sono incerti.**
  - Bitstamp nel 2011–2012 si discosta spesso dalle altre fonti (mercato illiquido, migliaia di ore senza scambi).
  - CoinMarketCap nel 2013 diverge da Bitstamp e Bitfinex, verosimilmente perché includeva Mt. Gox, che quotava a premio quando i prelievi erano bloccati.
  - Conclusione: quale fosse il "prezzo di BTC" prima del 2014 dipende dalla fonte.
- **Bitfinex 2017–2019**: centinaia di ore fuori linea, quasi sempre a premio. In quel periodo l'exchange aveva problemi con banche e prelievi in dollari e con i dubbi sul Tether, quindi i dollari depositati su Bitfinex valevano "meno" di quelli altrove.
- **Flash crash su una sola piattaforma** (esempi):
  - 15/04/2017: Coinbase (allora GDAX) segna un minimo di pochi centesimi;
  - 22/05/2018: OKX, minimo −24% rispetto alle altre;
  - 10/10/2021: Bitstamp, −6%;
  - 10/10/2025, il giorno del record di liquidazioni: Bitstamp, −5%.
- **Eventi di mercato reali** (più fonti coinvolte):
  - crollo del 18/08/2015;
  - hack di Bitfinex del 02/08/2016;
  - perdita di ancoraggio del Tether del 15/10/2018, quando BTC/USDT è schizzato in alto su Binance, OKX e Bitfinex;
  - crollo Covid del 12–13/03/2020.
- **Errore recente nei dati di Coinbase**: la candela giornaliera del 13/11/2026 ha close 64.113 $, mentre le altre fonti e le candele orarie della stessa Coinbase danno circa 68.230 $. È un errore del dato giornaliero dell'API, non un movimento reale.
- **CoinMarketCap durante i movimenti veloci**: essendo un aggregato a istantanee, in alcune ore di crollo il suo close resta indietro di qualche punto percentuale rispetto agli exchange (es. 24/09/2019).

## Problemi noti di qualità per singola fonte

- **Bitstamp 05–08/01/2015**: exchange fermo dopo un hack; 3 candele giornaliere piatte con volume zero.
- **Binance 1h**: 128 ore mancanti (manutenzioni, la più lunga l'08–09/02/2018 di 33 ore). Il 1d non ha buchi.
- **Coppie USDT (Binance, OKX)**: quotate in USDT, non in USD; in fasi di stress l'USDT si è scostato da 1 $ (es. ottobre 2018).
- **Blockchain.com**: è un prezzo medio giornaliero, non confrontabile direttamente con i close.

## Proposta per una serie di riferimento

Per lo studio di lungo periodo, una serie "consolidata" costruita come mediana tra le fonti disponibili in ogni momento, escludendo i valori `single_source`. In alternativa, Bitstamp dal 2014 in poi (scarto minimo dalla mediana e storico lungo), integrato da CoinMarketCap/Coin Metrics per il 2010–2013.
