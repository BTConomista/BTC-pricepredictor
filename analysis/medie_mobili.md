# Medie mobili e prezzo di BTC: cosa è successo in passato

Generato da `scripts/study_moving_averages.py` il 08/12/2026. **Studio descrittivo, non un backtest.**

- Dati CoinMarketCap fino al 08/12/2025; gli ultimi 12 mesi (holdout) non sono usati.
- Rendimenti in variazione percentuale; `p` = probabilità di ottenere una differenza così grande scegliendo a caso lo stesso numero di giorni (sotto 0,05 = difficile da spiegare col caso).
- Confronti fatti in tutto: **38**. Con tanti confronti, qualche p sotto 0,05 esce per caso (circa 2 attesi): conta solo ciò che è forte e coerente tra timeframe.

## A. Golden cross e death cross (giornaliero)

- **Golden cross (medie semplici 50/200)**: 12 eventi dal 2011.
  - Nei 90 giorni PRIMA dell'incrocio il prezzo si era già mosso in media di +26.7%.
  - 30g dopo: media +1.7%, mediana -2.8%, positivi 50% (n=12). Giorno qualunque: media +7.9%, positivi 57%. p = 0.50
  - 90g dopo: media +8.6%, mediana +10.4%, positivi 67% (n=12). Giorno qualunque: media +26.2%, positivi 63%. p = 0.39
  - 180g dopo: media +26.2%, mediana +42.9%, positivi 75% (n=12). Giorno qualunque: media +57.4%, positivi 69%. p = 0.39
  - 365g dopo: media +82.9%, mediana +110.8%, positivi 82% (n=11). Giorno qualunque: media +132.5%, positivi 77%. p = 0.51
- **Death cross (medie semplici 50/200)**: 13 eventi dal 2011.
  - Nei 90 giorni PRIMA dell'incrocio il prezzo si era già mosso in media di -26.8%.
  - 30g dopo: media -6.6%, mediana -2.5%, positivi 42% (n=12). Giorno qualunque: media +7.9%, positivi 57%. p = 0.10
  - 90g dopo: media +15.4%, mediana +29.1%, positivi 58% (n=12). Giorno qualunque: media +26.2%, positivi 63%. p = 0.61
  - 180g dopo: media +9.9%, mediana +12.3%, positivi 50% (n=12). Giorno qualunque: media +57.4%, positivi 69%. p = 0.16
  - 365g dopo: media +25.4%, mediana +41.0%, positivi 55% (n=11). Giorno qualunque: media +132.5%, positivi 77%. p = 0.10
- **Golden cross (medie esponenziali 50/200)**: 10 eventi dal 2011.
  - Nei 90 giorni PRIMA dell'incrocio il prezzo si era già mosso in media di +10.3%.
  - 30g dopo: media +9.5%, mediana +7.4%, positivi 60% (n=10). Giorno qualunque: media +7.9%, positivi 57%. p = 0.88
  - 90g dopo: media +19.2%, mediana +19.5%, positivi 70% (n=10). Giorno qualunque: media +26.2%, positivi 63%. p = 0.77
  - 180g dopo: media +26.7%, mediana +26.9%, positivi 70% (n=10). Giorno qualunque: media +57.4%, positivi 69%. p = 0.44
  - 365g dopo: media +90.4%, mediana +114.6%, positivi 70% (n=10). Giorno qualunque: media +132.5%, positivi 77%. p = 0.61
- **Death cross (medie esponenziali 50/200)**: 11 eventi dal 2011.
  - Nei 90 giorni PRIMA dell'incrocio il prezzo si era già mosso in media di -32.6%.
  - 30g dopo: media -2.4%, mediana +2.7%, positivi 50% (n=10). Giorno qualunque: media +7.9%, positivi 57%. p = 0.30
  - 90g dopo: media +10.3%, mediana +10.4%, positivi 60% (n=10). Giorno qualunque: media +26.2%, positivi 63%. p = 0.49
  - 180g dopo: media +1.2%, mediana -8.4%, positivi 40% (n=10). Giorno qualunque: media +57.4%, positivi 69%. p = 0.11
  - 365g dopo: media +18.6%, mediana -21.7%, positivi 40% (n=10). Giorno qualunque: media +132.5%, positivi 77%. p = 0.08

Elenco degli eventi: `analysis/medie_mobili_incroci.csv`.

## B. Prezzo sopra o sotto la media

- **Media 50 giorni** (185 finestre di 30 giorni non sovrapposte):
  - sopra la media (111 volte): 30 giorni dopo in media +11.7%, positivi 62%, volatilità annua 75%;
  - sotto la media (74 volte): in media +2.6%, positivi 55%, volatilità annua 71%;
  - differenza +8.5 punti log, t = 1.8 (sotto la soglia convenzionale di 2).
  - solo 2011-2017: sopra +20.2% (n=61), sotto +4.1% (n=28)
  - solo 2018-holdout: sopra +2.0% (n=50), sotto +1.6% (n=46)
- **Media 100 giorni** (183 finestre di 30 giorni non sovrapposte):
  - sopra la media (113 volte): 30 giorni dopo in media +12.7%, positivi 64%, volatilità annua 74%;
  - sotto la media (70 volte): in media -1.5%, positivi 51%, volatilità annua 67%;
  - differenza +13.5 punti log, t = 3.2 (sopra la soglia convenzionale di 2).
  - solo 2011-2017: sopra +21.3% (n=59), sotto -2.2% (n=28)
  - solo 2018-holdout: sopra +4.0% (n=54), sotto -0.9% (n=42)
- **Media 200 giorni** (180 finestre di 30 giorni non sovrapposte):
  - sopra la media (119 volte): 30 giorni dopo in media +10.5%, positivi 61%, volatilità annua 72%;
  - sotto la media (61 volte): in media -0.7%, positivi 56%, volatilità annua 66%;
  - differenza +10.7 punti log, t = 2.5 (sopra la soglia convenzionale di 2).
  - solo 2011-2017: sopra +18.4% (n=62), sotto -3.5% (n=22)
  - solo 2018-holdout: sopra +2.5% (n=57), sotto +0.9% (n=39)

## C. Mayer multiple (prezzo / media 200 giorni)

- **Rendimento a 6 mesi** per fascia di Mayer multiple:
  - < 0,8: 880 giorni in 9 anni diversi; mediana +9.2%, positivi 53%
  - 0,8-1: 990 giorni in 13 anni diversi; mediana +12.8%, positivi 54%
  - 1-1,5: 2206 giorni in 14 anni diversi; mediana +50.4%, positivi 82%
  - 1,5-2,4: 825 giorni in 12 anni diversi; mediana +59.4%, positivi 69%
  - > 2,4: 340 giorni in 7 anni diversi; mediana -13.0%, positivi 42%
- **Rendimento a 12 mesi** per fascia di Mayer multiple:
  - < 0,8: 880 giorni in 9 anni diversi; mediana +57.2%, positivi 74%
  - 0,8-1: 955 giorni in 12 anni diversi; mediana +56.0%, positivi 65%
  - 1-1,5: 2059 giorni in 13 anni diversi; mediana +160.1%, positivi 86%
  - 1,5-2,4: 822 giorni in 12 anni diversi; mediana +62.0%, positivi 75%
  - > 2,4: 340 giorni in 7 anni diversi; mediana -10.5%, positivi 48%
- I giorni consecutivi condividono quasi tutta la finestra futura: le osservazioni indipendenti sono poche (circa una per anno e fascia).

## D. Media 200 settimane e minimi dei cicli

- La media 200 settimane esiste dal 05/2014 (servono quasi 4 anni di dati). Settimane chiuse sotto: 52 su 604.
- Minimo del ciclo 2015 (settimana del 12/01/2015): minimo -12% rispetto alla media 200 settimane; chiusure sotto la media nel periodo: 5 settimane.
- Minimo del ciclo 2018 (settimana del 10/12/2018): minimo -0% rispetto alla media 200 settimane; chiusure sotto la media nel periodo: 0 settimane.
- Minimo del ciclo 2022 (settimana del 21/11/2022): minimo -35% rispetto alla media 200 settimane; chiusure sotto la media nel periodo: 31 settimane.
- Sono solo 3 cicli: è una regolarità da tenere d'occhio, non una regola.

## E. La media fa da supporto o resistenza?

- **Tocco**: il prezzo arriva da sopra (supporto) o da sotto (resistenza) e la sfiora (tolleranza 0,5% su 4h, 1% su 1d, 2% su 1w).
- **Tiene**: dopo 6 candele (4h), 10 (1d) o 4 (1w) il prezzo è ancora dalla stessa parte.
- **Linee di controllo**: la stessa media spostata di -10%, -5%, +5%, +10%. Hanno la stessa forma e lo stesso trend, ma nessun trader le guarda. Se la media vera tiene molto più spesso, allora conta come livello; se tiene quanto le linee di controllo, l'effetto è solo il trend.

- 4h, media 50, supporto: tiene 55% su 794 tocchi; linee di controllo 60% su 1266; differenza -5 punti (z = -2.1)
- 4h, media 50, resistenza: tiene 59% su 819 tocchi; linee di controllo 51% su 1285; differenza +8 punti (z = 3.6)
- 4h, media 100, supporto: tiene 56% su 510 tocchi; linee di controllo 58% su 1283; differenza -1 punti (z = -0.4)
- 4h, media 100, resistenza: tiene 58% su 511 tocchi; linee di controllo 53% su 1223; differenza +6 punti (z = 2.2)
- 4h, media 200, supporto: tiene 58% su 368 tocchi; linee di controllo 56% su 1107; differenza +2 punti (z = 0.7)
- 4h, media 200, resistenza: tiene 61% su 378 tocchi; linee di controllo 53% su 1111; differenza +8 punti (z = 2.8)
- 1d, media 50, supporto: tiene 61% su 142 tocchi; linee di controllo 66% su 507; differenza -6 punti (z = -1.2)
- 1d, media 50, resistenza: tiene 58% su 134 tocchi; linee di controllo 55% su 463; differenza +4 punti (z = 0.7)
- 1d, media 100, supporto: tiene 68% su 82 tocchi; linee di controllo 63% su 337; differenza +5 punti (z = 0.9)
- 1d, media 100, resistenza: tiene 50% su 82 tocchi; linee di controllo 54% su 296; differenza -4 punti (z = -0.6)
- 1d, media 200, supporto: tiene 62% su 48 tocchi; linee di controllo 65% su 236; differenza -2 punti (z = -0.3)
- 1d, media 200, resistenza: tiene 59% su 46 tocchi; linee di controllo 52% su 176; differenza +7 punti (z = 0.9)
- 1w, media 20, supporto: tiene 71% su 48 tocchi; linee di controllo 67% su 171; differenza +4 punti (z = 0.6)
- 1w, media 20, resistenza: tiene 59% su 34 tocchi; linee di controllo 51% su 142; differenza +7 punti (z = 0.8)
- 1w, media 50, supporto: tiene 61% su 18 tocchi; linee di controllo 57% su 89; differenza +4 punti (z = 0.3)
- 1w, media 50, resistenza: tiene 50% su 16 tocchi; linee di controllo 55% su 67; differenza -5 punti (z = -0.4)
- 1w, media 200, supporto: tiene 58% su 12 tocchi; linee di controllo 70% su 44; differenza -12 punti (z = -0.8)

Tabella completa: `analysis/medie_mobili_supporti.csv`.

## F. Attraversamenti della media 200 giorni

- Il prezzo ha attraversato la media 200 giorni 95 volte in 15 anni (circa 6 all'anno).
- Nel 59% dei casi è tornato dall'altra parte entro 10 giorni: molti attraversamenti sono falsi segnali.
