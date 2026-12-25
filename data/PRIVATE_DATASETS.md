# Dati privati (non pubblicati)

Generato da `scripts/make_private_inventory.py`: solo metadati. I file sono in `data/private/`
(o nella cartella indicata da `BTC_PRIVATE_DIR`), esclusa da git con `.gitignore`: dati di exchange e
derivati, licenze "solo uso personale", dati di terzi o con permesso richiesto non si ripubblicano
in questo repository pubblico (vedi `reports/data-publications/` e `sentiment/README.md`).

**Vanno aggiornati OGNI GIORNO** con `python scripts/daily_update.py` (passi `binance_extra`, `deribit`,
`crypto_markets`, `polymarket`, `private_macro`, `private_flows`, `features`). Le fonti segnate "senza storico" conservano
solo pochi giorni o mesi, o sono istantanee: un giorno saltato non si recupera più.

Il container cloud in cui sono stati scaricati la prima volta è temporaneo: per conservarli serve
una copia privata fuori dal repository (disco locale o archivio privato), oppure riscaricarli con
gli stessi script.

Caricamento: `load_pit("private/<percorso>")` con lo stesso controllo fail-closed dei dati pubblici
(stati: `ok` ammesso; `rivista_senza_vintage` e `ora_non_verificata` rifiutati per default).

Aggiornato al 2026-12-25 04:32 UTC: 53 file.

## Senza storico alla fonte (11): non saltare un giorno

- `private/deribit/futures_btc_basis.csv`: istantanea: i futures scaduti spariscono dall'API
- `private/deribit/options_btc_by_expiry.csv`: istantanea: la catena opzioni non ha storico gratuito
- `private/deribit/options_btc_by_strike.csv`: istantanea: la catena opzioni non ha storico gratuito
- `private/okx/funding_btcusdt_swap.csv`: l'API conserva circa 3 mesi
- `private/okx/long_short_ratio_btc_1d.csv`: l'API conserva circa 180 giorni
- `private/okx/long_short_ratio_btc_1h.csv`: l'API conserva circa 30 giorni
- `private/okx/oi_volume_btc_1d.csv`: l'API conserva circa 180 giorni
- `private/okx/oi_volume_btc_1h.csv`: l'API conserva circa 30 giorni
- `private/okx/taker_volume_btc_1d.csv`: l'API conserva circa 70 giorni
- `private/okx/taker_volume_btc_1h.csv`: l'API conserva circa 3 giorni
- `private/polymarket/prices_1h.csv.gz`: l'API conserva il dettaglio orario per circa un mese

## atlanta_fed
Diritti: Atlanta Fed: solo uso personale ed educativo (licenza nel file)

- `private/atlanta_fed/mpt_long.csv.gz`: Atlanta Fed Market Probability Tracker: statistiche delle distribuzioni implicite nelle opzioni SOFR a 3 mesi per finestra trimestrale (formato lungo: field, value)
  - giornaliera, 2023-03-29 → 2026-12-23 00:00, 334.796 righe
  - disponibilità: giorno lavorativo successivo, 12:00 ET (ora non verificata); stato point-in-time: ora_non_verificata
- `private/atlanta_fed/mpt_summary.csv`: Atlanta Fed MPT, riepilogo giornaliero: tasso medio atteso (bps) e probabilità (%) di taglio/rialzo nelle prossime 4 finestre trimestrali (q1 = la più vicina)
  - giornaliera, 2023-03-29 → 2026-12-23 00:00, 941 righe
  - disponibilità: giorno lavorativo successivo, 12:00 ET (ora non verificata); stato point-in-time: ora_non_verificata

## binance
Diritti: archivio pubblico Binance (data.binance.vision); uso privato, ripubblicazione non verificata

- `private/binance/bookdepth_btcusdt_1h.csv`: Liquidità dell'order book del perpetuo BTCUSDT entro ±0,2–5% dal prezzo (media oraria) e squilibrio denaro/lettera
  - 1h, 2023-01-01 → 2026-12-23 23:00, 34.573 righe
  - disponibilità: fine dell'ora (media o OHLC delle osservazioni dell'ora); stato point-in-time: ok
- `private/binance/bvol_btc_1h.csv`: Indice di volatilità implicita BVOL (opzioni BTC Binance), OHLC orario
  - 1h, 2023-06-20 → 2026-12-23 23:00, 30.139 righe
  - disponibilità: fine dell'ora (media o OHLC delle osservazioni dell'ora); stato point-in-time: ok
- `private/binance/funding_btcusdt.csv`: Funding rate del perpetuo BTCUSDT (ufficiale + stime dal premium index, is_estimate)
  - 8h, 2019-12-31 → 2026-12-23 16:00, 7.648 righe
  - disponibilità: istante del regolamento; stato point-in-time: ok
- `private/binance/metrics_btcusdt_4h.csv`: Open interest e rapporti long/short del perpetuo BTCUSDT, barre di 4 ore
  - 4h, 2020-09-01 → 2026-12-23 20:00, 13.828 righe
  - disponibilità: chiusura della barra; fotografie note 5 minuti dopo; stato point-in-time: ok
- `private/binance/perp_btcusdt_1h.csv`: Perpetuo BTCUSDT Binance: OHLCV orario, taker buy, mark, index e premium index
  - 1h, 2020-01-01 → 2026-12-23 23:00, 61.176 righe
  - disponibilità: chiusura della candela oraria; stato point-in-time: ok
- `private/binance/spot_btcusdt_1h.csv`: Spot BTCUSDT Binance: OHLCV orario e volume taker in acquisto
  - 1h, 2017-08-17 → 2026-12-24 23:00, 81.877 righe
  - disponibilità: chiusura della candela oraria; stato point-in-time: ok

## bitfinex
Diritti: API pubblica Bitfinex; uso privato, ripubblicazione non verificata

- `private/bitfinex/margin_positions_btcusd_1h.csv`: Posizioni a margine long e short su BTC/USD di Bitfinex (BTC), ultimo valore dell'ora
  - 1h, 2016-11-06 → 2026-12-25 02:00, 88.790 righe
  - disponibilità: fine dell'ora; stato point-in-time: ok

## boj
Diritti: Banca del Giappone: riuso commerciale solo con permesso; uso privato

- `private/boj/m2_giappone.csv`: Banca del Giappone: M2/Average Amounts Outstanding/Money Stock (100 million yen)
  - mensile, 2003-04-01 → 2026-11-01 00:00, 284 righe
  - disponibilità: 15 del mese dopo, 09:00 Tokyo (prudente; rilascio verso il 7°-10° giorno lavorativo); stato point-in-time: rivista_senza_vintage

## coinbase
Diritti: API pubblica Coinbase Exchange; uso privato, ripubblicazione non verificata

- `private/coinbase/btc_usd_1h.csv`: Coinbase BTC-USD, candele orarie (ore senza scambi assenti)
  - 1h, 2015-07-20 → 2026-12-25 02:00, 100.156 righe
  - disponibilità: chiusura della candela oraria; stato point-in-time: ok
- `private/coinbase/usdt_usd_1h.csv`: Coinbase USDT-USD, candele orarie (ore senza scambi assenti)
  - 1h, 2021-05-01 → 2026-12-25 02:00, 49.456 righe
  - disponibilità: chiusura della candela oraria; stato point-in-time: ok

## deribit
Diritti: API pubblica Deribit; uso privato, ripubblicazione non verificata

- `private/deribit/dvol_btc_1h.csv`: DVOL BTC (Deribit): volatilità implicita a 30 giorni, OHLC orario
  - 1h, 2021-03-24 → 2026-12-25 01:00, 50.449 righe
  - disponibilità: chiusura dell'ora; stato point-in-time: ok
- `private/deribit/dvol_eth_1h.csv`: DVOL ETH (Deribit): volatilità implicita a 30 giorni, OHLC orario
  - 1h, 2021-03-24 → 2026-12-25 01:00, 50.449 righe
  - disponibilità: chiusura dell'ora; stato point-in-time: ok
- `private/deribit/funding_btc_perpetual_1h.csv`: Funding del perpetuo BTC-PERPETUAL di Deribit: interesse orario e a 8 ore
  - 1h, 2019-04-30 → 2026-12-25 01:00, 67.095 righe
  - disponibilità: fine dell'ora di maturazione; stato point-in-time: ok
- `private/deribit/futures_btc_basis.csv` (senza storico): Futures BTC Deribit (fotografie): basis sull'indice, annualizzato, open interest, volumi
  - evento, 2026-12-25 → 2026-12-25 02:27, 14 righe
  - disponibilità: istante della fotografia (nessuno storico: dal 15/12/2026); stato point-in-time: ok
- `private/deribit/options_btc_by_expiry.csv` (senza storico): Opzioni BTC Deribit per scadenza (fotografie): OI call/put, put/call, IV ATM, skew 25 delta, max pain
  - evento, 2026-12-25 → 2026-12-25 02:27, 13 righe
  - disponibilità: istante della fotografia (nessuno storico: dal 15/12/2026); stato point-in-time: ok
- `private/deribit/options_btc_by_strike.csv` (senza storico): Opzioni BTC Deribit per strike (fotografie): OI call/put totale e entro 30 giorni, gamma esposta
  - evento, 2026-12-25 → 2026-12-25 02:27, 90 righe
  - disponibilità: istante della fotografia (nessuno storico: dal 15/12/2026); stato point-in-time: ok

## derivati
Diritti: derivato da dati di exchange/fornitori senza diritti di ripubblicazione verificati: uso privato

- `private/derivati/ath_drawdown_1d.csv`: Massimo storico (massimi orari Coinbase; prima del 2017 vale il massimo 2013 di 1.163 USD), drawdown dal massimo (%) e giorni dal massimo
  - giornaliera, 2015-07-20 → 2026-12-24 00:00, 4.174 righe
  - disponibilità: fine giornata UTC; stato point-in-time: ok
- `private/derivati/etf_emissione_1d.csv`: Flussi netti degli ETF spot USA in BTC, rapporto con l'emissione giornaliera teorica (144 blocchi × sussidio), somma di 5 sedute e cumulato
  - giornaliera, 2024-01-11 → 2026-12-23 00:00, 744 righe
  - disponibilità: quella dei flussi ETF: giorno lavorativo successivo, 12:00 ET (ora non verificata); stato point-in-time: ora_non_verificata
- `private/derivati/iv_rv_1h.csv`: DVOL Deribit (IV a 30 giorni, %) contro volatilità realizzata passata a 7 e 30 giorni (rendimenti orari Coinbase, annualizzata %): differenza e rapporto
  - 1h, 2021-03-24 → 2026-12-25 01:00, 50.449 righe
  - disponibilità: fine dell'ora (la RV usa solo ore già chiuse); stato point-in-time: ok
- `private/derivati/m2_globale.csv`: M2 globale in miliardi USD = USA (H.6) + area euro (BCE) + Giappone (BoJ) ai cambi medi H.10 del mese; Cina esclusa. Valori correnti, senza vintage
  - mensile, 2005-01-01 → 2026-10-01 00:00, 262 righe
  - disponibilità: massimo delle disponibilità delle componenti e dei cambi del mese; stato point-in-time: rivista_senza_vintage
- `private/derivati/miner_1d.csv`: Puell multiple (emissione in USD / media 365 giorni), hashprice (ricavi dei miner in USD per PH/s al giorno), quota delle fee, emissione; blocchi stimati da hashrate e difficoltà
  - giornaliera, 2015-07-20 → 2026-12-24 00:00, 4.174 righe
  - disponibilità: massimo tra mempool (+2 giorni) e fine giornata del prezzo; stato point-in-time: ok
- `private/derivati/perp_basis_1h.csv`: Binance BTCUSDT perpetuo: mark/index - 1, perpetuo/spot - 1 (%), ultimo funding e somma dei funding su 7 e 30 giorni (%), annualizzato
  - 1h, 2020-01-01 → 2026-12-23 23:00, 61.176 righe
  - disponibilità: fine dell'ora; funding già regolato; stato point-in-time: ok
- `private/derivati/premio_coinbase_1h.csv`: Premio Coinbase: BTC-USD Coinbase / BTCUSDT Binance - 1 (%), anche corretto per USDT/USD (da 2021-05) e media mobile 24 ore
  - 1h, 2017-08-17 → 2026-12-24 23:00, 81.792 righe
  - disponibilità: fine dell'ora (massimo delle due borse); stato point-in-time: ok
- `private/derivati/premio_kimchi_1h.csv`: Premio kimchi: Upbit KRW-BTC / (Coinbase BTC-USD x KRW/USD) - 1 (%). Il cambio è l'ultimo H.10 già pubblicato (settimanale): include il movimento del won dei giorni di ritardo
  - 1h, 2017-09-25 → 2026-12-25 01:00, 80.891 righe
  - disponibilità: fine dell'ora; cambio H.10 solo dopo la pubblicazione; stato point-in-time: ok
- `private/derivati/volatilita_btc_1M.csv`: BTC 1M (Coinbase): ATR(14) di Wilder in USD e %, volatilità realizzata su 20 periodi annualizzata (%), escursione della candela (%)
  - mensile, 2015-07-01 → 2026-11-01 00:00, 137 righe
  - disponibilità: chiusura della candela; stato point-in-time: ok
- `private/derivati/volatilita_btc_1d.csv`: BTC 1d (Coinbase): ATR(14) di Wilder in USD e %, volatilità realizzata su 20 periodi annualizzata (%), escursione della candela (%)
  - giornaliera, 2015-07-20 → 2026-12-24 00:00, 4.176 righe
  - disponibilità: chiusura della candela; stato point-in-time: ok
- `private/derivati/volatilita_btc_1h.csv`: BTC 1h (Coinbase): ATR(14) di Wilder in USD e %, volatilità realizzata su 20 periodi annualizzata (%), escursione della candela (%)
  - 1h, 2015-07-20 → 2026-12-25 01:00, 100.155 righe
  - disponibilità: chiusura della candela; stato point-in-time: ok
- `private/derivati/volatilita_btc_1w.csv`: BTC 1w (Coinbase): ATR(14) di Wilder in USD e %, volatilità realizzata su 20 periodi annualizzata (%), escursione della candela (%)
  - settimanale, 2015-07-13 → 2026-12-14 00:00, 597 righe
  - disponibilità: chiusura della candela; stato point-in-time: ok
- `private/derivati/volatilita_btc_4h.csv`: BTC 4h (Coinbase): ATR(14) di Wilder in USD e %, volatilità realizzata su 20 periodi annualizzata (%), escursione della candela (%)
  - 4h, 2015-07-20 → 2026-12-24 20:00, 25.047 righe
  - disponibilità: chiusura della candela; stato point-in-time: ok

## ercot
Diritti: ERCOT, report pubblico MIS; condizioni di riuso non verificate: uso privato

- `private/ercot/dam_hub_prices_1d.csv`: ERCOT, prezzi day-ahead degli hub del Texas ($/MWh): media e massimo orario del giorno (HB_WEST = Texas occidentale, area dei grandi miner)
  - giornaliera, 2010-12-01 → 2026-12-19 00:00, 5.863 righe
  - disponibilità: giorno prima, 14:00 di Houston (asta day-ahead); stato point-in-time: ok

## etf
Diritti: TFTC CC BY 4.0 solo sui totali; dati di partenza SoSoValue/Farside, non ripubblicabili. Data provided by SoSoValue

- `private/etf/flussi_btc_spot_usa.csv`: Flussi netti giornalieri degli ETF spot Bitcoin USA, totale e per fondo, e patrimonio (USD)
  - giornaliera, 2024-01-11 → 2026-12-23 00:00, 744 righe
  - disponibilità: giorno lavorativo successivo, 12:00 ET (ora non verificata); stato point-in-time: ora_non_verificata

## kraken
Diritti: API pubblica Kraken Futures; uso privato, ripubblicazione non verificata

- `private/kraken/futures_pf_xbtusd_1h.csv`: Perpetuo PF_XBTUSD di Kraken Futures, orario: liquidazioni, volumi aggressivi, basis, open interest, conti long/short e top trader (BTC). Una sola piattaforma: vale il momento, non il volume di mercato
  - 1h, 2022-03-22 → 2026-12-25 01:00, 41.725 righe
  - disponibilità: fine dell'ora; stato point-in-time: ok

## mempool
Diritti: API pubblica mempool.space; uso privato, ripubblicazione non verificata

- `private/mempool/block_rewards.csv`: Ricompensa e fee medie per blocco (BTC) e altezza media, intervalli di mempool.space
  - giornaliera, 2009-01-03 → 2026-12-24 11:24, 6.560 righe
  - disponibilità: istante dell'intervallo +2 giorni di margine; stato point-in-time: ok
- `private/mempool/hashrate_difficulty_1d.csv`: Hashrate medio giornaliero (EH/s) e difficoltà in vigore (mempool.space)
  - giornaliera, 2009-01-03 → 2026-12-24 00:00, 6.565 righe
  - disponibilità: giorno successivo +1 giorno di margine (stima ricalcolata sui blocchi); stato point-in-time: ok

## okx
Diritti: API pubblica OKX; uso privato, ripubblicazione non verificata

- `private/okx/funding_btcusdt_swap.csv` (senza storico): Funding del perpetuo BTC-USDT-SWAP di OKX (l'API conserva ~3 mesi: archivio da dic 2026)
  - 8h, 2026-09-22 → 2026-12-25 00:00, 281 righe
  - disponibilità: istante del regolamento; stato point-in-time: ok
- `private/okx/long_short_ratio_btc_1d.csv` (senza storico): OKX, contratti BTC: rapporto conti long/short (1d)
  - giornaliera, 2026-06-28 → 2026-12-23 16:00, 179 righe
  - disponibilità: chiusura del periodo (giorni OKX: 16:00 UTC); stato point-in-time: ok
- `private/okx/long_short_ratio_btc_1h.csv` (senza storico): OKX, contratti BTC: rapporto conti long/short (1h)
  - 1h, 2026-11-25 → 2026-12-25 02:00, 719 righe
  - disponibilità: chiusura dell'ora; stato point-in-time: ok
- `private/okx/oi_volume_btc_1d.csv` (senza storico): OKX, contratti BTC: open interest e volume in USD (1d)
  - giornaliera, 2026-06-28 → 2026-12-23 16:00, 179 righe
  - disponibilità: chiusura del periodo (giorni OKX: 16:00 UTC); stato point-in-time: ok
- `private/okx/oi_volume_btc_1h.csv` (senza storico): OKX, contratti BTC: open interest e volume in USD (1h)
  - 1h, 2026-11-25 → 2026-12-25 02:00, 719 righe
  - disponibilità: chiusura dell'ora; stato point-in-time: ok
- `private/okx/taker_volume_btc_1d.csv` (senza storico): OKX, contratti BTC: volume taker in vendita e in acquisto (1d)
  - giornaliera, 2026-10-14 → 2026-12-23 16:00, 71 righe
  - disponibilità: chiusura del periodo (giorni OKX: 16:00 UTC); stato point-in-time: ok
- `private/okx/taker_volume_btc_1h.csv` (senza storico): OKX, contratti BTC: volume taker in vendita e in acquisto (1h)
  - 1h, 2026-12-22 → 2026-12-25 02:00, 71 righe
  - disponibilità: chiusura dell'ora; stato point-in-time: ok

## polymarket
Diritti: API pubblica Polymarket; uso privato, ripubblicazione non verificata

- `private/polymarket/markets.csv`: Polymarket: inventario operativo corrente (non point-in-time)
  - evento, 2026-12-25 → 2026-12-25 02:49, 17.260 righe
  - disponibilità: inventario operativo; vintage storici non verificati; stato point-in-time: rischio_hindsight
- `private/polymarket/markets_snapshots.csv`: Polymarket: osservazioni dei metadati a ogni acquisizione; filtrare per mercato
  - evento, 2026-12-25 → 2026-12-25 02:49, 17.260 righe
  - disponibilità: acquisizione effettiva; nessuna retrodatazione; stato point-in-time: ok
- `private/polymarket/prices_12h.csv.gz`: Polymarket: prezzo a 12 ore (probabilità implicita del primo esito) dei mercati BTC su livelli di prezzo: tocco nel mese/settimana/giorno, sopra soglia, fasce
  - 8h, 2022-12-29 → 2026-12-24 12:22, 238.186 righe
  - disponibilità: fine del bucket (date + durata); stato point-in-time: ok
- `private/polymarket/prices_1h.csv.gz` (senza storico): Polymarket: prezzo orario (solo ultimo mese per giro) (probabilità implicita del primo esito) dei mercati BTC su livelli di prezzo: tocco nel mese/settimana/giorno, sopra soglia, fasce
  - 1h, 2026-11-25 → 2026-12-25 01:00, 166.588 righe
  - disponibilità: fine del bucket (date + durata); stato point-in-time: ok

## sf_fed
Diritti: SF Fed su dati di mercato Refinitiv/CME: diritti di terzi, solo uso privato

- `private/sf_fed/usmpd_comunicati.csv`: SF Fed USMPD (Statements): variazioni di tassi (FF, ED/SOFR, OIS), Treasury, TIPS, S&P 500, DXY, EURUSD, USDJPY nella finestra intorno all'evento
  - trimestrale, 1994-02-04 → 2026-12-09 19:00, 281 righe
  - disponibilità: istante dell'evento + 3 ore (prudente); stato point-in-time: ok
- `private/sf_fed/usmpd_conferenze_stampa.csv`: SF Fed USMPD (Press Conferences): variazioni di tassi (FF, ED/SOFR, OIS), Treasury, TIPS, S&P 500, DXY, EURUSD, USDJPY nella finestra intorno all'evento
  - trimestrale, 2011-04-27 → 2026-12-09 19:30, 97 righe
  - disponibilità: istante dell'evento + 3 ore (prudente); stato point-in-time: ok
- `private/sf_fed/usmpd_eventi_monetari.csv`: SF Fed USMPD (Monetary Events): variazioni di tassi (FF, ED/SOFR, OIS), Treasury, TIPS, S&P 500, DXY, EURUSD, USDJPY nella finestra intorno all'evento
  - trimestrale, 1994-02-04 → 2026-12-09 19:00, 281 righe
  - disponibilità: istante dell'evento + 3 ore (prudente); stato point-in-time: ok
- `private/sf_fed/usmpd_verbali.csv`: SF Fed USMPD (Minutes): variazioni di tassi (FF, ED/SOFR, OIS), Treasury, TIPS, S&P 500, DXY, EURUSD, USDJPY nella finestra intorno all'evento
  - trimestrale, 2001-02-01 → 2026-11-18 19:00, 208 righe
  - disponibilità: istante dell'evento + 3 ore (prudente); stato point-in-time: ok

## upbit
Diritti: API pubblica Upbit; uso privato, ripubblicazione non verificata

- `private/upbit/krw_btc_1d.csv`: Upbit KRW-BTC, candele giornaliere (giorno UTC): prezzo in won e volumi
  - giornaliera, 2017-09-25 → 2026-12-24 00:00, 3.378 righe
  - disponibilità: chiusura della candela; stato point-in-time: ok
- `private/upbit/krw_btc_1h.csv`: Upbit KRW-BTC, candele orarie: prezzo in won e volumi
  - 1h, 2017-09-25 → 2026-12-25 02:00, 80.930 righe
  - disponibilità: chiusura della candela; stato point-in-time: ok
