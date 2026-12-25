# Stato delle previsioni

> **ARCHIVIO LEGACY, NON USARE COME PREVISIONE PROSPETTICA.** Le finestre precedenti iniziavano prima dell’emissione. I record e gli esiti originali sono conservati, ma non comparabili su orizzonti interi. [Revisione e annotazioni](../../forecast-maintenance/README.md). [Nuovo protocollo](../../live-touch/README.md).

Riscritto dal passo giornaliero il 25/12/2026 alle 09:46 UTC. Gli originali sono nei file `.jsonl` e non cambiano mai.

## Volatilità, intervalli e barriere (v2.0)

Ultima chiusura usata: 24/12/2026, 49.187 $. Intervalli e volatilità con GARCH.

- **1 giorno** (chiusura del 25/12/2026): 50% tra 48.395 e 50.080 $; 90% tra 46.399 e 52.157 $; volatilità annua 74%.
- **7 giorni** (chiusura del 31/12/2026): 50% tra 46.834 e 52.055 $; 90% tra 41.831 e 58.647 $; volatilità annua 73%.
- **30 giorni** (chiusura del 23/01/2027): 50% tra 43.996 e 56.179 $; 90% tra 35.810 e 71.710 $; volatilità annua 72%.

Giorni emessi: 3. Errore medio finora, modello GARCH contro il suo benchmark (più basso è meglio):

- 1g, volatilità, QLIKE: 0.234 contro 0.323 (2 esiti)
- 1g, intervalli, pinball %: 0.937 contro 0.958 (2 esiti)

## Probabilità di toccare un livello (v4.0)

Prezzo di partenza: 49.187 $. Conta anche un tocco di un istante. Tra parentesi il minimo e il massimo tra cinque metodi.

- **30.000 $** (-39%): 1 giorno <1% (<1%-<1%); 7 giorni 1% (<1%-1%); 30 giorni 6% (3%-9%); 90 giorni 17% (11%-22%).
- **35.000 $** (-29%): 1 giorno <1% (<1%-<1%); 7 giorni 3% (<1%-3%); 30 giorni 13% (10%-18%); 90 giorni 26% (21%-38%).
- **40.000 $** (-19%): 1 giorno <1% (<1%-<1%); 7 giorni 10% (6%-10%); 30 giorni 28% (23%-36%); 90 giorni 44% (39%-60%).
- **45.000 $** (-9%): 1 giorno 6% (3%-6%); 7 giorni 34% (26%-41%); 30 giorni 54% (50%-69%); 90 giorni 66% (63%-82%).
- **50.000 $** (+2%): 1 giorno 57% (47%-69%); 7 giorni 84% (79%-88%); 30 giorni 92% (90%-94%); 90 giorni 94% (94%-97%).
- **55.000 $** (+12%): 1 giorno 3% (<1%-3%); 7 giorni 27% (20%-30%); 30 giorni 55% (51%-62%); 90 giorni 72% (72%-77%).
- **60.000 $** (+22%): 1 giorno <1% (<1%-<1%); 7 giorni 10% (6%-10%); 30 giorni 33% (30%-38%); 90 giorni 56% (56%-62%).
- **65.000 $** (+32%): 1 giorno <1% (<1%-<1%); 7 giorni 5% (1%-5%); 30 giorni 22% (18%-27%); 90 giorni 45% (45%-52%).

Esiti finora, errore di Brier contro la semplice frequenza storica (più basso è meglio):

- nessun esito maturato

## Direzione dalla fase del ciclo (v3.0)

Prezzo di partenza: 49.187 $. Giorni dall'halving: 978.

- **90 giorni** (chiusura del 24/03/2027): **più alto** di oggi. Cicli passati concordi: 3 su 3. Regola giusta nel 70% dei giorni 2017-25, contro 60% di «sempre su».
- **180 giorni** (chiusura del 22/06/2027): **più alto** di oggi. Cicli passati concordi: 3 su 3. Regola giusta nel 78% dei giorni 2017-25, contro 65% di «sempre su».
- **365 giorni** (chiusura del 24/12/2027): **più alto** di oggi. Cicli passati concordi: 3 su 3. Regola giusta nel 86% dei giorni 2017-25, contro 74% di «sempre su».

## Fasce al 70% (v3.0)

Ogni affermazione è costruita per essere vera circa 7 volte su 10. Non dicono la direzione.

- **1 giorno** (25/12/2026): chiude tra 47.621 e 51.037 $; non tocca 47.452 $; non tocca 50.878 $.
- **7 giorni** (31/12/2026): chiude tra 44.908 e 55.562 $; non tocca 44.510 $; non tocca 54.601 $.
- **14 giorni** (07/01/2027): chiude tra 42.671 e 59.170 $; non tocca 42.332 $; non tocca 57.352 $.
- **30 giorni** (23/01/2027): chiude tra 39.980 e 68.009 $; non tocca 39.331 $; non tocca 63.477 $.
- **60 giorni** (22/02/2027): chiude tra 36.725 e 87.681 $; non tocca 35.680 $; non tocca 73.762 $.
- **90 giorni** (24/03/2027): chiude tra 35.711 e 108.221 $; non tocca 33.243 $; non tocca 84.862 $.

Esiti finora:

- fascia a 1 giorni: 1 giuste su 2

## Segnale di forza (v3.1)

Si accende quando il prezzo è oltre 2 deviazioni standard sopra la media a 50 giorni. Oggi: -0,75. **Spento: nessuna previsione.**

- 7 giorni: nel 2012-25 giusto nel 71% dei giorni accesi, contro 55% di «sempre su». Esiti veri finora: 0 giusti su 0.
- 14 giorni: nel 2012-25 giusto nel 72% dei giorni accesi, contro 56% di «sempre su». Esiti veri finora: 0 giusti su 0.
- 30 giorni: nel 2012-25 giusto nel 73% dei giorni accesi, contro 57% di «sempre su». Esiti veri finora: 0 giusti su 0.

## Calendario del ciclo (v3.0, congelato)

Date attese dagli intervalli dei tre crolli oltre il 75%. Tre casi soli: indicazione, non previsione affidabile.

- minimo: intorno al 23/10/2026
- prossimo massimo: intorno al 16/09/2029
- minimo successivo: intorno al 04/10/2030
- minimo, da minimo a minimo: intorno al 25/10/2026

Data: Explore21 (https://charts.explore21.com), CC BY 4.0. Ricerca, non un consiglio di investimento.
