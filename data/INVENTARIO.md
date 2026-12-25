# Inventario dei dati raccolti

Generato da `scripts/make_inventory.py` a partire da `data/external/catalog.csv`. Non modificarlo a mano.

- **467 serie esterne** più i prezzi BTC da 9 fonti.
- Stato point-in-time: ok 327, serve vintage 70, rivista 40, **hindsight** 19, tutte le versioni 11.
  - *ok*: utilizzabile per addestrare.
  - *serve vintage*: rivista dopo l'uscita; prima di usarla servono le versioni storiche ALFRED.
  - *rivista*: rivista da una fonte che non conserva le versioni passate.
  - *hindsight*: ricostruita col senno di poi, da escludere.
  - *tutte le versioni*: tabella delle versioni ALFRED, da leggere con `as_known_at()`.
  - Versioni ALFRED: la data di uscita viene da ALFRED, l'ora è assegnata per serie e non verificata uscita per uscita (`release_time_verified = False`).

Colonne: serie, descrizione, frequenza, periodo coperto, stato.

## Indice

- [Prezzi BTC](#prezzi-btc)
- [Macro USA: inflazione](#macro-usa-inflazione)
- [Versioni storiche ALFRED (macro USA)](#versioni-storiche-alfred-macro-usa)
- [Macro USA: lavoro](#macro-usa-lavoro)
- [Crescita, PIL, fiducia, immobiliare](#crescita-pil-fiducia-immobiliare)
- [Aspettative (inflazione, tassi, case, lavoro, borsa)](#aspettative-inflazione-tassi-case-lavoro-borsa)
- [Debito pubblico e conti pubblici](#debito-pubblico-e-conti-pubblici)
- [Politica monetaria e liquidità](#politica-monetaria-e-liquidità)
- [Tassi e obbligazioni USA](#tassi-e-obbligazioni-usa)
- [Tassi esteri (Europa, Giappone)](#tassi-esteri-europa-giappone)
- [Credito e stress finanziario](#credito-e-stress-finanziario)
- [Volatilità e incertezza](#volatilità-e-incertezza)
- [Calendario eventi macro (FOMC)](#calendario-eventi-macro-fomc)
- [Azionario USA](#azionario-usa)
- [Grandi tecnologiche](#grandi-tecnologiche)
- [Azionario estero](#azionario-estero)
- [Futures (indici, Treasury, valute)](#futures-indici-treasury-valute)
- [Posizionamento, open interest e funding (CFTC, Binance)](#posizionamento-open-interest-e-funding-cftc-binance)
- [Capitalizzazioni di mercato](#capitalizzazioni-di-mercato)
- [Valute](#valute)
- [Metalli](#metalli)
- [Energia e materie prime](#energia-e-materie-prime)
- [Mining (aziende e hardware)](#mining-aziende-e-hardware)
- [Crypto, ETF e azioni legate a BTC](#crypto-etf-e-azioni-legate-a-btc)
- [Dominance (BTC, ETH, altcoin, stablecoin)](#dominance-btc-eth-altcoin-stablecoin)
- [On-chain](#on-chain)
- [Sentiment e attenzione](#sentiment-e-attenzione)
- [Placebo (controllo dei falsi positivi)](#placebo-controllo-dei-falsi-positivi)

## Prezzi BTC

Fonti incrociate per scovare gli errori di una sola piattaforma (`data/btc/`).

- `binance_btcusdt_1M.csv`: 2017-08-01 → 2026-11-01, 112 righe
- `binance_btcusdt_1d.csv`: 2017-08-17 → 2026-12-24, 3,417 righe
- `binance_btcusdt_1h.csv`: 2017-08-17 → 2026-12-25, 81,880 righe
- `binance_btcusdt_1w.csv`: 2017-08-14 → 2026-12-14, 488 righe
- `binance_btcusdt_4h.csv`: 2017-08-17 → 2026-12-25, 20,486 righe
- `bitfinex_btcusd_1M.csv`: 2013-03-01 → 2026-11-01, 165 righe
- `bitfinex_btcusd_1d.csv`: 2013-03-31 → 2026-12-24, 5,010 righe
- `bitfinex_btcusd_1h.csv`: 2013-03-31 → 2026-12-25, 120,043 righe
- `bitfinex_btcusd_1w.csv`: 2013-03-25 → 2026-12-14, 717 righe
- `bitfinex_btcusd_4h.csv`: 2013-01-14 → 2026-12-25, 30,500 righe
- `bitstamp_btcusd_1M.csv`: 2011-09-01 → 2026-11-01, 183 righe
- `bitstamp_btcusd_1d.csv`: 2011-09-01 → 2026-12-24, 5,594 righe
- `bitstamp_btcusd_1h.csv`: 2011-09-01 → 2026-12-25, 134,260 righe
- `bitstamp_btcusd_1w.csv`: 2011-08-29 → 2026-12-14, 799 righe
- `bitstamp_btcusd_4h.csv`: 2011-09-01 → 2026-12-25, 33,565 righe
- `blockchaincom_btc_priceavg_1d.csv`: 2010-08-18 → 2026-12-07, 5,956 righe
- `coinbase_btcusd_1M.csv`: 2015-07-01 → 2026-11-01, 137 righe
- `coinbase_btcusd_1d.csv`: 2015-07-20 → 2026-12-24, 4,176 righe
- `coinbase_btcusd_1h.csv`: 2015-07-20 → 2026-12-25, 100,157 righe
- `coinbase_btcusd_1w.csv`: 2015-07-20 → 2026-12-14, 596 righe
- `coinbase_btcusd_4h.csv`: 2015-07-20 → 2026-12-25, 25,048 righe
- `coinmarketcap_btcusd_1M.csv`: 2010-07-01 → 2026-11-01, 197 righe
- `coinmarketcap_btcusd_1d.csv`: 2010-07-13 → 2026-12-24, 6,009 righe
- `coinmarketcap_btcusd_1h.csv`: 2013-04-27 → 2026-12-25, 118,935 righe
- `coinmarketcap_btcusd_1w.csv`: 2010-07-12 → 2026-12-14, 858 righe
- `coinmarketcap_btcusd_4h.csv`: 2013-04-27 → 2026-12-25, 29,751 righe
- `coinmetrics_btc_priceusd_1d.csv`: 2010-07-18 → 2026-12-24, 6,004 righe
- `okx_btcusdt_1M.csv`: 2018-01-01 → 2026-11-01, 107 righe
- `okx_btcusdt_1d.csv`: 2018-01-11 → 2026-12-24, 3,270 righe
- `okx_btcusdt_1h.csv`: 2018-01-11 → 2026-12-25, 78,473 righe
- `okx_btcusdt_1w.csv`: 2018-01-08 → 2026-12-14, 467 righe
- `okx_btcusdt_4h.csv`: 2018-01-11 → 2026-12-25, 19,619 righe
- `yahoo_btcusd_1M.csv`: 2014-09-01 → 2026-11-01, 147 righe
- `yahoo_btcusd_1d.csv`: 2014-09-17 → 2026-12-23, 4,481 righe
- `yahoo_btcusd_1w.csv`: 2014-09-15 → 2026-12-14, 640 righe

## Macro USA: inflazione

- `bea_nipa/pce_redditi.csv`: BEA, mensile: indici dei prezzi PCE e core PCE (2017=100), consumi e redditi (milioni USD annualizzati), tasso di risparmio (%) (mensile, 2005-01-01 → 2026-11-01; rivista)
- `ecb_politica/hicp.csv`: Inflazione area euro HICP, totale e core (senza energia e alimentari), variazione annua %. Source: ECB statistics (mensile, 2005-01-01 → 2026-11-01; rivista)
- `fred/CPIAUCSL.csv`: CPI headline (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/CPILFESL.csv`: CPI core (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/MICH.csv`: Aspettative di inflazione 1 anno (Michigan) (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/PCEPI.csv`: PCE headline (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/PCEPILFE.csv`: PCE core (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/PPIFIS.csv`: PPI final demand (mensile, 2009-11-01 → 2026-11-01; serve vintage)
- `fred/T10YIE.csv`: Breakeven inflation 10 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `fred/T5YIE.csv`: Breakeven inflation 5 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `fred/T5YIFR.csv`: Inflazione attesa 5y5y forward (giornaliera, 2005-01-03 → 2026-12-24; ok)

## Versioni storiche ALFRED (macro USA)

- `alfred/CPIAUCSL_first_release.csv`: CPI, indice dei prezzi al consumo (destagionalizzato): prima pubblicazione di ogni periodo (ALFRED) (mensile, 2005-01-01 → 2026-11-01; ok)
- `alfred/CPIAUCSL_vintages.csv`: CPI, indice dei prezzi al consumo (destagionalizzato): tutte le versioni pubblicate (ALFRED) (mensile, 2005-01-01 → 2026-11-01; tutte le versioni)
- `alfred/CPILFESL_first_release.csv`: CPI core, esclusi alimentari ed energia (destagionalizzato): prima pubblicazione di ogni periodo (ALFRED) (mensile, 2005-01-01 → 2026-11-01; ok)
- `alfred/CPILFESL_vintages.csv`: CPI core, esclusi alimentari ed energia (destagionalizzato): tutte le versioni pubblicate (ALFRED) (mensile, 2005-01-01 → 2026-11-01; tutte le versioni)
- `alfred/GDPC1_first_release.csv`: PIL reale USA (miliardi di USD 2017, trimestrale, tasso annualizzato): prima pubblicazione di ogni periodo (ALFRED) (trimestrale, 2005-01-01 → 2026-07-01; ok)
- `alfred/GDPC1_vintages.csv`: PIL reale USA (miliardi di USD 2017, trimestrale, tasso annualizzato): tutte le versioni pubblicate (ALFRED) (trimestrale, 2005-01-01 → 2026-07-01; tutte le versioni)
- `alfred/ICSA_first_release.csv`: Richieste iniziali di sussidi di disoccupazione (settimanali, destagionalizzate): prima pubblicazione di ogni periodo (ALFRED) (settimanale, 2009-05-30 → 2026-12-19; ok)
- `alfred/ICSA_vintages.csv`: Richieste iniziali di sussidi di disoccupazione (settimanali, destagionalizzate): tutte le versioni pubblicate (ALFRED) (settimanale, 2005-01-01 → 2026-12-19; tutte le versioni)
- `alfred/INDPRO_first_release.csv`: Produzione industriale USA (indice): prima pubblicazione di ogni periodo (ALFRED) (mensile, 2005-01-01 → 2026-11-01; ok)
- `alfred/INDPRO_vintages.csv`: Produzione industriale USA (indice): tutte le versioni pubblicate (ALFRED) (mensile, 2005-01-01 → 2026-11-01; tutte le versioni)
- `alfred/M2SL_first_release.csv`: M2 USA (miliardi di USD, destagionalizzato): prima pubblicazione di ogni periodo (ALFRED) (mensile, 2005-01-01 → 2026-11-01; ok)
- `alfred/M2SL_vintages.csv`: M2 USA (miliardi di USD, destagionalizzato): tutte le versioni pubblicate (ALFRED) (mensile, 2005-01-01 → 2026-11-01; tutte le versioni)
- `alfred/PAYEMS_first_release.csv`: Occupati non agricoli (payrolls, migliaia): prima pubblicazione di ogni periodo (ALFRED) (mensile, 2005-01-01 → 2026-11-01; ok)
- `alfred/PAYEMS_vintages.csv`: Occupati non agricoli (payrolls, migliaia): tutte le versioni pubblicate (ALFRED) (mensile, 2005-01-01 → 2026-11-01; tutte le versioni)
- `alfred/PCEPILFE_first_release.csv`: Deflatore PCE core, esclusi alimentari ed energia (indice): prima pubblicazione di ogni periodo (ALFRED) (mensile, 2005-01-01 → 2026-11-01; ok)
- `alfred/PCEPILFE_vintages.csv`: Deflatore PCE core, esclusi alimentari ed energia (indice): tutte le versioni pubblicate (ALFRED) (mensile, 2005-01-01 → 2026-11-01; tutte le versioni)
- `alfred/PCEPI_first_release.csv`: Deflatore dei consumi PCE (indice): prima pubblicazione di ogni periodo (ALFRED) (mensile, 2005-01-01 → 2026-11-01; ok)
- `alfred/PCEPI_vintages.csv`: Deflatore dei consumi PCE (indice): tutte le versioni pubblicate (ALFRED) (mensile, 2005-01-01 → 2026-11-01; tutte le versioni)
- `alfred/RSAFS_first_release.csv`: Vendite al dettaglio e ristorazione USA (milioni di USD): prima pubblicazione di ogni periodo (ALFRED) (mensile, 2005-01-01 → 2026-11-01; ok)
- `alfred/RSAFS_vintages.csv`: Vendite al dettaglio e ristorazione USA (milioni di USD): tutte le versioni pubblicate (ALFRED) (mensile, 2005-01-01 → 2026-11-01; tutte le versioni)
- `alfred/UNRATE_first_release.csv`: Tasso di disoccupazione USA (%): prima pubblicazione di ogni periodo (ALFRED) (mensile, 2005-01-01 → 2026-11-01; ok)
- `alfred/UNRATE_vintages.csv`: Tasso di disoccupazione USA (%): tutte le versioni pubblicate (ALFRED) (mensile, 2005-01-01 → 2026-11-01; tutte le versioni)

## Macro USA: lavoro

- `fred/CCSA.csv`: Continuing claims (settimanale, 2005-01-01 → 2026-12-12; serve vintage)
- `fred/CES0500000003.csv`: Average hourly earnings (mensile, 2006-03-01 → 2026-11-01; serve vintage)
- `fred/ECIALLCIV.csv`: Employment Cost Index (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/ICSA.csv`: Initial jobless claims (settimanale, 2005-01-01 → 2026-12-19; serve vintage)
- `fred/JTSJOL.csv`: JOLTS job openings (mensile, 2005-01-01 → 2026-10-01; serve vintage)
- `fred/PAYEMS.csv`: Non-farm payrolls (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/UNRATE.csv`: Tasso di disoccupazione (mensile, 2005-01-01 → 2026-11-01; serve vintage)

## Crescita, PIL, fiducia, immobiliare

- `bea_nipa/pil.csv`: BEA, trimestrale: PIL nominale e reale e spesa federale per interessi (milioni USD annualizzati) (trimestrale, 2005-01-01 → 2026-07-01; rivista)
- `census/vendite_dettaglio.csv`: Census: vendite al dettaglio e ristorazione, totale e senza auto (milioni USD, destagionalizzate) (mensile, 2005-01-01 → 2026-11-01; rivista)
- `fed_board/g17_produzione.csv`: G.17 Fed: produzione industriale (2017=100) e utilizzo della capacità (%), destagionalizzati (mensile, 2005-01-01 → 2026-11-01; rivista)
- `fred/CHNGDPNQDSMEI.csv`: PIL nominale Cina (trimestrale, OECD; si ferma al 2023) (trimestrale, 2005-01-01 → 2023-07-01; serve vintage)
- `fred/CLVMNACSCAB1GQDE.csv`: PIL reale Germania (trimestrale) (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/CLVMNACSCAB1GQEA19.csv`: PIL reale area euro (trimestrale) (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/GDP.csv`: PIL nominale USA (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/GDPC1.csv`: PIL reale USA (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/INDPRO.csv`: Produzione industriale (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/JPNRGDPEXP.csv`: PIL reale Giappone (trimestrale) (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/NGDPRSAXDCGBQ.csv`: PIL reale Regno Unito (trimestrale) (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/PSAVERT.csv`: Tasso di risparmio delle famiglie (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/RECPROUSM156N.csv`: Probabilità di recessione (smoothed) (mensile, 2005-01-01 → 2026-10-01; serve vintage)
- `fred/RSAFS.csv`: Vendite al dettaglio (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/TOTALSA.csv`: Vendite di auto (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `nyfed_modelli/gscpi.csv`: Global Supply Chain Pressure Index (deviazioni standard dalla media); ristimato ogni mese. Fonte: NY Fed (mensile, 2005-01-01 → 2026-11-01; rivista)
- `census/edilizia.csv`: Census: cantieri aperti e permessi di costruzione (migliaia, annualizzati, destagionalizzati) (mensile, 2005-01-01 → 2026-11-01; rivista)
- `fred/CSUSHPINSA.csv`: Case-Shiller national (mensile, 2005-01-01 → 2026-09-01; serve vintage)
- `fred/CSUSHPISA.csv`: Prezzi delle case Case-Shiller (destagionalizzato) (mensile, 2005-01-01 → 2026-09-01; serve vintage)
- `fred/CUSR0000SAH1.csv`: CPI: componente abitazione (shelter) (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/HOUST.csv`: Housing starts (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/HSN1F.csv`: Vendite di case nuove (annualizzate, migliaia) (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/MORTGAGE30US.csv`: Mutuo 30 anni (settimanale, 2005-01-06 → 2026-12-24; ok)
- `fred/MSACSR.csv`: Mesi di offerta di case nuove (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/MSPUS.csv`: Prezzo mediano delle case vendute (trimestrale) (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/PERMIT.csv`: Permessi di costruzione (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/UMCSENT.csv`: Fiducia consumatori Michigan (mensile, 2005-01-01 → 2026-11-01; serve vintage)

## Aspettative (inflazione, tassi, case, lavoro, borsa)

- `fred/EXPINF10YR.csv`: Inflazione attesa a 10 anni (modello Fed di Cleveland) (mensile, 2005-01-01 → 2026-12-01; serve vintage)
- `fred/EXPINF1YR.csv`: Inflazione attesa a 1 anno (modello Fed di Cleveland) (mensile, 2005-01-01 → 2026-12-01; serve vintage)
- `fred/EXPINF2YR.csv`: Inflazione attesa a 2 anni (modello Fed di Cleveland) (mensile, 2005-01-01 → 2026-12-01; serve vintage)
- `fred/EXPINF5YR.csv`: Inflazione attesa a 5 anni (modello Fed di Cleveland) (mensile, 2005-01-01 → 2026-12-01; serve vintage)
- `fred/GACDFSA066MSFRBPHI.csv`: Fed di Philadelphia: attività manifatturiera attuale (diffusione) (mensile, 2005-01-01 → 2026-12-01; serve vintage)
- `fred/GAFDFSA066MSFRBPHI.csv`: Fed di Philadelphia: attività manifatturiera attesa a 6 mesi (diffusione) (mensile, 2005-01-01 → 2026-12-01; serve vintage)
- `nyfed_sce/gov_debt_growth.csv`: Sondaggio Fed di New York: crescita attesa del debito pubblico USA (mediana) (mensile, 2013-06-01 → 2026-11-01; ok)
- `nyfed_sce/home_price_1y.csv`: Sondaggio Fed di New York: variazione attesa dei prezzi delle case a 1 anno (mediana) (mensile, 2013-06-01 → 2026-11-01; ok)
- `nyfed_sce/infl_1y.csv`: Sondaggio Fed di New York: inflazione attesa a 1 anno (mediana) (mensile, 2013-06-01 → 2026-11-01; ok)
- `nyfed_sce/infl_3y.csv`: Sondaggio Fed di New York: inflazione attesa a 3 anni (mediana) (mensile, 2013-06-01 → 2026-11-01; ok)
- `nyfed_sce/rates_higher_prob.csv`: Sondaggio Fed di New York: probabilità di tassi sui risparmi più alti entro 1 anno (media) (mensile, 2013-06-01 → 2026-11-01; ok)
- `nyfed_sce/stocks_higher_prob.csv`: Sondaggio Fed di New York: probabilità che le azioni USA salgano entro 1 anno (media) (mensile, 2013-06-01 → 2026-11-01; ok)
- `nyfed_sce/unemp_higher_prob.csv`: Sondaggio Fed di New York: probabilità che la disoccupazione salga entro 1 anno (media) (mensile, 2013-06-01 → 2026-11-01; ok)

## Debito pubblico e conti pubblici

- `fred/A091RC1Q027SBEA.csv`: Spesa federale USA per interessi (trimestrale, annualizzata) (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/FYOIGDA188S.csv`: Spesa federale USA per interessi in % del PIL (annuale) (annuale, 2005-01-01 → 2025-01-01; serve vintage)
- `fred/GFDEBTN.csv`: Debito federale (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/GFDEGDQ188S.csv`: Debito/PIL (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/GGGDTACNA188N.csv`: Debito pubblico/PIL Cina (FMI, annuale) (annuale, 2005-01-01 → 2024-01-01; serve vintage)
- `fred/GGGDTADEA188N.csv`: Debito pubblico/PIL Germania (FMI, annuale) (annuale, 2005-01-01 → 2024-01-01; serve vintage)
- `fred/GGGDTAFRA188N.csv`: Debito pubblico/PIL Francia (FMI, annuale) (annuale, 2005-01-01 → 2023-01-01; serve vintage)
- `fred/GGGDTAGBA188N.csv`: Debito pubblico/PIL Regno Unito (FMI, annuale) (annuale, 2005-01-01 → 2024-01-01; serve vintage)
- `fred/GGGDTAITA188N.csv`: Debito pubblico/PIL Italia (FMI, annuale) (annuale, 2005-01-01 → 2024-01-01; serve vintage)
- `fred/GGGDTAJPA188N.csv`: Debito pubblico/PIL Giappone (FMI, annuale) (annuale, 2005-01-01 → 2023-01-01; serve vintage)
- `fred/GGGDTAUSA188N.csv`: Debito pubblico/PIL USA (FMI, annuale) (annuale, 2005-01-01 → 2024-01-01; serve vintage)
- `fred/MTSDS133FMS.csv`: Deficit/surplus federale mensile (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `treasury/debt_to_penny.csv`: Debito federale USA giornaliero: totale, detenuto dal pubblico, intragovernativo (USD) (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `treasury_fiscale/deficit_mensile.csv`: Entrate, uscite e deficit federale mensile in USD (positivo = deficit; Monthly Treasury Statement) (mensile, 2015-03-01 → 2026-11-01; rivista)

## Politica monetaria e liquidità

- `ecb_bsi/m2_area_euro.csv`: M2 area euro, consistenze destagionalizzate, milioni EUR. Source: ECB statistics (mensile, 2005-01-01 → 2026-10-01; rivista)
- `ecb_politica/eurosistema_attivo.csv`: Attivo totale dell'Eurosistema, settimanale, milioni EUR. Source: ECB statistics (settimanale, 2005-01-07 → 2026-12-18; ok)
- `fed_board/h41_liquidita.csv`: H.4.1 Fed, livelli del mercoledì in milioni USD: attivo totale, Treasury, MBS, prestiti, discount window, repo, riserve bancarie, TGA, reverse repo (ON RRP ed estero) e net_liquidity = attivo - TGA - ON RRP (calcolo nostro) (settimanale, 2005-01-05 → 2026-12-16; ok)
- `fed_board/h6_M1_M.csv`: H.6 Fed: M1 USA, destagionalizzato, miliardi USD (fonte primaria di FRED M2SL) (mensile, 2005-01-01 → 2026-11-01; rivista)
- `fed_board/h6_M2_M.csv`: H.6 Fed: M2 USA, destagionalizzato, miliardi USD (fonte primaria di FRED M2SL) (mensile, 2005-01-01 → 2026-11-01; rivista)
- `fed_board/h6_M2_N_M.csv`: H.6 Fed: M2 USA, grezzo, miliardi USD (fonte primaria di FRED M2SL) (mensile, 2005-01-01 → 2026-11-01; rivista)
- `fred/BOGMBASE.csv`: Base monetaria USA (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/ECBASSETSW.csv`: Bilancio BCE (settimanale, 2005-01-07 → 2026-12-18; ok)
- `fred/JPNASSETS.csv`: Bilancio BoJ (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/M2SL.csv`: M2 USA (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/M2V.csv`: Velocità di M2 (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/MYAGM2CNM189N.csv`: M2 Cina (mensile, 2005-01-01 → 2019-08-01; serve vintage)
- `fred/MYAGM2EZM196N.csv`: M2 area euro (mensile, 2005-01-01 → 2017-03-01; serve vintage)
- `fred/MYAGM2JPM189S.csv`: M2 Giappone (mensile, 2005-01-01 → 2017-02-01; serve vintage)
- `fred/RRPONTSYD.csv`: Overnight Reverse Repo (giornaliera, 2007-04-26 → 2026-12-24; ok)
- `fred/WALCL.csv`: Bilancio Fed, totale attivo (settimanale, 2005-01-05 → 2026-12-16; ok)
- `fred/WRESBAL.csv`: Riserve bancarie presso la Fed (settimanale, 2005-01-05 → 2026-12-16; ok)
- `fred/WRMFNS.csv`: Fondi monetari retail (cash in attesa) (settimanale, 2005-01-03 → 2026-11-30; ok)
- `fred/WTREGEN.csv`: Treasury General Account (TGA) (settimanale, 2005-01-05 → 2026-12-16; ok)
- `nyfed_mercati/repo.csv`: Repo della Fed (dal 2021 Standing Repo Facility): importo accettato nel giorno, USD. Fonte: NY Fed (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `nyfed_mercati/reverse_repo.csv`: Reverse repo della Fed (ON RRP e a termine): importo accettato nel giorno, USD. Fonte: NY Fed (giornaliera, 2007-04-26 → 2026-12-24; ok)
- `nyfed_mercati/soma.csv`: Portafoglio titoli della Fed (SOMA), settimanale, USD: bills, note e bond, TIPS, FRN, MBS. Fonte: NY Fed (settimanale, 2005-01-05 → 2026-12-23; ok)
- `treasury_fiscale/buybacks.csv`: Riacquisti di titoli del Tesoro USA: un'operazione per riga, importi offerti e accettati in USD (settimanale, 2014-10-09 → 2026-12-22; ok)
- `treasury_fiscale/tga_giornaliero.csv`: Treasury General Account: saldo di chiusura giornaliero, milioni USD (Daily Treasury Statement) (giornaliera, 2005-10-03 → 2026-12-23; ok)
- `ecb_politica/tassi_bce.csv`: Tassi ufficiali della BCE (%): depositi, rifinanziamento principale, marginale. Source: ECB statistics (giornaliera, 2005-01-01 → 2026-12-25; ok)
- `fred/DFEDTARU.csv`: Fed funds target, limite superiore (giornaliera, 2008-12-16 → 2026-12-24; ok)
- `fred/DFF.csv`: Fed funds effective rate (giornaliera, 2005-01-01 → 2026-12-22; ok)
- `fred/ECBDFR.csv`: BCE deposit facility rate (giornaliera, 2005-01-01 → 2026-12-23; ok)
- `fred/IRSTCI01JPM156N.csv`: Giappone, tasso a breve (call rate) (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/SOFR.csv`: SOFR (giornaliera, 2018-04-03 → 2026-12-23; ok)
- `nyfed_mercati/effr.csv`: Effective Federal Funds Rate, percentili, volume e fascia obiettivo della Fed (%). Fonte: NY Fed (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `nyfed_mercati/sofr.csv`: Secured Overnight Financing Rate, percentili e volume (%). Fonte: NY Fed (giornaliera, 2018-04-02 → 2026-12-23; ok)

## Tassi e obbligazioni USA

- `tic/slt_cina.csv`: TIC: titoli USA a lungo termine detenuti da non residenti (cina), milioni USD; consistenze e acquisti netti (Treasury, azioni, corporate, agenzie) (mensile, 2020-01-01 → 2026-10-01; rivista)
- `tic/slt_giappone.csv`: TIC: titoli USA a lungo termine detenuti da non residenti (giappone), milioni USD; consistenze e acquisti netti (Treasury, azioni, corporate, agenzie) (mensile, 2020-01-01 → 2026-10-01; rivista)
- `tic/slt_totale.csv`: TIC: titoli USA a lungo termine detenuti da non residenti (totale), milioni USD; consistenze e acquisti netti (Treasury, azioni, corporate, agenzie) (mensile, 2020-01-01 → 2026-10-01; rivista)
- `yahoo/BIL.csv`: T-bill (giornaliera, 2007-05-30 → 2026-12-24; ok)
- `yahoo/EMB.csv`: Debito emergente (giornaliera, 2007-12-19 → 2026-12-24; ok) — *proxy di Spread emergenti ICE BofA (BAMLEMCBPIOAS), non un sostituto*
- `yahoo/HYG.csv`: High yield (giornaliera, 2007-04-11 → 2026-12-24; ok) — *proxy di Spread high yield ICE BofA (BAMLH0A0HYM2), non un sostituto*
- `yahoo/IEF.csv`: Treasury 7-10 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/LQD.csv`: Investment grade (giornaliera, 2005-01-03 → 2026-12-24; ok) — *proxy di Spread investment grade ICE BofA (BAMLC0A0CM), non un sostituto*
- `yahoo/SHY.csv`: Treasury 1-3 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/TIP.csv`: TIPS (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/TLT.csv`: Treasury 20+ anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `fred/DFII10.csv`: TIPS 10 anni (tasso reale) (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DFII5.csv`: TIPS 5 anni (tasso reale) (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS1.csv`: Treasury 1 anno (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS10.csv`: Treasury 10 anni (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS1MO.csv`: Treasury 1 mese (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS2.csv`: Treasury 2 anni (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS20.csv`: Treasury 20 anni (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS3.csv`: Treasury 3 anni (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS30.csv`: Treasury 30 anni (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS3MO.csv`: Treasury 3 mesi (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS5.csv`: Treasury 5 anni (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS6MO.csv`: Treasury 6 mesi (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DGS7.csv`: Treasury 7 anni (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/IRLTLT01DEM156N.csv`: Germania, rendimento 10 anni (mensile) (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/IRLTLT01GBM156N.csv`: UK, rendimento 10 anni (mensile) (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/IRLTLT01ITM156N.csv`: Italia, rendimento 10 anni (mensile) (mensile, 2005-01-01 → 2026-10-01; ok)
- `fred/IRLTLT01JPM156N.csv`: Giappone, rendimento 10 anni (mensile) (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/T10Y2Y.csv`: Spread 10y-2y (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `fred/T10Y3M.csv`: Spread 10y-3m (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `fred/THREEFYTP10.csv`: Term premium 10 anni (Kim-Wright) (giornaliera, 2005-01-03 → 2026-12-18; serve vintage)
- `nyfed_modelli/acm_term_premium.csv`: Term premium e tasso atteso medio (modello ACM, %), 2, 5 e 10 anni; ristimato a ogni aggiornamento. Fonte: NY Fed (giornaliera, 2005-01-03 → 2026-12-23; rivista)
- `treasury_curve/nominale.csv`: Curva dei rendimenti del Tesoro USA (par yield, %), da 1 mese a 30 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `treasury_curve/reale.csv`: Curva reale del Tesoro USA (TIPS, par yield, %), da 5 a 30 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `treasury_curve/spread.csv`: Spread 2s10s, 3m10y, 5s30s e breakeven 5, 10 anni e 5y5y (approssimato), punti percentuali; calcolo nostro dalle curve del Tesoro (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `treasurydirect/auctions.csv`: Aste del Tesoro USA (TreasuryDirect): bid-to-cover, rendimento, quote primary dealer/diretti/indiretti; un'asta per riga, esito 15 min dopo la chiusura (giornaliera, 2005-01-03 → 2026-12-24; ok)

## Tassi esteri (Europa, Giappone)

- `bundesbank/bund_10y.csv`: Germania: Bund 10 anni (Bundesbank, Svensson) (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `ecb/yc_aaa_10Y.csv`: Area euro: curva AAA, scadenza 10Y (BCE) (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `ecb/yc_aaa_2Y.csv`: Area euro: curva AAA, scadenza 2Y (BCE) (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `ecb/yc_aaa_30Y.csv`: Area euro: curva AAA, scadenza 30Y (BCE) (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `ecb/yc_aaa_5Y.csv`: Area euro: curva AAA, scadenza 5Y (BCE) (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `mof_japan/jgb_10Y.csv`: Giappone: JGB 10Y (Ministero delle Finanze) (giornaliera, 2005-01-04 → 2026-12-23; ok)
- `mof_japan/jgb_2Y.csv`: Giappone: JGB 2Y (Ministero delle Finanze) (giornaliera, 2005-01-04 → 2026-12-23; ok)
- `mof_japan/jgb_30Y.csv`: Giappone: JGB 30Y (Ministero delle Finanze) (giornaliera, 2005-01-04 → 2026-12-23; ok)
- `mof_japan/jgb_5Y.csv`: Giappone: JGB 5Y (Ministero delle Finanze) (giornaliera, 2005-01-04 → 2026-12-23; ok)

## Credito e stress finanziario

- `fred/BAMLC0A0CM.csv`: Investment grade OAS (giornaliera, 2023-12-08 → 2026-12-23; ok)
- `fred/BAMLEMCBPIOAS.csv`: Spread obbligazioni emergenti (giornaliera, 2023-12-08 → 2026-12-23; ok)
- `fred/BAMLH0A0HYM2.csv`: High yield OAS (giornaliera, 2023-12-08 → 2026-12-23; ok)
- `fred/NFCI.csv`: Chicago Fed NFCI (settimanale, 2005-01-07 → 2026-12-18; serve vintage)
- `fred/STLFSI4.csv`: St. Louis Fed Financial Stress Index (settimanale, 2005-01-07 → 2026-12-18; serve vintage)
- `fred/TOTLL.csv`: Prestiti bancari totali USA (settimanale, 2005-01-05 → 2026-12-09; serve vintage)

## Volatilità e incertezza

- `altri/fdic_bank_failures.csv`: Fallimenti bancari USA (FDIC), un evento per riga (settimanale, 2007-02-02 → 2026-11-27; ok)
- `altri/geopolitical_risk_daily.csv`: Geopolitical Risk Index giornaliero (totale, atti, minacce) (giornaliera, 2005-01-01 → 2026-12-21; rivista)
- `fred/CHIEPUINDXM.csv`: Economic Policy Uncertainty Cina (mensile, 2005-01-01 → 2019-04-01; serve vintage)
- `fred/EUEPUINDXM.csv`: Economic Policy Uncertainty Europa (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/GEPUCURRENT.csv`: Global Economic Policy Uncertainty (mensile, 2005-01-01 → 2026-11-01; serve vintage)
- `fred/JPNEPUINDXM.csv`: Economic Policy Uncertainty Giappone (mensile, 2005-01-01 → 2016-04-01; serve vintage)
- `fred/USEPUINDXD.csv`: Economic Policy Uncertainty USA (giornaliero) (giornaliera, 2005-01-01 → 2026-12-23; serve vintage)
- `fred/WLEMUINDXD.csv`: Equity Market Uncertainty (giornaliera, 2005-01-01 → 2026-12-23; serve vintage)
- `fred/GVZCLS.csv`: Volatilità implicita dell'oro (giornaliera, 2008-06-03 → 2026-12-23; ok)
- `fred/OVXCLS.csv`: Volatilità implicita del petrolio (giornaliera, 2007-05-10 → 2026-12-23; ok)
- `fred/VIXCLS.csv`: VIX (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `yahoo/_MOVE.csv`: MOVE (volatilità Treasury) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_SKEW.csv`: CBOE SKEW (rischio di coda) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_VIX.csv`: VIX (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_VIX3M.csv`: VIX 3 mesi (giornaliera, 2006-07-17 → 2026-12-24; ok)
- `yahoo/_VVIX.csv`: Volatilità del VIX (giornaliera, 2007-01-03 → 2026-12-24; ok)

## Calendario eventi macro (FOMC)

- `eventi/bea_release_times.csv`: Orari ufficiali dei comunicati BEA (PIL, redditi e spese/PCE, commercio estero), dal calendario ICS della BEA: ora verificata; available_at = ora del comunicato, noto_dal = annuncio prudente 28 giorni prima (settimanale, 2025-01-07 → 2027-12-22; ok)
- `eventi/calendario_btc.csv`: Calendario BTC calcolato: scadenze opzioni Deribit e futures CME, fine mese/trimestre, chiusure della borsa USA, halving; available_at = istante dell'evento, noto_dal = da quando è noto (regole fisse: 28 giorni prima; halving all'istante) (mensile, 2005-01-17 → 2027-12-31; ok)
- `eventi/fomc_meetings.csv`: Riunioni programmate del FOMC: giorno e ora del comunicato (le date future sono note in anticipo) (trimestrale, 2005-02-02 → 2027-11-17; ok)
- `eventi/giorni_dal_halving.csv`: Giorni dall'ultimo halving (o dal blocco genesi) a fine giornata, ed epoca (0 = prima del 2012) (giornaliera, 2009-01-03 → 2026-12-25; ok)

## Azionario USA

- `fred/NASDAQCOM.csv`: Nasdaq Composite (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `yahoo/ARKK.csv`: Growth speculativo (ARK) (giornaliera, 2014-10-31 → 2026-12-24; ok)
- `yahoo/KRE.csv`: Banche regionali USA (giornaliera, 2006-06-22 → 2026-12-24; ok)
- `yahoo/NVDA.csv`: Nvidia (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/SMH.csv`: Semiconduttori ETF (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/TSLA.csv`: Tesla (giornaliera, 2010-06-29 → 2026-12-24; ok)
- `yahoo/XLF.csv`: Finanziari (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/XLK.csv`: Tecnologia (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_DJI.csv`: Dow Jones (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_GSPC.csv`: S&P 500 (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_NDX.csv`: Nasdaq 100 (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_RUT.csv`: Russell 2000 (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_SOX.csv`: Semiconduttori (SOX) (giornaliera, 2005-01-03 → 2026-12-24; ok)

## Grandi tecnologiche

- `yahoo/005930.KS.csv`: Samsung Electronics (Seul) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/0700.HK.csv`: Tencent (Hong Kong) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/9984.T.csv`: SoftBank Group (Tokyo) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/AAPL.csv`: Apple (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/AMD.csv`: AMD (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/AMZN.csv`: Amazon (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ASML.csv`: ASML (ADR USA) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/AVGO.csv`: Broadcom (giornaliera, 2009-08-06 → 2026-12-24; ok)
- `yahoo/BABA.csv`: Alibaba (ADR USA) (giornaliera, 2014-09-19 → 2026-12-24; ok)
- `yahoo/GOOGL.csv`: Alphabet (classe A) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/INTC.csv`: Intel (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/META.csv`: Meta Platforms (giornaliera, 2012-05-18 → 2026-12-24; ok)
- `yahoo/MSFT.csv`: Microsoft (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/NFLX.csv`: Netflix (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ORCL.csv`: Oracle (giornaliera, 2005-01-03 → 2026-12-24; ok)

## Azionario estero

- `yahoo/000001.SS.csv`: Shanghai Composite (giornaliera, 2005-01-04 → 2026-12-24; ok)
- `yahoo/ACWI.csv`: ETF MSCI All Country World (giornaliera, 2008-03-28 → 2026-12-24; ok)
- `yahoo/ASHR.csv`: ETF che cerca di replicare il CSI 300 (proxy, dal 2013) (giornaliera, 2013-11-06 → 2026-12-24; ok) — *proxy di CSI 300, non un sostituto*
- `yahoo/EEM.csv`: ETF mercati emergenti (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/FTSEMIB.MI.csv`: FTSE MIB (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `yahoo/_AXJO.csv`: ASX 200 (giornaliera, 2005-01-04 → 2026-12-24; ok)
- `yahoo/_BVSP.csv`: Bovespa (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `yahoo/_FCHI.csv`: CAC 40 (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_FTSE.csv`: FTSE 100 (giornaliera, 2005-01-04 → 2026-12-24; ok)
- `yahoo/_GDAXI.csv`: DAX (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `yahoo/_GSPTSE.csv`: TSX (giornaliera, 2005-01-04 → 2026-12-24; ok)
- `yahoo/_HSI.csv`: Hang Seng (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_IBEX.csv`: IBEX 35 (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_KS11.csv`: KOSPI (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_MXX.csv`: Messico IPC (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/_N225.csv`: Nikkei 225 (giornaliera, 2005-01-04 → 2026-12-24; ok)
- `yahoo/_NSEI.csv`: Nifty 50 (giornaliera, 2007-09-17 → 2026-12-24; ok)
- `yahoo/_SSMI.csv`: SMI (giornaliera, 2005-01-03 → 2026-12-23; ok)
- `yahoo/_STOXX50E.csv`: Euro Stoxx 50 (giornaliera, 2007-03-30 → 2026-12-24; ok)
- `yahoo/_TWII.csv`: Taiwan (giornaliera, 2005-01-03 → 2026-12-24; ok)

## Futures (indici, Treasury, valute)

- `yahoo/6B_F.csv`: Futures sterlina (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/6E_F.csv`: Futures euro (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/6J_F.csv`: Futures yen (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ES_F.csv`: Futures E-mini S&P 500 (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/NQ_F.csv`: Futures E-mini Nasdaq 100 (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/RTY_F.csv`: Futures E-mini Russell 2000 (giornaliera, 2017-07-10 → 2026-12-24; ok)
- `yahoo/YM_F.csv`: Futures E-mini Dow (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ZB_F.csv`: Futures Treasury Bond 30 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ZF_F.csv`: Futures Treasury 5 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ZN_F.csv`: Futures Treasury 10 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ZT_F.csv`: Futures Treasury 2 anni (giornaliera, 2005-01-03 → 2026-12-24; ok)

## Posizionamento, open interest e funding (CFTC, Binance)

- `cftc/cot_cme_bitcoin.csv`: COT Futures BTC CME: open interest e posizioni per categoria di operatore (settimanale, 2018-04-10 → 2026-12-21; ok)
- `cftc/cot_cme_ether.csv`: COT Futures Ether CME: open interest e posizioni per categoria di operatore (settimanale, 2021-04-06 → 2026-12-21; ok)
- `cftc/cot_cme_micro_bitcoin.csv`: COT Futures Micro BTC CME: open interest e posizioni per categoria di operatore (settimanale, 2021-05-04 → 2026-12-21; ok)
- `cftc/cot_cme_micro_ether.csv`: COT Futures Micro Ether CME: open interest e posizioni per categoria di operatore (settimanale, 2021-12-14 → 2026-12-21; ok)
- `cftc/cot_cme_sol.csv`: COT Futures Solana CME: open interest e posizioni per categoria di operatore (settimanale, 2025-07-22 → 2026-12-21; ok)
- `cftc/cot_cme_xrp.csv`: COT Futures XRP CME: open interest e posizioni per categoria di operatore (settimanale, 2025-07-22 → 2026-12-21; ok)
- `cftc/cot_coinbase_btc_perp.csv`: COT Nano Bitcoin perp style (Coinbase Derivatives): open interest e posizioni per categoria di operatore (settimanale, 2025-07-22 → 2026-12-21; ok)
- `yahoo/BTC_F.csv`: Futures BTC CME (contratto continuo) (giornaliera, 2017-12-18 → 2026-12-24; ok)
- `yahoo/ETH_F.csv`: Futures Ether CME (giornaliera, 2021-02-05 → 2026-12-24; ok)
- `binance/funding_btcusdt.csv`: Funding rate del perpetuo BTCUSDT di Binance (USDⓈ-M), per periodo di regolamento (8 ore, 2019-12-31 → 2026-12-23; ok)
- `binance/metrics_btcusdt_4h.csv`: Open interest e rapporti long/short del perpetuo BTCUSDT di Binance, barre di 4 ore (4 ore, 2020-09-01 → 2026-12-23; ok)
- `cftc/cot_chf.csv`: COT Futures franco svizzero: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_cme_jpy.csv`: COT Futures yen (carry trade): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_copper.csv`: COT Futures rame (COMEX): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_corn.csv`: COT Futures mais (CBOT): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_dxy.csv`: COT Futures Dollar Index (ICE): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_eur.csv`: COT Futures euro: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_fed_funds.csv`: COT Futures Fed Funds 30 giorni (attese sui tassi): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_gbp.csv`: COT Futures sterlina: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_gold.csv`: COT Futures oro (COMEX): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_nasdaq_mini.csv`: COT Futures E-mini Nasdaq 100: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_natgas.csv`: COT Futures gas naturale (NYMEX): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_platinum.csv`: COT Futures platino (NYMEX): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_russell_mini.csv`: COT Futures E-mini Russell 2000: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_silver.csv`: COT Futures argento (COMEX): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_sofr_3m.csv`: COT Futures SOFR 3 mesi (attese sui tassi): open interest e posizioni per categoria di operatore (settimanale, 2018-07-24 → 2026-12-21; ok)
- `cftc/cot_soybeans.csv`: COT Futures soia (CBOT): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_sp500_emini.csv`: COT Futures E-mini S&P 500: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_ust_10y.csv`: COT Futures Treasury 10 anni: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_ust_2y.csv`: COT Futures Treasury 2 anni: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_ust_5y.csv`: COT Futures Treasury 5 anni: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_ust_bond.csv`: COT Futures Treasury Bond: open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_vix.csv`: COT Futures VIX (Cboe): open interest e posizioni per categoria di operatore (settimanale, 2006-08-29 → 2026-12-21; ok)
- `cftc/cot_wheat.csv`: COT Futures grano (CBOT): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)
- `cftc/cot_wti.csv`: COT Futures petrolio WTI (NYMEX): open interest e posizioni per categoria di operatore (settimanale, 2006-06-13 → 2026-12-21; ok)

## Capitalizzazioni di mercato

- `coinmetrics/eth_CapMrktCurUSD.csv`: Capitalizzazione Ether (USD) (giornaliera, 2015-08-08 → 2026-12-24; rivista)
- `fred/BOGZ1FL073164003Q.csv`: Azioni societarie emesse da società finanziarie USA, valore di mercato (Fed Z.1) (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `fred/NCBEILQ027S.csv`: Valore di mercato delle azioni delle società USA non finanziarie (Fed Z.1) (trimestrale, 2005-01-01 → 2026-07-01; serve vintage)
- `mcap/AAPL.csv`: Capitalizzazione di mercato AAPL (USD): azioni SEC x prezzo non rettificato (giornaliera, 2009-07-23 → 2026-12-24; ok)
- `mcap/AMD.csv`: Capitalizzazione di mercato AMD (USD): azioni SEC x prezzo non rettificato (giornaliera, 2010-08-05 → 2026-12-24; ok)
- `mcap/AMZN.csv`: Capitalizzazione di mercato AMZN (USD): azioni SEC x prezzo non rettificato (giornaliera, 2009-07-27 → 2026-12-24; ok)
- `mcap/AVGO.csv`: Capitalizzazione di mercato AVGO (USD): azioni SEC x prezzo non rettificato (giornaliera, 2018-06-15 → 2026-12-24; ok)
- `mcap/MSFT.csv`: Capitalizzazione di mercato MSFT (USD): azioni SEC x prezzo non rettificato (giornaliera, 2009-10-26 → 2026-12-24; ok)
- `mcap/NFLX.csv`: Capitalizzazione di mercato NFLX (USD): azioni SEC x prezzo non rettificato (giornaliera, 2009-08-03 → 2026-12-24; ok)
- `mcap/NVDA.csv`: Capitalizzazione di mercato NVDA (USD): azioni SEC x prezzo non rettificato (giornaliera, 2009-08-21 → 2026-12-24; ok)
- `mcap/ORCL.csv`: Capitalizzazione di mercato ORCL (USD): azioni SEC x prezzo non rettificato (giornaliera, 2009-09-22 → 2026-12-24; ok)
- `mcap/TSLA.csv`: Capitalizzazione di mercato TSLA (USD): azioni SEC x prezzo non rettificato (giornaliera, 2011-08-15 → 2026-12-24; ok)
- `mcap/gold_estimate.csv`: Capitalizzazione stimata dell'oro (USD): prezzo x stock sopra il suolo WGC interpolato (stima) (giornaliera, 2005-01-03 → 2026-12-24; rivista)
- `blockchain_com/market-cap.csv`: Capitalizzazione (giornaliera, 2009-01-03 → 2026-12-08; **hindsight**)
- `blockchain_com/trade-volume.csv`: Volume scambiato sugli exchange (USD) (giornaliera, 2009-01-03 → 2026-12-09; **hindsight**)
- `coinmetrics/CapMrktCurUSD.csv`: Capitalizzazione (giornaliera, 2010-07-18 → 2026-12-24; rivista)
- `coinmetrics/ROI30d.csv`: Rendimento 30 giorni (giornaliera, 2010-08-17 → 2026-12-24; rivista)
- `coinmetrics/volume_reported_spot_usd_1d.csv`: Volume spot riportato (giornaliera, 2010-07-18 → 2026-12-24; rivista)

## Valute

- `fed_board/h10_JRXWTFB_N_B.csv`: H.10 Fed, cambio a mezzogiorno di New York: Indice del dollaro BRD (Fed, nominale) [JRXWTFB_N.B] (giornaliera, 2006-01-02 → 2026-12-18; ok)
- `fed_board/h10_JRXWTFB_N_M.csv`: H.10 Fed, cambio a mezzogiorno di New York: Indice del dollaro BRD (Fed, nominale) [JRXWTFB_N.M] (mensile, 2006-01-01 → 2026-11-01; ok)
- `fed_board/h10_JRXWTFN_N_B.csv`: H.10 Fed, cambio a mezzogiorno di New York: Indice del dollaro AFE (Fed, nominale) [JRXWTFN_N.B] (giornaliera, 2006-01-02 → 2026-12-18; ok)
- `fed_board/h10_JRXWTFN_N_M.csv`: H.10 Fed, cambio a mezzogiorno di New York: Indice del dollaro AFE (Fed, nominale) [JRXWTFN_N.M] (mensile, 2006-01-01 → 2026-11-01; ok)
- `fed_board/h10_JRXWTFO_N_B.csv`: H.10 Fed, cambio a mezzogiorno di New York: Indice del dollaro EME (Fed, nominale) [JRXWTFO_N.B] (giornaliera, 2006-01-02 → 2026-12-18; ok)
- `fed_board/h10_JRXWTFO_N_M.csv`: H.10 Fed, cambio a mezzogiorno di New York: Indice del dollaro EME (Fed, nominale) [JRXWTFO_N.M] (mensile, 2006-01-01 → 2026-11-01; ok)
- `fed_board/h10_RXI_N_B_BZ.csv`: H.10 Fed, cambio a mezzogiorno di New York: BRL per USD [RXI_N.B.BZ] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_CA.csv`: H.10 Fed, cambio a mezzogiorno di New York: CAD per USD [RXI_N.B.CA] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_CH.csv`: H.10 Fed, cambio a mezzogiorno di New York: CNY per USD [RXI_N.B.CH] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_DN.csv`: H.10 Fed, cambio a mezzogiorno di New York: DKK per USD [RXI_N.B.DN] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_HK.csv`: H.10 Fed, cambio a mezzogiorno di New York: HKD per USD [RXI_N.B.HK] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_IN.csv`: H.10 Fed, cambio a mezzogiorno di New York: INR per USD [RXI_N.B.IN] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_JA.csv`: H.10 Fed, cambio a mezzogiorno di New York: JPY per USD [RXI_N.B.JA] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_KO.csv`: H.10 Fed, cambio a mezzogiorno di New York: KRW per USD [RXI_N.B.KO] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_MA.csv`: H.10 Fed, cambio a mezzogiorno di New York: MYR per USD [RXI_N.B.MA] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_MX.csv`: H.10 Fed, cambio a mezzogiorno di New York: MXN per USD [RXI_N.B.MX] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_NO.csv`: H.10 Fed, cambio a mezzogiorno di New York: NOK per USD [RXI_N.B.NO] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_SD.csv`: H.10 Fed, cambio a mezzogiorno di New York: SEK per USD [RXI_N.B.SD] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_SF.csv`: H.10 Fed, cambio a mezzogiorno di New York: ZAR per USD [RXI_N.B.SF] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_SI.csv`: H.10 Fed, cambio a mezzogiorno di New York: SGD per USD [RXI_N.B.SI] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_SL.csv`: H.10 Fed, cambio a mezzogiorno di New York: LKR per USD [RXI_N.B.SL] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_SZ.csv`: H.10 Fed, cambio a mezzogiorno di New York: CHF per USD [RXI_N.B.SZ] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_TA.csv`: H.10 Fed, cambio a mezzogiorno di New York: TWD per USD [RXI_N.B.TA] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_TH.csv`: H.10 Fed, cambio a mezzogiorno di New York: THB per USD [RXI_N.B.TH] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_N_B_VES.csv`: H.10 Fed, cambio a mezzogiorno di New York: VEB [RXI_N.B.VES] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_US_N_B_AL.csv`: H.10 Fed, cambio a mezzogiorno di New York: AUD (USD per AUD) [RXI$US_N.B.AL] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_US_N_B_EU.csv`: H.10 Fed, cambio a mezzogiorno di New York: EUR (USD per euro) [RXI$US_N.B.EU] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_US_N_B_NZ.csv`: H.10 Fed, cambio a mezzogiorno di New York: NZD (USD per NZD) [RXI$US_N.B.NZ] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fed_board/h10_RXI_US_N_B_UK.csv`: H.10 Fed, cambio a mezzogiorno di New York: GBP (USD per sterlina) [RXI$US_N.B.UK] (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DEXBZUS.csv`: USD/BRL (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DEXCHUS.csv`: USD/CNY (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DEXINUS.csv`: USD/INR (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DEXJPUS.csv`: USD/JPY (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DEXKOUS.csv`: USD/KRW (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DEXMXUS.csv`: USD/MXN (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DEXSZUS.csv`: USD/CHF (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DEXUSEU.csv`: EUR/USD (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DEXUSUK.csv`: GBP/USD (giornaliera, 2005-01-03 → 2026-12-18; ok)
- `fred/DTWEXBGS.csv`: Dollaro broad index (giornaliera, 2006-01-02 → 2026-12-18; ok)
- `yahoo/ARS_X.csv`: USD/ARS (peso argentino) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/AUDUSD_X.csv`: AUD/USD (giornaliera, 2006-05-16 → 2026-12-24; ok)
- `yahoo/BRL_X.csv`: USD/BRL (giornaliera, 2006-03-24 → 2026-12-24; ok)
- `yahoo/CHF_X.csv`: USD/CHF (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/CNY_X.csv`: USD/CNY (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/DX-Y.NYB.csv`: Dollar index DXY (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/EURUSD_X.csv`: EUR/USD (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/GBPUSD_X.csv`: GBP/USD (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/INR_X.csv`: USD/INR (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/JPY_X.csv`: USD/JPY (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/KRW_X.csv`: USD/KRW (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/NGN_X.csv`: USD/NGN (naira) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/RUB_X.csv`: USD/RUB (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/TRY_X.csv`: USD/TRY (lira turca) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ZAR_X.csv`: USD/ZAR (giornaliera, 2005-01-03 → 2026-12-24; ok)

## Metalli

- `fred/PALUMUSDM.csv`: Alluminio (mensile) (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/PCOPPUSDM.csv`: Rame (mensile) (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/PIORECRUSDM.csv`: Minerale di ferro (mensile) (mensile, 2005-01-01 → 2026-11-01; ok)
- `yahoo/GC_F.csv`: Oro (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/GDX.csv`: Minatori d'oro (giornaliera, 2006-05-22 → 2026-12-24; ok)
- `yahoo/GLD.csv`: ETF oro (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/HG_F.csv`: Rame (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/PA_F.csv`: Palladio (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/PL_F.csv`: Platino (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/SI_F.csv`: Argento (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/SLV.csv`: ETF argento (giornaliera, 2006-04-28 → 2026-12-24; ok)

## Energia e materie prime

- `yahoo/ZC_F.csv`: Mais (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ZS_F.csv`: Soia (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/ZW_F.csv`: Grano (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `eia_861m/texas_electricity_price.csv`: Texas: prezzo medio dell'elettricità per settore (cent/kWh) e vendite (EIA-861M); gli ultimi mesi sono preliminari (mensile, 2010-01-01 → 2026-09-01; rivista)
- `eia_gas/stoccaggi.csv`: Stoccaggi di gas naturale USA (48 stati e area South Central, miliardi di piedi cubi) e variazione settimanale (EIA) (settimanale, 2010-01-01 → 2026-12-18; rivista)
- `fred/APU000072610.csv`: Prezzo medio elettricità retail USA (kWh) (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/DCOILBRENTEU.csv`: Petrolio Brent (giornaliera, 2005-01-04 → 2026-12-22; ok)
- `fred/DCOILWTICO.csv`: Petrolio WTI (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/DHHNGSP.csv`: Gas naturale Henry Hub (giornaliera, 2005-01-03 → 2026-12-22; ok)
- `fred/GASREGW.csv`: Benzina USA (settimanale, 2005-01-03 → 2026-12-21; ok)
- `fred/PCOALAUUSDM.csv`: Carbone Australia (mensile) (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/PNGASEUUSDM.csv`: Gas naturale Europa (mensile) (mensile, 2005-01-01 → 2026-11-01; ok)
- `fred/PURANUSDM.csv`: Uranio (mensile) (mensile, 2005-01-01 → 2026-11-01; ok)
- `noaa/texas_temperature.csv`: Temperature massime/minime giornaliere (°C) di 5 stazioni in Texas (NOAA GHCN-Daily: Dallas-Fort Worth, Houston, Austin, San Antonio, Midland), media e gradi-giorno di raffrescamento (giornaliera, 2005-01-01 → 2026-12-16; rivista)
- `yahoo/BZ_F.csv`: Petrolio Brent (giornaliera, 2007-07-30 → 2026-12-24; ok)
- `yahoo/CEG.csv`: Constellation Energy (giornaliera, 2022-01-19 → 2026-12-24; ok)
- `yahoo/CL_F.csv`: Petrolio WTI (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/HO_F.csv`: Gasolio (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/NG_F.csv`: Gas naturale (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/RB_F.csv`: Benzina RBOB (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/URA.csv`: ETF uranio (giornaliera, 2010-11-05 → 2026-12-24; ok)
- `yahoo/VST.csv`: Vistra (produttore elettrico, Texas) (giornaliera, 2016-10-05 → 2026-12-24; ok)
- `yahoo/XLE.csv`: Settore energia USA (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/XLU.csv`: Utility USA (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/DBC.csv`: ETF materie prime su indice DBIQ (proxy, NON il Bloomberg Commodity Index) (giornaliera, 2006-02-06 → 2026-12-24; ok) — *proxy di Bloomberg Commodity Index, non un sostituto*

## Mining (aziende e hardware)

- `yahoo/BTDR.csv`: Bitdeer (giornaliera, 2021-07-28 → 2026-12-24; ok)
- `yahoo/CAN.csv`: Canaan (giornaliera, 2019-11-20 → 2026-12-24; ok)
- `yahoo/EBON.csv`: Ebang (giornaliera, 2020-06-26 → 2026-12-24; ok)
- `yahoo/TSM.csv`: TSMC (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/CIFR.csv`: Cipher Mining (giornaliera, 2020-10-20 → 2026-12-24; ok)
- `yahoo/CLSK.csv`: CleanSpark (giornaliera, 2016-11-16 → 2026-12-24; ok)
- `yahoo/CORZ.csv`: Core Scientific (giornaliera, 2024-01-24 → 2026-12-24; ok)
- `yahoo/HUT.csv`: Hut 8 (giornaliera, 2018-03-08 → 2026-12-24; ok)
- `yahoo/IREN.csv`: IREN (giornaliera, 2021-11-17 → 2026-12-24; ok)
- `yahoo/MARA.csv`: MARA Holdings (giornaliera, 2012-05-04 → 2026-12-24; ok)
- `yahoo/RIOT.csv`: Riot Platforms (giornaliera, 2016-03-31 → 2026-12-24; ok)
- `yahoo/WGMI.csv`: ETF miner (giornaliera, 2022-02-08 → 2026-12-24; ok)
- `yahoo/WULF.csv`: TeraWulf (giornaliera, 2005-01-03 → 2026-12-24; ok)

## Crypto, ETF e azioni legate a BTC

- `defillama/defi_tvl_total.csv`: Valore totale bloccato nella DeFi (TVL) (giornaliera, 2017-09-27 → 2026-12-25; **hindsight**)
- `yahoo/DOGE-USD.csv`: Dogecoin (giornaliera, 2017-11-09 → 2026-12-23; ok)
- `yahoo/ETH-USD.csv`: Ethereum (giornaliera, 2017-11-09 → 2026-12-23; ok)
- `yahoo/LTC-USD.csv`: Litecoin (giornaliera, 2014-09-17 → 2026-12-23; ok)
- `yahoo/SOL-USD.csv`: Solana (giornaliera, 2020-04-10 → 2026-12-23; ok)
- `yahoo/USDT-USD.csv`: Tether (scostamento da 1 $) (giornaliera, 2017-11-09 → 2026-12-23; ok)
- `yahoo/XRP-USD.csv`: XRP (giornaliera, 2017-11-09 → 2026-12-23; ok)
- `yahoo/COIN.csv`: Coinbase (giornaliera, 2021-04-14 → 2026-12-24; ok)
- `yahoo/HOOD.csv`: Robinhood (giornaliera, 2021-07-29 → 2026-12-24; ok)
- `yahoo/MSTR.csv`: Strategy (MicroStrategy) (giornaliera, 2005-01-03 → 2026-12-24; ok)
- `yahoo/PYPL.csv`: PayPal (giornaliera, 2015-07-06 → 2026-12-24; ok)
- `yahoo/XYZ.csv`: Block (ex Square) (giornaliera, 2015-11-19 → 2026-12-24; ok)
- `yahoo/BITO.csv`: ETF futures BTC (giornaliera, 2021-10-20 → 2026-12-24; ok)
- `yahoo/FBTC.csv`: Fidelity Wise Origin Bitcoin (giornaliera, 2024-01-11 → 2026-12-24; ok)
- `yahoo/GBTC.csv`: Grayscale Bitcoin Trust (giornaliera, 2015-05-11 → 2026-12-24; ok)
- `yahoo/IBIT.csv`: iShares Bitcoin Trust (giornaliera, 2024-01-11 → 2026-12-24; ok)
- `defillama/stablecoin_USDC.csv`: Capitalizzazione USDC (giornaliera, 2018-09-11 → 2026-12-25; rivista)
- `defillama/stablecoin_USDT.csv`: Capitalizzazione USDT (giornaliera, 2017-11-29 → 2026-12-25; rivista)
- `defillama/stablecoins_total.csv`: Capitalizzazione totale stablecoin in USD (giornaliera, 2017-11-29 → 2026-12-25; rivista)

## Dominance (BTC, ETH, altcoin, stablecoin)

- `cmc_global/dominance.csv`: Capitalizzazione totale crypto e dominance di BTC, ETH, stablecoin e altcoin (%) (giornaliera, 2013-04-29 → 2026-12-25; rivista)

## On-chain

- `blockchain_com/avg-block-size.csv`: Dimensione media dei blocchi (giornaliera, 2009-01-17 → 2026-12-08; **hindsight**)
- `blockchain_com/cost-per-transaction.csv`: Costo per transazione (giornaliera, 2009-01-17 → 2026-12-08; **hindsight**)
- `blockchain_com/estimated-transaction-volume-usd.csv`: Volume trasferito stimato (USD) (giornaliera, 2010-08-28 → 2026-12-08; **hindsight**)
- `blockchain_com/mempool-size.csv`: Dimensione mempool (giornaliera, 2016-06-14 → 2026-12-08; **hindsight**)
- `blockchain_com/mempool-size_15m.csv`: Dimensione mempool, ogni 15 minuti (15 minuti, 2016-06-14 → 2026-12-09; **hindsight**)
- `blockchain_com/n-transactions.csv`: Numero di transazioni (giornaliera, 2009-01-17 → 2026-12-08; **hindsight**)
- `blockchain_com/n-unique-addresses.csv`: Indirizzi unici usati (giornaliera, 2009-01-03 → 2026-12-08; **hindsight**)
- `blockchain_com/output-volume.csv`: Volume in output (BTC) (giornaliera, 2009-01-03 → 2026-12-08; **hindsight**)
- `coinmetrics/AdrActCnt.csv`: Indirizzi attivi (giornaliera, 2009-01-03 → 2026-12-24; rivista)
- `coinmetrics/TxCnt.csv`: Transazioni (giornaliera, 2009-01-03 → 2026-12-24; rivista)
- `coinmetrics/TxTfrCnt.csv`: Trasferimenti (giornaliera, 2009-01-03 → 2026-12-24; rivista)
- `coinmetrics/FlowInExNtv.csv`: Afflussi verso exchange (BTC) (giornaliera, 2011-04-24 → 2026-12-24; **hindsight**)
- `coinmetrics/FlowOutExNtv.csv`: Deflussi dagli exchange (BTC) (giornaliera, 2011-04-24 → 2026-12-24; **hindsight**)
- `coinmetrics/SplyExNtv.csv`: BTC detenuti sugli exchange (giornaliera, 2011-04-24 → 2026-12-24; **hindsight**)
- `coinmetrics/AdrBalCnt.csv`: Indirizzi con saldo > 0 (giornaliera, 2009-01-03 → 2026-12-24; rivista)
- `altri/lightning_network.csv`: Lightning Network: canali, nodi, capacità (sat) (giornaliera, 2018-03-21 → 2026-10-21; ok)
- `blockchain_com/difficulty.csv`: Difficulty (giornaliera, 2009-01-03 → 2026-12-08; **hindsight**)
- `blockchain_com/hash-rate.csv`: Hashrate (giornaliera, 2009-01-03 → 2026-12-08; **hindsight**)
- `blockchain_com/miners-revenue.csv`: Ricavi dei miner (USD) (giornaliera, 2009-01-17 → 2026-12-08; **hindsight**)
- `blockchain_com/transaction-fees-usd.csv`: Fee totali (USD) (giornaliera, 2009-01-17 → 2026-12-08; **hindsight**)
- `coinmetrics/BlkCnt.csv`: Blocchi al giorno (giornaliera, 2009-01-03 → 2026-12-24; rivista)
- `coinmetrics/FeeTotNtv.csv`: Fee totali (BTC) (giornaliera, 2009-01-03 → 2026-12-24; rivista)
- `coinmetrics/HashRate.csv`: Hashrate (giornaliera, 2009-01-09 → 2026-12-24; rivista)
- `blockchain_com/total-bitcoins.csv`: BTC in circolazione (giornaliera, 2009-01-03 → 2026-12-08; **hindsight**)
- `coinmetrics/IssTotNtv.csv`: Nuova emissione (BTC) (giornaliera, 2009-01-09 → 2026-12-24; rivista)
- `coinmetrics/SplyCur.csv`: Supply corrente (giornaliera, 2009-01-03 → 2026-12-24; rivista)
- `coinmetrics/CapMVRVCur.csv`: MVRV (giornaliera, 2010-07-18 → 2026-12-24; rivista)

## Sentiment e attenzione

- `altri/wikipedia_en_Bitcoin.csv`: Visualizzazioni Wikipedia en: Bitcoin (giornaliera, 2015-07-01 → 2026-12-23; ok)
- `altri/wikipedia_en_Cryptocurrency.csv`: Visualizzazioni Wikipedia en: Cryptocurrency (giornaliera, 2015-07-01 → 2026-12-23; ok)
- `altri/wikipedia_it_Bitcoin.csv`: Visualizzazioni Wikipedia it: Bitcoin (giornaliera, 2015-07-01 → 2026-12-23; ok)
- `wikimedia/bitcoin_10_lingue.csv`: Visualizzazioni della voce Bitcoin in 10 lingue diverse da inglese e italiano, e totale (Wikimedia, CC0) (giornaliera, 2015-07-01 → 2026-12-23; ok)
- `wikimedia/temi_inglese.csv`: Visualizzazioni in inglese delle voci Ethereum, Tether (cryptocurrency), Recession, Inflation, Federal Reserve, Gold (Wikimedia, CC0) (giornaliera, 2015-07-01 → 2026-12-23; ok)
- `alternative_me/fear_greed.csv`: Crypto Fear & Greed Index (0-100) (giornaliera, 2018-02-01 → 2026-12-24; ok)

## Placebo (controllo dei falsi positivi)

- `placebo/moon_phase.csv`: Fase lunare 0-1 (0 = luna nuova, 0.5 = luna piena; variabile placebo) (giornaliera, 2005-01-01 → 2026-12-25; ok)
- `placebo/sunspots_daily.csv`: Numero giornaliero di macchie solari (variabile placebo) (giornaliera, 2005-01-01 → 2026-11-30; rivista)

## Altri timeframe (1h, 4h, 1d, 1w, 1M)

Generati da `scripts/download_intraday.py` e `scripts/build_timeframes.py`: **899 file**, elencati uno per uno in [`external/timeframes/catalog.csv`](external/timeframes/catalog.csv). Stesse convenzioni delle candele BTC; stesso stato point-in-time della serie di partenza.

- **1h**: 138 file (yahoo 138), dal 12/12/2024
- **4h**: 138 file (yahoo 138), dal 12/12/2024
- **1d**: 2 file (binance 2), dal 31/12/2019
- **1w**: 287 file (yahoo 138, fred 46, fed_board 26, coinmetrics 17, blockchain_com 14, mcap 10, altri 5, defillama 4, ecb 4, mof_japan 4, nyfed_mercati 4, treasury_curve 3, binance 2, wikimedia 2, alternative_me 1, bundesbank 1, cmc_global 1, ecb_politica 1, noaa 1, nyfed_modelli 1, treasury 1, treasury_fiscale 1), dal 27/12/2004
- **1M**: 334 file (yahoo 138, fred 58, cftc 31, fed_board 27, coinmetrics 17, blockchain_com 14, mcap 10, altri 5, nyfed_mercati 5, defillama 4, ecb 4, mof_japan 4, treasury_curve 3, binance 2, ecb_politica 2, wikimedia 2, alternative_me 1, bundesbank 1, cmc_global 1, eia_gas 1, noaa 1, nyfed_modelli 1, treasury 1, treasury_fiscale 1), dal 01/01/2005
