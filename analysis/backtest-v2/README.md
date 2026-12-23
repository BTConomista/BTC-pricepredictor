# Backtest V2: risultati

Eseguito il 23/12/2026 secondo [`backtest v2.md`](../../backtest%20v2.md). Regole fissate prima, in [`protocollo.md`](protocollo.md) (commit `589d727`, precedente a ogni risultato). Risultati **storici esplorativi**: dal 01/01/2017 al 07/12/2025, su un periodo già studiato in V1. La conferma può venire solo dalle previsioni in [`prospettico/`](prospettico/), partite il 23/12/2026.

## In breve

- **Volatilità: sì, a 1 e 7 giorni.** HAR e GARCH battono sia la volatilità recente sia la media storica. A 30 giorni nessuno batte in modo solido la media storica.
- **Intervalli di prezzo: sì a 1 giorno, poco.** Adattarli alla volatilità prevista riduce l'errore del 2,5%. A 7 e 30 giorni il vantaggio non è dimostrato.
- **Barriere: no.** Le frequenze storiche sono già ben calibrate. Formula browniana e filtro di trend non fanno meglio.
- **Supporti e resistenze: nessuna prova** che vengano toccati meno di un livello qualsiasi alla stessa distanza.
- **I quattro modelli di prezzo: no.** Power Law, Stock-to-Flow, Rainbow e Cycle Repeat sbagliano molto più del prezzo invariato, a tutti gli orizzonti.
- **Direzione: no.** Nessun modello di rendimento batte il prezzo invariato.

## Stato dei cinque punti

- **1. Volatilità:** implementato, testato, eseguito.
- **2. Intervalli e barriere:** implementato, testato, eseguito. Prima previsione vera emessa.
- **3. Macro:** implementato e testato su dati inventati. **Non eseguito: mancano consenso storico e prezzo al minuto con diritti verificati.** Archivio delle aspettative aperto con 4 voci.
- **4. Sette modelli:** quattro modelli e SMA200/Mayer eseguiti. **Realized Price/MVRV e Mining Difficulty non eseguiti sullo storico: nessun vintage prima del 18/11/2026.**
- **5. Prospettico e blocchi:** blocchi ricavati dal prezzo eseguiti. Specifica congelata, prima emissione fatta. **Macro, altri asset, derivati, on-chain e sentiment non eseguiti: nessun input verificato.**

## 1. Volatilità

![Volatilità](volatilita.png)

- 3.263, 3.257 e 3.234 previsioni a 1, 7 e 30 giorni, stesse date per tutti i modelli.
- **QLIKE** (più bassa è meglio):

| Modello | 1 giorno | 7 giorni | 30 giorni |
|---|---|---|---|
| Ultimi h giorni | 88,862 | 0,911 | 0,495 |
| Ultimi 30 giorni | 0,329 | 0,413 | 0,495 |
| Media storica | 0,313 | 0,315 | 0,315 |
| EWMA | 0,227 | 0,303 | 0,409 |
| HAR | 0,166 | 0,218 | **0,259** |
| GARCH(1,1) | **0,161** | **0,205** | 0,264 |

- **Promossi dal protocollo:** EWMA a 1, 7 e 30 giorni; HAR e GARCH a 1 e 7. Tutti i p di Holm sono sotto 0,02. A 30 giorni HAR e GARCH hanno p 0,020, ma nel 2023-25 sono appena peggio della persistenza (−0,006 e −0,004), quindi non passano.
- **La regola era troppo generosa.** In QLIKE anche la semplice media storica batte la persistenza. Il confronto con la media è stato aggiunto **dopo** aver visto i risultati:
  - HAR e GARCH la battono a 1 e 7 giorni (p di Holm fino a 0,012, tutti i sottoperiodi positivi);
  - EWMA non la batte a nessun orizzonte e a 30 giorni fa peggio, anche se il protocollo la promuove;
  - a 30 giorni HAR e GARCH hanno p non corretto di circa 0,06: non dimostrato.
- **Il vantaggio dipende dalla metrica.** La QLIKE punisce soprattutto chi sottostima il rischio. In errore assoluto medio HAR e GARCH non battono gli ultimi 30 giorni:
  - a 7 giorni: 26,9 e 25,2 punti di volatilità contro 25,2; EWMA 24,2;
  - sul log della volatilità a 7 giorni: −13% e −5% contro gli ultimi 30 giorni; EWMA +6%.
  - Motivo: prevedono la varianza media, più alta di quella tipica. A 7 giorni prevedono in media il 73% e il 69% contro un 61% reale.
- **Uso ragionevole:** GARCH o HAR per dimensionare il rischio a 1-7 giorni; la media storica a 30 giorni.
- **Convenzione V1** (target spostato di un giorno, 7 giorni, log-volatilità): HAR ha R² 26,2% contro la media storica, in linea con il 26,2% pubblicato in V1, e 30,1% contro la persistenza a 7 giorni.

## 2A. Intervalli di prezzo

![Intervalli](intervalli.png)

- **1 giorno:** i quattro modelli scalati sulla volatilità sono promossi. L'errore medio (pinball) scende da 0,847% a 0,826% del prezzo: il 2,5%. PERS30 si ferma a 0,830%.
- **7 giorni:** il migliore è GARCH, 2,360 contro 2,375. p 0,12, e nel 2020-22 fa peggio.
- **30 giorni:** GARCH e HAR 5,83 contro 5,91. p 0,15 e 0,13. EWMA e PERS30 fanno peggio del benchmark.
- **Copertura al 90%:** tra 89% e 91% sull'intero periodo, per il benchmark e i cinque candidati. Ma le frequenze storiche fisse a 30 giorni coprivano l'80% nel 2017-19 e il 98% nel 2023-25: troppo strette allora, troppo larghe poi. GARCH va da 86% a 96%.
- **Code gaussiane:** a 30 giorni l'intervallo «al 90%» contiene solo l'81% degli esiti. A 1 giorno quello «al 50%» ne contiene il 61%.
- **Deriva:** aggiungere il rendimento mediano passato non migliora (p 0,16, 0,29 e 0,26).

![Prima previsione](prima_previsione.png)

## 2B. Barriere

![Barriere](barriere.png)

- **Frequenze reali, barriere a ±1 deviazione standard:**
  - 1 giorno: sopra 23%, sotto 24%, nessuna 53%;
  - 7 giorni: 28%, 25%, 46%;
  - 30 giorni: 29%, 30%, 42%.
- Nessuno dei 18 confronti passa. Il più vicino è il moto browniano a 30 giorni (p 0,024, dopo Holm 0,44).
- A 1 giorno la formula browniana sbaglia: prevede il 37% di «nessuna» contro il 53% reale.
- **Ordine ambiguo:** 68 giorni su 3.263 a 1 giorno con ±1; 0 o 1 finestre negli altri orizzonti. Assegnarle tutte sopra o tutte sotto non cambia le conclusioni. Finestre censurate: una per configurazione.
- **Supporti e resistenze, 7 giorni** (160 finestre): resistenza toccata per prima nel 30,6% dei casi contro il 35,8% atteso per distanza, p 0,12; supporto 38,1% contro 35,4%, p 0,43. A 30 giorni le finestre sono 25: troppo poche per dire qualcosa.

## 4. I modelli già presenti

- **Errore medio percentuale contro prezzo invariato:**

| Modello | 1 giorno | 7 giorni | 30 giorni |
|---|---|---|---|
| Prezzo invariato | 2,5% | 7,0% | 16,0% |
| Cycle Repeat | 4,1% | 11,7% | 28,5% |
| Power Law | 42,4% | 42,7% | 43,5% |
| Stock-to-Flow (variante) | 89,6% | 89,0% | 87,0% |
| Rainbow (dal 12/05/2020) | 31,4% | 31,5% | 31,9% |

- Nel periodo di Rainbow il prezzo invariato sbaglia di 2,1%, 5,9% e 13,4%.
- **Direzione:** a 1 e 7 giorni nessuno indovina più di «sempre su». A 30 giorni Power Law 58,2% contro 55,8% e Rainbow 58,6% contro 55,1%: scarti piccoli, non sottoposti a test.
- **Fotografie archiviate** (14-21/12/2026): 8 esiti a 1 giorno, 2 a 7. Errore medio a 1 giorno: prezzo invariato 2,7%, Cycle 3,1%, Power Law 211%, S2F 249%, Rainbow 255%. Troppo poche per una conclusione, ma i livelli impliciti di Power Law, S2F e Rainbow sono oggi tra 3 e 3,4 volte il prezzo.
- Sono livelli di lungo periodo, non previsioni a scadenza. Così vanno presentati.

## 5. Che cosa aggiungono i riferimenti e i livelli

- **Rendimenti:** nessuno dei 15 confronti batte il prezzo invariato.
- **Distanza dalla Power Law sulla volatilità:** unico blocco promosso su 36, a 1 giorno. Riduce l'errore dell'1,0%, quasi nulla nel 2023-25. A 7 giorni la riduzione è del 5,5% (p di Holm 0,021), ma nel 2023-25 peggiora: non passa.
- **Mayer (SMA200):** nessun contributo dimostrato su rendimento, volatilità o coda.
- **Livelli tecnici:** nessun contributo. Sul rendimento a 30 giorni peggiorano l'errore del 2,5%.
- **Evento di coda:** la Power Law è la più vicina (7 giorni, −3,2%, p 0,005), ma dopo la correzione p 0,18.

## Limiti e problemi trovati

- **Prezzo da una sola fonte.** Licenza CC BY 4.0 verificata su Explore21. Le condizioni di Bitstamp, a monte, no.
- **Persistenza a 1 giorno:** benchmark troppo debole. Con un solo rendimento la QLIKE esplode. Per questo era stata aggiunta la persistenza a 30 giorni.
- **Regola di promozione della volatilità:** per una v2.1 il benchmark deve includere la media storica.
- **GARCH:** fissa la varianza di lungo periodo alla media campionaria. Contro la libreria `arch` (stima libera) la volatilità prevista differisce del 3-5% a 1 giorno e del 6-11% a 30.
- **S2F:** variante con offerta teorica, non il modello giornaliero. Il rapporto coincide con quello pubblicato entro il 3%.
- **Potenza bassa** a 30 giorni: circa 108 finestre indipendenti in nove anni.
- **Dopo il cutoff:** per emettere la prima previsione sono state lette le ultime 230 chiusure (dal 07/05/2026) e gli snapshot dei modelli. Nessun parametro è stato stimato o scelto su quei dati.
- **Prima emissione tardiva:** fatta alle 14:59 UTC, quando 15 delle 24 ore del target a 1 giorno erano già passate. Usa solo la chiusura del 22/12.

## Prossimi passi, in ordine

1. **Emettere ogni giorno.** Senza serie prospettica non c'è conferma. Attivo, vedi sotto.
2. **Aspettative macro:** archiviare un consenso prima di ogni evento in [`macro/calendario_eventi.csv`](macro/calendario_eventi.csv). Serve una fonte con diritti chiari. Il calendario BLS è da verificare (403 da questo ambiente).
3. **Prezzo al minuto o orario con licenza:** sblocca event study, barriere ambigue e volatilità realizzata intraday, che è il miglioramento più promettente per HAR.
4. **v2.1 della volatilità:** media storica tra i benchmark, media semplice di HAR e GARCH come candidato. Da congelare prima di guardare gli esiti prospettici.
5. **MVRV e difficulty:** valutazione prospettica con gli snapshot giornalieri, dopo almeno 90 giorni.

### Automazione (attiva dal 24/12/2026)

- Un'attività pianificata lancia ogni mattina `python scripts/v2/quotidiano.py` e fa commit dei soli file in `prospettico/`. Il riassunto leggibile è [`prospettico/STATO.md`](prospettico/STATO.md).
- Il comando si ferma da solo se manca l'ultima chiusura o se l'esito è già osservabile. **Un giorno saltato resta saltato**: niente emissioni retrodatate.
- **Dopo ogni novità** (nuovo backtest, nuova specifica, file spostati) si controlla che il comando giri ancora. Una specifica nuova si aggiunge a `PASSI` in `quotidiano.py` e parte dal giorno dopo, senza riscrivere l'attività.
- Nessuna ristima automatica. Una modifica richiede una nuova `specifica_vX.Y.json`; la vecchia versione continua a emettere.
- **Dal 1° gennaio 2027** Explore21 chiede una chiave gratuita per lo storico completo via API. Lo script la legge da `EXPLORE21_KEY`, mai dal repository. Se servirà anche per le ultime 230 chiusure, non è chiaro dalla documentazione.
- Prima lettura dopo 90 giorni, conferma non prima di 12 mesi.
- Le routine giornaliere esistenti non sono state toccate.

## Verifiche

- `tests/test_v2.py`: 41 test sintetici. Tra questi: troncare la storia in due date non cambia nessuna previsione già emessa; Power Law, Rainbow e Cycle coincidono con `models/run.py`.
- **Falsi allarmi dei test al 5%**, 1.000 simulazioni senza alcun effetto: con 3.250 osservazioni SPA 6,3% e Holm 5,6%; con 600 osservazioni 8,3% e 7,9%. I test sono quindi un po' generosi sui campioni corti. Le barriere a 7 e 30 giorni sono in questo caso, ma non danno risultati positivi.
- Suite completa: 314 superati, 24 esclusi (gli stessi test storici non autorizzati di prima), 0 falliti.
- Esecuzione ripetuta due volte: tutti i CSV identici byte per byte.
- QLIKE delle tre serie semplici, pinball del benchmark e stati delle barriere a 7 giorni ricalcolati con codice indipendente: stessi valori.
- Report, CSV e grafici V1 non modificati.

## File

- [`risultati/`](risultati/): tutte le tabelle, più `meta.json` con commit, hash dei dati, semi e versioni.
- [`fonti.json`](fonti.json): fonte ammessa e fonti escluse, con i motivi.
- [`prospettico/`](prospettico/): specifica congelata e previsioni. [`macro/`](macro/): aspettative e calendario.
- Codice: [`scripts/v2/`](../../scripts/v2/). Comandi nel [protocollo](protocollo.md#comandi).

Data: Explore21 (https://charts.explore21.com), CC BY 4.0, [Bitcoin price](https://charts.explore21.com/bitcoin-price), 23/12/2026. Ricerca, non un consiglio di investimento.
