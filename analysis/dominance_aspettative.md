# Dominance e aspettative macro: cosa è successo a BTC in passato

Generato da `scripts/study_dominance_expectations.py` il 11/12/2026. **Studio descrittivo, non un backtest.**

- Dati fino al 11/12/2025: gli ultimi 12 mesi (holdout) non sono usati.
- `r` = correlazione (da -1 a +1); `t` = quanto è lontana dal caso: sotto 2 in valore assoluto è compatibile con il caso.
- Confronti fatti in tutto: **94**. Su tanti confronti, circa 5 supereranno |t| = 2 per puro caso: conta ciò che è forte e coerente tra periodi.
- Soglie indicative per una correlazione su un singolo confronto: |r| > 0,14 con ~200 settimane, > 0,08 con ~600 settimane, > 0,16 con ~150 mesi.

## 1. Dominance

Fonte: CoinMarketCap (capitalizzazione totale e di BTC, giornaliera dal 2013), Coin Metrics (ETH), DefiLlama (stablecoin, dal 2017). Altcoin = tutto tranne BTC, ETH e stablecoin.

### 1.1 Stessa settimana (variazione della dominance in punti contro rendimento BTC)

- **Dominance BTC**: 2014-19: +0.14 (n=313); 2020-23: +0.23 (n=209); 2024-hold: +0.08 (n=101)
- **Dominance ETH**: 2014-19: -0.14 (n=228); 2020-23: +0.31 (n=209); 2024-hold: +0.25 (n=101)
- **Dominance altcoin (tutto tranne BTC, ETH, stable)**: 2014-19: -0.06 (n=313); 2020-23: -0.11 (n=209); 2024-hold: +0.05 (n=101)
- **Dominance stablecoin**: 2014-19: -0.33 (n=108); 2020-23: -0.73 (n=209); 2024-hold: -0.76 (n=101)

Lettura: una parte è **meccanica**. Se BTC sale più delle altre monete la sua dominance sale per definizione; se tutto il mercato scende, la quota delle stablecoin (che non scendono) sale da sola. Queste correlazioni descrivono, non prevedono.

### 1.2 Anticipo: la dominance delle ultime 4 settimane dice qualcosa sulle prossime 4?

Finestre di 4 settimane non sovrapposte, dal 2014.

- Dominance BTC: r = +0.11, t = +1.4 (n=155)
- Dominance ETH: r = -0.09, t = -1.0 (n=133)
- Dominance altcoin (tutto tranne BTC, ETH, stable): r = -0.07, t = -0.9 (n=155)
- Dominance stablecoin: r = +0.02, t = +0.2 (n=103)
- Rapporto ETH/BTC: r = -0.05, t = -0.6 (n=133)
- **Crescita delle stablecoin in circolazione** (non la quota, il valore in dollari): r = -0.09, t = -1.0 (n=103). Misura i dollari che entrano nel mondo crypto, senza l'effetto meccanico del prezzo.
- Per confronto, il rendimento BTC delle 4 settimane prima: r = +0.16, t = +2.0 (n=155)

### 1.3 Regimi: chi guida il mercato nelle 4 settimane precedenti

Rendimento medio di BTC nelle 4 settimane DOPO, secondo cosa è successo nelle 4 settimane PRIMA:

- BTC scende e la dominance scende (vendite su BTC, rifugio in stablecoin): -0.3% in media, positivi 54% (n=35)
- BTC sale e la sua dominance sale (BTC guida): +5.9% in media, positivi 62% (n=53)
- BTC scende ma la dominance sale (fuga verso BTC): +1.9% in media, positivi 50% (n=36)
- BTC sale ma la dominance scende (le altcoin corrono di più: 'altseason'): +3.4% in media, positivi 45% (n=31)
- Tutte le finestre: +3.0% in media (n=155)

### 1.4 Quota delle stablecoin come liquidità in attesa

Quota alta = tanti dollari parcheggiati rispetto al valore del mercato. Rendimento BTC nelle 13 settimane successive, finestre non sovrapposte dal 2019:

- Correlazione tra quota e rendimento successivo: r = -0.03, t = -0.1 (n=27): solo ~25 finestre indipendenti, servono anni di dati in più per una conclusione.
- Quota sopra la mediana (7.2%): +11.2% in media; sotto: +15.1%.

## 2. Aspettative

### 2a. Aspettative di mercato (settimanali)

Variazione settimanale in punti percentuali contro rendimento settimanale di BTC.

- **Inflazione attesa a 5 anni (breakeven)**
  - stessa settimana: 2014-19: +0.07 (n=313); 2020-23: +0.25 (n=209); 2024-hold: +0.14 (n=101)
  - settimana dopo: 2014-19: +0.06 (n=313); 2020-23: +0.04 (n=209); 2024-hold: +0.05 (n=100)
- **Inflazione attesa a 10 anni (breakeven)**
  - stessa settimana: 2014-19: +0.05 (n=313); 2020-23: +0.28 (n=209); 2024-hold: +0.16 (n=101)
  - settimana dopo: 2014-19: +0.05 (n=313); 2020-23: +0.02 (n=209); 2024-hold: +0.02 (n=100)
- **Inflazione attesa tra 5 e 10 anni (5y5y)**
  - stessa settimana: 2014-19: +0.02 (n=313); 2020-23: +0.25 (n=209); 2024-hold: +0.13 (n=101)
  - settimana dopo: 2014-19: +0.01 (n=313); 2020-23: -0.01 (n=209); 2024-hold: -0.01 (n=100)
- **Tasso Treasury 2 anni**
  - stessa settimana: 2014-19: +0.08 (n=313); 2020-23: -0.18 (n=209); 2024-hold: +0.10 (n=101)
  - settimana dopo: 2014-19: -0.03 (n=313); 2020-23: -0.01 (n=209); 2024-hold: +0.06 (n=100)
- **Tagli o rialzi attesi nei prossimi 2 anni (2 anni - Fed funds)**
  - stessa settimana: 2014-19: +0.08 (n=313); 2020-23: -0.02 (n=209); 2024-hold: +0.13 (n=101)
  - settimana dopo: 2014-19: +0.04 (n=313); 2020-23: +0.02 (n=209); 2024-hold: +0.04 (n=100)
- **Tagli o rialzi attesi nel prossimo anno (1 anno - Fed funds)**
  - stessa settimana: 2014-19: +0.11 (n=313); 2020-23: -0.04 (n=209); 2024-hold: +0.15 (n=101)
  - settimana dopo: 2014-19: +0.03 (n=313); 2020-23: +0.10 (n=209); 2024-hold: +0.01 (n=100)
- **Tasso reale 10 anni (TIPS)**
  - stessa settimana: 2014-19: +0.00 (n=313); 2020-23: -0.27 (n=209); 2024-hold: -0.02 (n=101)
  - settimana dopo: 2014-19: +0.01 (n=313); 2020-23: -0.03 (n=209); 2024-hold: -0.09 (n=100)
- **Mutui a 30 anni**
  - stessa settimana: 2014-19: -0.04 (n=313); 2020-23: -0.22 (n=209); 2024-hold: -0.05 (n=101)
  - settimana dopo: 2014-19: -0.01 (n=313); 2020-23: -0.03 (n=209); 2024-hold: +0.23 (n=100)

### 2b. Sondaggi e immobiliare (mensili)

Variazione dell'ultimo dato pubblicato contro il rendimento di BTC nel mese in cui è uscito e nel mese dopo. I sondaggi della Fed di New York partono dal 2013.

- **Michigan: inflazione attesa a 1 anno** (n=143): mese in cui esce +0.05 (t +0.5); mese dopo +0.09 (t +1.1); livello contro i 3 mesi dopo -0.17
- **NY Fed: inflazione attesa a 1 anno** (n=140): mese in cui esce -0.11 (t -1.3); mese dopo -0.01 (t -0.2); livello contro i 3 mesi dopo -0.21
- **NY Fed: inflazione attesa a 3 anni** (n=138): mese in cui esce -0.12 (t -1.5); mese dopo -0.03 (t -0.3); livello contro i 3 mesi dopo -0.15
- **Cleveland Fed: inflazione attesa a 1 anno** (n=176): mese in cui esce +0.05 (t +0.7); mese dopo -0.03 (t -0.4); livello contro i 3 mesi dopo -0.20
- **Cleveland Fed: inflazione attesa a 10 anni** (n=176): mese in cui esce +0.07 (t +1.0); mese dopo -0.02 (t -0.3); livello contro i 3 mesi dopo -0.17
- **NY Fed: probabilità di tassi più alti** (n=147): mese in cui esce -0.12 (t -1.5); mese dopo -0.08 (t -1.0); livello contro i 3 mesi dopo +0.13
- **NY Fed: probabilità di disoccupazione più alta** (n=147): mese in cui esce +0.10 (t +1.2); mese dopo +0.01 (t +0.1); livello contro i 3 mesi dopo +0.18
- **NY Fed: probabilità di azioni più alte** (n=147): mese in cui esce -0.11 (t -1.3); mese dopo +0.02 (t +0.2); livello contro i 3 mesi dopo +0.19
- **NY Fed: crescita attesa del debito pubblico** (n=147): mese in cui esce +0.05 (t +0.6); mese dopo +0.07 (t +0.8); livello contro i 3 mesi dopo -0.13
- **NY Fed: prezzi delle case attesi a 1 anno** (n=128): mese in cui esce -0.06 (t -0.7); mese dopo -0.01 (t -0.1); livello contro i 3 mesi dopo -0.18
- **Michigan: fiducia dei consumatori** (n=175): mese in cui esce +0.03 (t +0.5); mese dopo +0.01 (t +0.1); livello contro i 3 mesi dopo -0.01
- **Philadelphia Fed: attività attesa a 6 mesi** (n=174): mese in cui esce -0.02 (t -0.2); mese dopo -0.02 (t -0.2); livello contro i 3 mesi dopo +0.13
- **Cantieri avviati** (n=174): mese in cui esce +0.09 (t +1.2); mese dopo -0.04 (t -0.5); livello contro i 3 mesi dopo +0.10
- **Permessi di costruzione** (n=175): mese in cui esce +0.09 (t +1.2); mese dopo +0.07 (t +0.9); livello contro i 3 mesi dopo +0.17
- **Vendite di case nuove** (n=172): mese in cui esce +0.07 (t +0.9); mese dopo +0.15 (t +2.0); livello contro i 3 mesi dopo +0.16
- **Mesi di offerta di case nuove** (n=163): mese in cui esce -0.14 (t -1.8); mese dopo -0.17 (t -2.2); livello contro i 3 mesi dopo -0.01
- **Prezzi delle case Case-Shiller (destagionalizzato)** (n=176): mese in cui esce -0.15 (t -2.0); mese dopo -0.11 (t -1.5); livello contro i 3 mesi dopo -0.15
- **Mutui a 30 anni** (n=175): mese in cui esce -0.09 (t -1.2); mese dopo +0.01 (t +0.1); livello contro i 3 mesi dopo -0.07
- **CPI abitazione (shelter)** (n=182): mese in cui esce -0.23 (t -3.2); mese dopo -0.19 (t -2.6); livello contro i 3 mesi dopo -0.08

### 2c. Giorni di CPI, payrolls e FOMC

Date esatte di pubblicazione dalle versioni ALFRED (CPI, payrolls) e dal calendario della Fed (FOMC). Il dato 'sorprende' quando i tassi a 2 anni si muovono molto nel giorno.

- **CPI** (142 giorni dal 2014):
  - movimento medio di BTC (in valore assoluto) 3.09% contro 2.31% negli altri giorni: x1.34 (p = 0.00)
  - per periodo: 2014-19 x1.39; 2020-23 x1.34; 2024-hold x1.10
  - controllo: le stesse date spostate di ±7 e ±14 giorni danno x0.89–x1.19
  - tassi a 2 anni su di oltre 5 centesimi (dato 'da falchi'): BTC -0.2% in media, positivi 41% (n=22)
  - tassi a 2 anni giù di oltre 5 centesimi (dato 'da colombe'): BTC +1.4% in media, positivi 57% (n=21)
  - tassi quasi fermi: BTC -0.1% in media, positivi 51% (n=97)
  - differenza colombe - falchi: +1.6 punti, t = +1.3
  - correlazione tra variazione del tasso a 2 anni e BTC nel giorno: r = -0.13 (n=140); negli altri giorni: r = -0.00
  - con l'inflazione attesa a 5 anni (breakeven) nel giorno del CPI: r = -0.15 (n=140)
- **Payrolls (rapporto sul lavoro)** (142 giorni dal 2014):
  - movimento medio di BTC (in valore assoluto) 2.19% contro 2.34% negli altri giorni: x0.93 (p = 0.73)
  - per periodo: 2014-19 x0.90; 2020-23 x0.90; 2024-hold x1.19
  - controllo: le stesse date spostate di ±7 e ±14 giorni danno x1.01–x1.15
  - tassi a 2 anni su di oltre 5 centesimi (dato 'da falchi'): BTC +0.4% in media, positivi 62% (n=34)
  - tassi a 2 anni giù di oltre 5 centesimi (dato 'da colombe'): BTC +0.2% in media, positivi 41% (n=17)
  - tassi quasi fermi: BTC -0.1% in media, positivi 52% (n=91)
  - differenza colombe - falchi: -0.2 punti, t = -0.2
  - correlazione tra variazione del tasso a 2 anni e BTC nel giorno: r = +0.15 (n=142); negli altri giorni: r = -0.03
- **FOMC (comunicato della Fed)** (94 giorni dal 2014):
  - movimento medio di BTC (in valore assoluto) 2.67% contro 2.33% negli altri giorni: x1.15 (p = 0.12)
  - per periodo: 2014-19 x0.90; 2020-23 x1.48; 2024-hold x1.36
  - controllo: le stesse date spostate di ±7 e ±14 giorni danno x0.97–x1.25
  - tassi a 2 anni su di oltre 5 centesimi (dato 'da falchi'): BTC -1.1% in media, positivi 21% (n=14)
  - tassi a 2 anni giù di oltre 5 centesimi (dato 'da colombe'): BTC +0.9% in media, positivi 76% (n=21)
  - tassi quasi fermi: BTC +0.3% in media, positivi 54% (n=59)
  - differenza colombe - falchi: +2.0 punti, t = +1.6
  - correlazione tra variazione del tasso a 2 anni e BTC nel giorno: r = -0.07 (n=94); negli altri giorni: r = -0.01
- Le variazioni dei tassi sono di fine giornata: descrivono la reazione dello stesso giorno, non permettono di anticiparla.
