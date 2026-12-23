# Backtest: cosa ha funzionato su BTC

> **Archivio storico, non validato dopo l'audit del 23/12/2026.** Tutti i risultati e i CSV in `analysis/backtest/` sono precedenti alle correzioni: non vanno interpretati come risultati confermati, né usati per concludere su rendimento, volatilità, livelli o operatività. Ritardo 4h, missingness, censura dei livelli, scaling e diritti/PIT richiedono un nuovo esperimento. Nessun holdout aperto o numero rigenerato in questa correzione. Vedi [protocollo aggiornato](backtest_protocollo.md) e [proposte v2](backtest_proposte_v2.md).


Eseguiti il 23/12/2026 con `scripts/run_backtests.py`. Regole e soglie erano fissate prima, in [`backtest_protocollo.md`](backtest_protocollo.md). Periodo: 01/01/2014 - 07/12/2025. Il protocollo originario escludeva dal calcolo le barre successive al cutoff dell'08/12/2025; l'audit ha però rilevato che il caricatore originale leggeva il file prima di filtrarlo e altri studi avevano un cutoff diverso. Non è quindi dimostrato un holdout mai esaminato in tutto il progetto.

## In breve

- **Nessuna delle 160 regole supera la soglia**, e nessuna arriva nemmeno al livello "indizio".
- **Il trend è la famiglia più promettente**: tutte e 18 le regole hanno battuto una posizione costante di pari esposizione. Il vantaggio però è quasi sparito dal 2024.
- **Supporti e resistenze non funzionano come livelli speciali**: il prezzo rimbalza sui livelli finti quanto su quelli veri.
- **Altri asset, macro, on-chain e derivati** non migliorano in modo dimostrabile la previsione del rendimento.
- **La volatilità si prevede, il rendimento quasi no.**

## 1. Le regole

![Regole](backtest/regole.png)

- L'**alpha di timing** è il rendimento annuo in più rispetto a una posizione costante con la stessa esposizione media. Dice se la regola sceglie i giorni giusti.
- 32 regole su 160 hanno p < 0,05 prese da sole; per puro caso se ne aspettano circa 8. Molte però sono versioni dello stesso segnale di trend.
- Con 160 tentativi, la regola più fortunata supera t = 3,8 nel 5% dei casi. La migliore vera si ferma a 3,1.

Le migliori, al netto dei costi (compra e tieni: +50% l'anno, Sharpe 0,93, drawdown massimo -83%):

- **Donchian 55/20 su 4h**: +56% l'anno, Sharpe 1,30, drawdown -48%, investita il 36% del tempo. Alpha positivo in tutti e tre i periodi. p = 0,003, p corretto = 0,22.
- **Trend + struttura swing**: +58%, Sharpe 1,25, drawdown -57%. p corretto 0,42.
- **Prezzo sopra la media 50 giorni**: +64%, Sharpe 1,27, drawdown -62%. p corretto 0,49.
- **Donchian 20/10 giornaliero**: +57%, Sharpe 1,25, drawdown -52%. p corretto 0,51.
- **Golden cross**: +41%, Sharpe 0,89. Peggio di compra e tieni.

Le peggiori sono quasi tutte regole che comprano i cali o escono sulla forza:

- **Rimbalzo su supporto swing su 4h**: -17% l'anno. È l'unica che sceglie i momenti peggio del caso anche dopo la correzione (p = 0,017).
- **Rimbalzo su supporto swing N=10 giornaliero**: -21% l'anno (p corretto 0,07).
- **Uscire con RSI sopra 70**: +7% l'anno contro il 50% di compra e tieni (p corretto 0,11). I giorni "ipercomprati" sono stati tra i migliori.

La correzione sul lato negativo è stata aggiunta dopo aver visto i risultati: vale come osservazione, non come prova.

## 2. Il trend regge?

![Curve](backtest/curve.png)

Il "voto di trend" è la media di sei regole (medie 50/100/200, rendimento a 30/90/180 giorni).

- **A favore**:
  - +58% l'anno e Sharpe 1,20, contro +50% e 0,93 di compra e tieni;
  - regge con costi dello 0,50% per lato (Sharpe 1,10) e con tre giorni di ritardo (1,19);
  - l'alpha è positivo per tutte le 36 combinazioni di regola e lunghezza provate, da 10 a 365 giorni;
  - le stesse regole hanno alpha positivo in 80 casi su 90 su ETH, LTC, XRP, SOL e DOGE. Sono mercati molto legati a BTC, quindi non sono prove indipendenti.
- **Contro**:
  - alpha mediano delle regole di trend: +28% l'anno nel 2014-19, +16% nel 2020-23, **+0,6% dal 2024**;
  - su 14 mercati non crypto (indici, oro, petrolio, valute, singole azioni) l'alpha è positivo solo in 41 casi su 252;
  - **il drawdown più basso viene dall'essere meno investiti, non dal timing**: una posizione costante al 59% scende del 62%, il voto di trend del 63%;
  - in versione long/short sul perpetuo, con il funding reale dal 2020, lo Sharpe scende a 0,50. La parte short da sola perde il 18% l'anno.

**Scegliere ogni anno la regola migliore sul passato**, dal 2017: Sharpe 1,09 contro 1,08 di compra e tieni, con +51% l'anno contro +66%. Con le prime cinque regole insieme lo Sharpe sale a 1,21, ma il rendimento resta sotto (+52%).

## 3. Supporti e resistenze

57.309 tocchi di livelli veri contro 208.645 di livelli finti. Tutti i tipi: swing, numeri tondi, massimo e minimo del mese, volume profile, aperture di mese e anno, massimo storico, Fibonacci, medie mobili.

- **Su 49 confronti, uno solo resta significativo, e va al contrario**: i supporti swing N=3 su 4h tengono nel 43,3% dei tocchi, quelli finti nel 45,2%. La differenza è reale ma troppo piccola per guadagnarci.
- **Numeri tondi su 4h come supporto**: 40% contro 47% dei livelli finti. Non significativo dopo la correzione.
- **Fibonacci**: nessun effetto significativo.
- **Media 50 su 4h come resistenza**, la candidata dello studio sulle medie: +5 punti, z = 1,7. **Non confermata.**
- **Confluenza**: sul giornaliero, con almeno tre altri livelli vicini, il prezzo tiene nel 47% dei casi contro il 40% (z = 1,4). Su 4h l'effetto non c'è.
- Un ordine sul livello, con stop e target a 1 ATR, perde al netto dei costi in 48 casi su 49.
- **Controllo del metodo**: su 20 mercati simulati, senza alcun livello speciale, le differenze restano in media attorno a zero.

Percentuali sotto il 50% sono normali: se una candela tocca sia stop sia target, il test conta una rottura. La regola è la stessa per livelli veri e finti.

## 4. Gli altri dati

- **Altri asset** (24 serie più 5 regole su rapporti e incroci, 53 regole): alpha positivo in 33, mediana vicina a zero. Le migliori sono high yield (HYG), Strategy e Treasury 2 anni; nessuna si avvicina alla soglia. USD/JPY in salita ha funzionato al contrario del previsto.
- **Derivati**: la più interessante è "retail poco long" (Sharpe 1,22 contro 0,83 dal 2020), ma i dati coprono solo cinque anni e p corretto è 0,89.
- **Macro**: liquidità netta della Fed e M2 non danno un timing utile.
- **On-chain e sentiment**: comprare con Fear & Greed sotto 25 ha reso meno del caso, e così il Puell multiple basso.
- **Halving**: i primi 540 giorni hanno un alpha del 29%, ma sono solo tre o quattro episodi e la finestra di 540 giorni è nota col senno di poi.
- **Placebo** (luna e macchie solari): negativi, come deve essere.

## 5. Il modello con tutto insieme

Regressione ridge ristimata ogni mese solo sul passato. R² fuori campione rispetto alla media storica:

- **Rendimento a 1 giorno**: solo prezzo +0,3%; con livelli +0,2%; con altri asset -0,2%; con macro -0,2%; con on-chain 0,0%; con tutto -0,2%.
- **Rendimento a 7 giorni**: negativo per tutti i modelli dal 2014.
- **Derivati, dal 2020**: +0,1% a 1 giorno contro -0,2% del solo prezzo. Non significativo, su 809 giorni.
- Quello 0,3% è statisticamente diverso da zero preso da solo (p = 0,005), ma non basta per guadagnare: usato come strategia dà Sharpe 0,95 contro 1,08 di compra e tieni.
- **Volatilità dei 7 giorni dopo**: R² del **26%** con il solo modello HAR (volatilità di ieri, della settimana, del mese). Aggiungere i derivati riduce l'errore di un altro 7%, ma su soli 797 giorni; l'on-chain dell'1%; altri asset e macro peggiorano.

## 6. Cosa ne ricavo

1. **Separare direzione e rischio.** La volatilità è la parte prevedibile: è la base giusta per il target del progetto, cioè la distribuzione dei prezzi futuri.
2. **Il trend va tenuto come ipotesi, non come segnale operativo.** Il candidato è il Donchian 55/20 su 4h.
3. **I livelli orizzontali non vanno messi nel modello** come segnali di rimbalzo.
4. **Tenere chiuso l'holdout.** Nessuna regola ha superato i test, quindi non c'è ancora niente da verificare lì.

## Limiti

- Gli Sharpe del 2014-2017 vengono da un mercato molto più piccolo di quello di oggi.
- Le regole usano parametri standard e una posizione alla volta: non escludono strategie più complesse.
- I flussi degli ETF spot non sono stati provati: i dati sono privati e non sono nel repository.
- Fuori dal mercato si guadagna zero. Con un rendimento sulla liquidità, le regole meno investite andrebbero un po' meglio.
- `explore_correlations.py` e `study_moving_averages.py` calcolano l'holdout come "oggi meno 12 mesi": a ogni rilancio ne leggono un pezzo. I backtest usano invece una data fissa.

## File

In [`backtest/`](backtest/): `regole.csv` (tutte le regole e le misure), `parametri_trend.csv`, `varianti_trend.csv`, `selezione_annuale.csv`, `selezione_scelte.csv`, `altri_mercati.csv`, `livelli.csv`, `livelli_forza.csv`, `modello.csv`, `modello_volatilita.csv`, `modello_strategia.csv`.
