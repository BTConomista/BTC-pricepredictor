# Correlazioni BTC: esplorazione descrittiva

Generato da `scripts/explore_correlations.py` il 11/12/2026. **Non è un backtest.**

- Dati fino al 11/12/2025: gli ultimi 12 mesi (holdout) non sono stati letti.
- Rendimenti settimanali, fotografia ogni sabato alle 00:00 UTC con i soli dati già pubblicati.
  - Prezzi, indici, cambi: variazione logaritmica. Tassi e spread: variazione in punti.
  - COT: variazione della posizione netta di hedge fund / managed money in % dell'open interest.
- Le serie riviste (CPI, M2, PIL, ...) sono usate qui con i valori di oggi: indicazione, non prova.
- **Soglia di rumore** su ~616 settimane: |r| > 0.08 per una singola serie; **|r| > 0.20** considerando che ne testiamo 253 insieme (permutazioni). Sotto questa soglia, una correlazione può essere fortuna.

## 1. Fuori dal mondo crypto: le 30 variabili più correlate con BTC nella stessa settimana

Macro, tassi, azioni, materie prime, valute, posizionamento COT. Escluse le serie che sono BTC stesso o lo contengono nella formula, le altre crypto, i miner e i dati on-chain (sezione 1b).

`roll 52s > 0`: quota di finestre mobili di 52 settimane con correlazione positiva (stabilità del segno).

| Serie | 2011-13 | 2014-19 | 2020-23 | 2024-hold | 2014-hold | roll 52s > 0 |
|---|---|---|---|---|---|---|
| Futures E-mini Russell 2000 |  | +0.02 | +0.38 | +0.37 | +0.27 | 89% |
| Growth speculativo (ARK) |  | +0.12 | +0.35 | +0.47 | +0.27 | 88% |
| Nasdaq Composite | +0.06 | +0.07 | +0.42 | +0.22 | +0.24 | 79% |
| Russell 2000 | +0.01 | +0.06 | +0.35 | +0.40 | +0.22 | 83% |
| ETF uranio | +0.05 | +0.08 | +0.37 | +0.27 | +0.21 | 87% |
| TSX | +0.02 | +0.02 | +0.37 | +0.31 | +0.21 | 69% |
| Visualizzazioni Wikipedia en: Bitcoin |  | +0.33 | +0.07 | +0.18 | +0.20 | 79% |
| Futures E-mini Nasdaq 100 | +0.02 | +0.08 | +0.34 | +0.20 | +0.20 | 84% |
| Futures E-mini S&P 500 | +0.02 | +0.06 | +0.33 | +0.21 | +0.20 | 82% |
| Visualizzazioni Wikipedia en: Cryptocurrency |  | +0.27 | +0.12 | +0.19 | +0.19 | 81% |
| Futures E-mini Dow | +0.02 | +0.08 | +0.29 | +0.21 | +0.19 | 83% |
| ETF MSCI All Country World | +0.05 | +0.04 | +0.32 | +0.27 | +0.19 | 72% |
| SMI | +0.03 | +0.08 | +0.33 | +0.16 | +0.19 | 72% |
| CAC 40 | +0.06 | +0.03 | +0.34 | +0.25 | +0.18 | 70% |
| Nasdaq 100 | +0.01 | +0.06 | +0.30 | +0.21 | +0.18 | 80% |
| DAX | +0.09 | +0.05 | +0.31 | +0.30 | +0.18 | 78% |
| S&P 500 | +0.02 | +0.05 | +0.29 | +0.24 | +0.18 | 76% |
| KOSPI | -0.01 | +0.04 | +0.32 | +0.15 | +0.18 | 75% |
| Chicago Fed NFCI | -0.17 | -0.23 | -0.17 | -0.26 | -0.17 | 19% |
| Euro Stoxx 50 | +0.04 | +0.03 | +0.32 | +0.24 | +0.17 | 71% |
| Tesla | -0.10 | -0.00 | +0.35 | +0.25 | +0.17 | 73% |
| Breakeven inflation 10 anni | +0.08 | +0.05 | +0.28 | +0.17 | +0.17 | 77% |
| FTSE MIB | +0.01 | +0.03 | +0.32 | +0.26 | +0.17 | 70% |
| Amazon | +0.00 | +0.10 | +0.24 | +0.20 | +0.17 | 75% |
| IBEX 35 | -0.01 | +0.05 | +0.29 | +0.21 | +0.17 | 70% |
| FTSE 100 | +0.03 | +0.00 | +0.34 | +0.19 | +0.17 | 62% |
| Semiconduttori (SOX) | +0.02 | +0.05 | +0.27 | +0.25 | +0.17 | 73% |
| Dow Jones | +0.03 | +0.07 | +0.25 | +0.23 | +0.16 | 80% |
| Constellation Energy |  |  | +0.13 | +0.21 | +0.16 | 88% |
| Fed funds effective rate | -0.14 | -0.05 | -0.26 |  | -0.16 |  |

Sopra la soglia multipla (0.20) nel periodo 2014-holdout: **8** serie su 196.

## 1b. Mondo crypto (altre crypto, miner, azioni crypto, on-chain)

| Serie | 2011-13 | 2014-19 | 2020-23 | 2024-hold | 2014-hold | roll 52s > 0 |
|---|---|---|---|---|---|---|
| Futures Ether CME |  |  | +0.81 | +0.72 | +0.78 | 100% |
| Ethereum |  | +0.62 | +0.84 | +0.73 | +0.74 | 100% |
| Litecoin |  | +0.62 | +0.82 | +0.58 | +0.69 | 100% |
| ETF miner |  |  | +0.72 | +0.48 | +0.62 | 100% |
| Hut 8 |  | +0.45 | +0.69 | +0.49 | +0.61 | 100% |
| Coinbase |  |  | +0.57 | +0.66 | +0.60 | 100% |
| Solana |  |  | +0.52 | +0.77 | +0.56 | 100% |
| Dogecoin |  | +0.54 | +0.46 | +0.82 | +0.52 | 100% |
| XRP |  | +0.44 | +0.55 | +0.67 | +0.52 | 100% |
| Ebang |  |  | +0.49 | +0.53 | +0.49 | 100% |
| Crypto Fear & Greed Index (0-100) |  | +0.46 | +0.54 | +0.51 | +0.49 | 100% |
| Canaan |  |  | +0.50 | +0.46 | +0.49 | 100% |
| Riot Platforms |  | +0.24 | +0.69 | +0.50 | +0.47 | 98% |
| MARA Holdings | -0.07 | +0.19 | +0.66 | +0.63 | +0.43 | 93% |
| IREN |  |  | +0.47 | +0.29 | +0.41 | 100% |

## 2. Cambi di regime: chi è diventato correlato dopo il 2020

| Serie | 2014-19 | 2020-23 | 2024-hold |
|---|---|---|---|
| Vistra (produttore elettrico, Texas) | -0.09 | +0.32 | +0.21 |
| Minatori d'oro | -0.01 | +0.36 | +0.10 |
| Nasdaq Composite | +0.07 | +0.42 | +0.22 |
| Futures E-mini Russell 2000 | +0.02 | +0.38 | +0.37 |
| TSX | +0.02 | +0.37 | +0.31 |
| Tesla | -0.00 | +0.35 | +0.25 |
| FTSE 100 | +0.00 | +0.34 | +0.19 |
| Bovespa | -0.05 | +0.28 | +0.08 |
| Riserve bancarie presso la Fed | -0.11 | +0.20 | +0.06 |
| AUD/USD | -0.09 | +0.22 | +0.10 |
| CAC 40 | +0.03 | +0.34 | +0.25 |
| Nifty 50 | -0.03 | +0.28 | +0.17 |

## 3. Gli asset che hai chiesto, uno per uno (settimanale)

| Asset | 2011-13 | 2014-19 | 2020-23 | 2024-hold | roll 52s: mediana | min | max | settimana dopo |
|---|---|---|---|---|---|---|---|---|
| Nasdaq 100 | +0.01 | +0.06 | +0.30 | +0.21 | +0.15 | -0.28 | +0.52 | +0.05 |
| S&P 500 | +0.02 | +0.05 | +0.29 | +0.24 | +0.11 | -0.22 | +0.53 | +0.05 |
| Oro (futures) | +0.10 | -0.01 | +0.21 | -0.00 | +0.05 | -0.48 | +0.53 | -0.06 |
| Argento | +0.05 | -0.02 | +0.21 | +0.09 | +0.06 | -0.36 | +0.44 | -0.06 |
| Dollaro DXY | -0.02 | -0.05 | -0.19 | -0.08 | -0.09 | -0.44 | +0.25 | +0.02 |
| Treasury 10y | +0.04 | +0.03 | -0.10 | +0.05 | +0.03 | -0.39 | +0.48 | +0.00 |
| Tasso reale 10y | -0.01 | -0.00 | -0.28 | -0.02 | -0.10 | -0.51 | +0.39 | -0.02 |
| Breakeven 10y | +0.08 | +0.05 | +0.28 | +0.17 | +0.14 | -0.21 | +0.48 | +0.03 |
| Bund 10y | +0.07 | -0.03 | -0.13 | -0.09 | -0.04 | -0.44 | +0.33 | -0.04 |
| JGB 10y | -0.09 | +0.01 | -0.10 | +0.01 | +0.01 | -0.45 | +0.36 | -0.00 |
| Yen (USD/JPY) | -0.03 | -0.01 | +0.02 | -0.11 | -0.01 | -0.29 | +0.43 | +0.05 |
| Petrolio WTI | -0.04 | +0.02 | +0.16 | +0.04 | +0.04 | -0.42 | +0.51 | +0.01 |
| Rame | +0.04 | +0.03 | +0.22 | +0.07 | +0.06 | -0.17 | +0.38 | -0.01 |
| VIX | -0.07 | -0.05 | -0.29 | -0.24 | -0.14 | -0.44 | +0.24 | -0.04 |
| High yield (HYG) | +0.07 | -0.03 | +0.18 | +0.14 | +0.08 | -0.27 | +0.54 | +0.06 |
| Nvidia | +0.09 | +0.06 | +0.25 | +0.20 | +0.14 | -0.20 | +0.52 | +0.03 |
| Apple | +0.02 | +0.07 | +0.20 | -0.03 | +0.10 | -0.29 | +0.37 | +0.03 |
| Microsoft | +0.04 | +0.03 | +0.22 | +0.18 | +0.10 | -0.28 | +0.43 | +0.06 |
| Semiconduttori (SOX) | +0.02 | +0.05 | +0.27 | +0.25 | +0.12 | -0.28 | +0.52 | +0.01 |
| Ether |  | +0.62 | +0.84 | +0.73 | +0.79 | +0.51 | +0.94 | -0.03 |
| Bilancio Fed | +0.17 | -0.13 | +0.07 | -0.06 | -0.08 | -0.36 | +0.47 | -0.01 |
| Reverse repo |  | -0.00 | -0.12 | -0.05 | -0.03 | -0.44 | +0.25 | -0.01 |
| Stablecoin totali |  | -0.25 | +0.19 | +0.26 | +0.19 | -0.29 | +0.40 | -0.08 |
| Debito USA (giornaliero) | -0.09 | +0.00 | +0.10 | +0.06 | +0.03 | -0.26 | +0.35 | -0.02 |
| Hedge fund su S&P (COT) | -0.10 | +0.02 | -0.02 | -0.19 | +0.01 | -0.34 | +0.36 | -0.04 |
| Managed money sull'oro (COT) | -0.02 | -0.03 | +0.05 | +0.01 | -0.05 | -0.27 | +0.46 | +0.02 |
| Macchie solari (placebo) | -0.15 | +0.05 | -0.10 | -0.06 | -0.02 | -0.44 | +0.26 | +0.01 |
| Fase lunare (placebo) | -0.00 | +0.01 | -0.04 | +0.18 | +0.04 | -0.24 | +0.30 | -0.03 |

`settimana dopo`: correlazione tra la variazione della serie e il rendimento BTC della settimana successiva. Soglia multipla per questa colonna: 0.20.

## 4. Anticipo: chi si muove una settimana prima di BTC

Le 10 più alte in valore assoluto (soglia multipla 0.20):

- Robinhood: +0.16
- COT Futures Treasury 5 anni - hedge fund netti / OI: +0.14
- COT Futures Treasury Bond - hedge fund netti / OI: +0.14
- Chicago Fed NFCI: -0.12
- Hashrate: -0.11
- COT Futures gas naturale (NYMEX) - managed money netti / OI: -0.11
- Hashrate: -0.10
- Constellation Energy: +0.10
- Blocchi al giorno: -0.10
- Gas naturale Henry Hub: -0.09

## 5. Macro mensile: variazione annua di BTC contro variazione annua della macro

Ritardo k = la macro di k mesi prima. Le finestre di 12 mesi si sovrappongono: ~180 mesi valgono ~15 osservazioni indipendenti, quindi anche r = 0,5 può essere caso. La colonna `annuale` usa solo i dati di dicembre (indipendenti, ma pochissimi).

| Serie | lag 0 | lag 3 | lag 6 | lag 9 | lag 12 | annuale (n) |
|---|---|---|---|---|---|---|
| M2 USA (M2SL) | +0.19 | +0.17 | +0.15 | +0.09 | +0.02 | +0.23 (15) |
| Base monetaria USA (BOGMBASE) | +0.52 | +0.35 | +0.14 | -0.10 | -0.26 | +0.51 (15) |
| Bilancio Fed (WALCL) | +0.29 | +0.22 | +0.13 | +0.03 | -0.10 | +0.31 (15) |
| CPI (CPIAUCSL) | -0.16 | -0.30 | -0.37 | -0.37 | -0.25 | -0.27 (15) |
| CPI core (CPILFESL) | -0.38 | -0.40 | -0.39 | -0.29 | -0.19 | -0.36 (15) |
| PCE core (PCEPILFE) | -0.32 | -0.37 | -0.37 | -0.31 | -0.23 | -0.32 (15) |
| Disoccupazione (UNRATE, punti) | -0.06 | +0.06 | +0.23 | +0.30 | +0.22 | +0.02 (15) |
| Payrolls (PAYEMS) | -0.05 | -0.15 | -0.27 | -0.29 | -0.16 | -0.09 (15) |
| Treasury 10y (DGS10, punti) | +0.02 | +0.01 | -0.04 | -0.25 | -0.37 | -0.09 (15) |
| Tasso reale 10y (DFII10, punti) | -0.13 | -0.10 | -0.12 | -0.25 | -0.33 | -0.12 (15) |
| Fed funds (DFF, punti) | -0.24 | -0.21 | -0.15 | -0.12 | -0.09 | -0.32 (15) |
| Dollaro DXY | -0.59 | -0.54 | -0.30 | +0.03 | +0.18 | -0.52 (15) |
| Oro (GC=F) | -0.06 | -0.08 | -0.07 | -0.01 | +0.17 | -0.19 (15) |
| Nasdaq 100 | +0.38 | +0.30 | +0.19 | -0.02 | -0.22 | +0.44 (15) |
| S&P 500 | +0.47 | +0.37 | +0.20 | -0.06 | -0.31 | +0.55 (15) |
| Debito federale (Debt to the Penny) | +0.04 | +0.05 | +0.13 | +0.18 | +0.17 | -0.01 (15) |
| Liquidità netta Fed (WALCL - TGA - RRP) | +0.48 | +0.39 | +0.23 | +0.04 | -0.16 | +0.52 (15) |
| M2 USA - versioni dell'epoca (ALFRED) | +0.17 | +0.13 | +0.08 | +0.02 | -0.05 | +0.22 (15) |
| CPI - versioni dell'epoca (ALFRED) | -0.16 | -0.25 | -0.35 | -0.37 | -0.29 | -0.27 (15) |
| CPI core - versioni dell'epoca (ALFRED) | -0.38 | -0.42 | -0.43 | -0.37 | -0.27 | -0.38 (15) |
| Payrolls - versioni dell'epoca (ALFRED) | -0.07 | -0.16 | -0.26 | -0.28 | -0.18 | -0.11 (15) |
| Disoccupazione (punti) - versioni dell'epoca (ALFRED) | -0.06 | +0.04 | +0.19 | +0.26 | +0.20 | +0.01 (15) |
| PCE - versioni dell'epoca (ALFRED) | -0.21 | -0.30 | -0.38 | -0.37 | -0.26 | -0.28 (15) |
| PCE core - versioni dell'epoca (ALFRED) | -0.38 | -0.43 | -0.45 | -0.38 | -0.25 | -0.38 (15) |
| Produzione industriale - versioni dell'epoca (ALFRED) | +0.09 | -0.03 | -0.15 | -0.20 | -0.13 | +0.04 (15) |
| Vendite al dettaglio - versioni dell'epoca (ALFRED) | +0.12 | +0.03 | -0.08 | -0.21 | -0.23 | +0.01 (15) |

## 6. PIL: variazione annua di BTC contro variazione annua del PIL (trimestrale)

| Paese | lag 0 | lag 1 trim | lag 2 trim | lag 4 trim | senza 2020-21 | n |
|---|---|---|---|---|---|---|
| USA (reale) | -0.12 | -0.30 | -0.38 | -0.26 | -0.41 | 57 |
| USA (nominale) | -0.26 | -0.41 | -0.46 | -0.31 | -0.46 | 57 |
| Area euro (reale) | -0.08 | -0.31 | -0.47 | -0.32 | -0.30 | 57 |
| Germania (reale) | +0.12 | -0.16 | -0.36 | -0.20 | +0.18 | 57 |
| Giappone (reale) | +0.02 | -0.13 | -0.23 | -0.28 | -0.07 | 57 |
| Regno Unito (reale) | -0.07 | -0.26 | -0.36 | -0.20 | -0.26 | 57 |
| Cina (nominale, fino al 2023) | +0.31 | +0.03 | -0.15 | +0.02 | +0.35 | 57 |

## 7. Capitalizzazioni (miliardi di USD)

| Asset | inizio holdout | oggi |
|---|---|---|
| Azioni USA società non finanziarie (Z.1) | 65,333 | 83,051 |
| Debito federale USA | 38,377 | 40,808 |
| Oro (stima) | 29,786 | 27,071 |
| M2 USA | 22,223 | 23,533 |
| AAPL | 4,119 | 5,078 |
| MSFT | 3,557 | 3,405 |
| NVDA | 4,466 | 3,154 |
| AMZN | 2,478 | 2,760 |
| AVGO | 1,950 | 1,481 |
| TSLA | 1,501 | 1,455 |
| Bitcoin | 1,837 | 956 |
| AMD | 360 | 703 |
| ORCL | 634 | 287 |
| Stablecoin totali | 303 | 279 |
| NFLX | 393 | 242 |
| Ether | 403 | 177 |

Le capitalizzazioni di oggi sono mostrate solo come contesto: non entrano in nessuna correlazione.

