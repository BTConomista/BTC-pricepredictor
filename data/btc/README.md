# Storico candele BTC

Generato da `scripts/download_btc_history.py` (rilanciarlo per aggiornare i file).

## Convenzioni

- `open_time` è l'**apertura** della candela, in **UTC**.
- Sono salvate solo candele **chiuse**.
- Candele settimanali: aprono il **lunedì 00:00 UTC**. Candele mensili: il giorno 1 alle 00:00 UTC.
- `volume` è espresso in BTC.

## File

### Bitstamp BTC/USD (storico più lungo con OHLCV)

- `bitstamp_btcusd_1M.csv`, `bitstamp_btcusd_1w.csv`: ricostruiti aggregando il 1d (Bitstamp non fornisce questi timeframe).
- `bitstamp_btcusd_1d.csv`, `bitstamp_btcusd_4h.csv`, `bitstamp_btcusd_1h.csv`: nativi.
- Inizio: 01/09/2011. La prima candela settimanale (29/08/2011) è parziale.

### Binance BTC/USDT (dal 17/08/2017)

- Tutti i timeframe nativi (`1M`, `1w`, `1d`, `4h`, `1h`).
- Colonne in più: `quote_volume` (in USDT), `trades` (numero di scambi), `taker_buy_volume` e `taker_buy_quote_volume` (volume aggressivo in acquisto: la parte in vendita è `volume − taker_buy_volume`). Servono per CVD e pressione in acquisto/vendita.
- Quotato in USDT, non in USD: in fasi di stress l'USDT può scostarsi da 1 $.

### Coin Metrics (dal 18/07/2010)

- `coinmetrics_btc_priceusd_1d.csv`: solo prezzo di riferimento giornaliero (`close`, misurato alle 00:00 UTC), nessun OHLC né volume. Serve a coprire il periodo 2010–2011 precedente a Bitstamp.

## Problemi noti di qualità

- **Bitstamp 2011–2012**: mercato molto illiquido, migliaia di ore con volume zero (la candela viene riempita con il prezzo precedente). Le candele intraday di quel periodo sono poco significative.
- **Bitstamp 05–08/01/2015**: exchange fermo dopo un hack; 3 candele giornaliere piatte con volume zero.
- **Binance 1h**: 128 ore mancanti (manutenzioni dell'exchange, la più lunga l'08–09/02/2018 di 33 ore). Il 1d non ha buchi.
- **Differenze tra exchange**: scarto mediano Bitstamp vs Binance sul close giornaliero circa 0,06%, ma fino al 9% a dicembre 2017 (premio dell'USDT e mercato frammentato).
- **Coin Metrics vs Bitstamp nel 2011**: scarti fino al 40%, perché in quegli anni il prezzo di riferimento era soprattutto Mt. Gox. I dati prima del 2013–2014 vanno usati con prudenza.
