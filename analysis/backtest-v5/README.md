# Backtest V5: due o tre indicatori insieme, e ogni indicatore con altri mercati

Eseguito il 25/12/2026. Regole fissate prima in [`protocollo.md`](protocollo.md) (commit `6cfb35f`, precedente a ogni risultato; aggiunta G nel commit `7679487`). Risultati **storici esplorativi** fino al 07/12/2025, su anni già studiati in V1, V2, V3 e V4.

## In breve

- **Quasi 700.000 combinazioni, nessuna promossa.**
- **Fino a un mese combinare non aiuta.** La migliore di migliaia di terne non supera quella che si trova per fortuna in un mercato senza direzione. Due indicatori insieme battono il migliore dei due solo nel 7-19% dei casi, a seconda dell'orizzonte.
- **A due e tre mesi c'è un indizio: ciclo + dollaro.** Dal 2021 azzecca il 68% a 60 giorni e il 75% a 90; dire sempre «su» il 54% e il 57%. Il p corretto va da 0,03 a 0,11: la soglia fissata prima era 0,01.
- **Nasdaq, S&P 500, oro e VIX:** le posizioni degli speculatori su quei mercati aiutano in 43 casi su 120, e nessun miglioramento regge. Il dollaro invece aiuta in 27 casi su 30.
- **Perché il ciclo a 90 giorni batte «sempre su»:** ha detto «giù» nel 2018 e nel 2022. Negli altri sette anni ha fatto peggio, 66,6% contro 71,5%.
- **V4 va corretto:** il «tempo dal massimo storico», l'unica lettura che lì superava la correzione, non regge. La fase del ciclo a 90 giorni invece la supera, per poco.

## 1. I quattro ingredienti a uno, due, tre

![Insiemi](insiemi.png)

- **Fino a 30 giorni** nessuno dei 15 insiemi supera «sempre su» di più di 1 punto.
- **A 60 e 90 giorni** aiutano solo insiemi che contengono il ciclo, e nessuno fa meglio del ciclo da solo.
- **Tutti e quattro insieme:** da 2 a 11 punti sotto «sempre su».
- **Posizioni su Bitcoin (COT):** peggiorano quasi tutto. Da sole, a 90 giorni, 16 punti in meno.

## 2. Ogni ingrediente con altri dati

![Mappa](mappa.png)

Undici famiglie in più: tendenza, on-chain, attenzione, geopolitica, dollaro, tassi, liquidità della Fed, posizioni degli speculatori su Nasdaq, S&P 500, oro e VIX.

- **Il dollaro è l'unico che aiuta quasi sempre.** Aggiunto a ciascun ingrediente migliora 27 caselle su 30, in mediana di 2,8 punti. L'effetto cresce con l'orizzonte.
- **Posizioni su Nasdaq, S&P 500, oro e VIX:** migliorano 43 caselle su 120, in mediana tolgono 0,7 punti. L'aumento più grande è dell'S&P 500 sulle posizioni BTC a 30 giorni, 6 punti, ma l'insieme resta alla pari con «sempre su».
- **Tassi e geopolitica:** più spesso peggiorano. **Liquidità della Fed:** quasi neutra.
- **Nessuna casella supera la correzione.** Ogni famiglia è stata confrontata con sé stessa a date rimescolate, 1.000 volte:
  - sotto p 0,05 ci sono 15 caselle su 240, per caso ne aspetteremmo 12; 13 sono del dollaro;
  - la più forte è ciclo + dollaro a 30 giorni: 7,5 punti in più, p 0,003, corretto 0,22.
- **Prezzi di Nasdaq, S&P 500 e oro:** nel repository vengono da Yahoo, esclusa dai backtest pubblicati per i diritti d'uso. La stessa ricerca con quei prezzi è stata fatta in privato e non si pubblica.

## 3. Ciclo + dollaro da vicino

![Per anno](per_anno.png)

| Periodo e orizzonte | Ciclo + dollaro | Solo ciclo | Sempre «su» | p corretto | Finestre indipendenti |
|---|---|---|---|---|---|
| Dal 2017, 60 giorni | 64,6% | 59,8% | 57,7% | 0,24 | 53 |
| Dal 2017, 90 giorni | 70,7% | 65,3% | 60,1% | 0,04 | 35 |
| Dal 2021, 60 giorni | 68,3% | 58,6% | 54,3% | 0,03 | 29 |
| Dal 2021, 90 giorni | 75,3% | 67,1% | 57,0% | 0,11 | 19 |

- **Che cosa fa:** quando il dollaro è salito nei tre mesi prima, abbassa la probabilità di rialzo data dal ciclo.
- **Quanto pesa un anno solo:** dal 2017, a 90 giorni, il vantaggio è di 10,5 punti con il 2022 e di 4,1 senza.
- **Aggiungere la liquidità della Fed** cambia poco: 68,8% a 60 giorni e 76,0% a 90 dal 2021 (p corretto 0,03 e 0,09).
- **Non è promosso** perché il p corretto resta sopra 0,01, e dal 2021 le finestre indipendenti sono meno di 30.
- **La regola pura del ciclo**, quella che le previsioni quotidiane emettono a 90 giorni: 70,0% contro 60,1%. Senza il 2022, 67,8% contro 64,4%. Senza il 2018 e il 2022, 66,6% contro 71,5%.

## 4. La migliore contro la fortuna

![Migliore e caso](migliore_e_caso.png)

- **La terna migliore** è fase del ciclo + giorni dal massimo storico + dollaro a 90 giorni: 76% a 90 giorni dal 2021, 19 punti sopra «sempre su». Nei mercati finti, dove la direzione è imprevedibile, la terna più fortunata guadagna di solito 9 punti, e in 5 casi su 100 almeno 17. Per quella sola casella p è 0,03; contando tutte le caselle provate 0,63.
- **Il dollaro torna sempre:** le 20 terne con il p corretto più basso lo contengono tutte, e 19 contengono anche i giorni dal massimo storico.
- **Scegliere solo sul passato.** Ogni 91 giorni si prendono le 25 combinazioni migliori fino a quel momento e si vota:

| Dal 2021, punti sopra «sempre su» | 7 giorni | 30 giorni | 60 giorni | 90 giorni |
|---|---|---|---|---|
| Singoli | −1,6 | +1,9 | −0,1 | −3,7 |
| Coppie | −0,9 | −3,2 | −3,6 | +2,6 |
| Terne | −2,7 | +0,4 | −1,5 | +0,8 |
| Famiglie intere | −2,2 | +2,5 | +3,7 | +8,8 |

- Nessuna riga supera la correzione. La migliore, le famiglie a 90 giorni, ha p corretto 0,11.

## 5. Tocco di −10% e regole sì/no

- **Tocco di −10%:** nessuna delle 61.386 correzioni alla probabilità ufficiale di V4 regge (p corretto minimo 0,10).
- **Regole «A e B e C»:** 530.405. Scelte sul passato con almeno il 70% di successi, nel trimestre dopo ne mantengono molti meno.
  - A 7 giorni parlano in metà dei giorni, promettono il 79% e azzeccano il 58,5%; le stesse chiamate in giorni a caso il 51,3%. Vantaggio positivo in ogni triennio, p corretto 0,06: il secondo indizio, ma non passa.
  - A 14 giorni o più, niente.

## 6. Il metodo è tarato?

La stessa procedura su 100 mercati inventati senza direzione, trattati come veri. Quante volte grida al risultato:

| Soglia | Attesi | Indicatori | Famiglie | Scelte sul passato |
|---|---|---|---|---|
| 5%, a 7 giorni | 5% | 7% | 4% | 6% |
| 5%, a 30 giorni | 5% | 6% | 6% | 5% |
| 5%, a 90 giorni | 5% | 7% | 9% | 6% |
| 1%, a 7 giorni | 1% | 0% | 2% | 0% |
| 1%, a 30 giorni | 1% | 1% | 1% | 2% |
| 1%, a 90 giorni | 1% | 3% | 1% | 2% |

- La regressione lineare usata qui dà la stessa direzione della logistica di V4 almeno nel 94% dei giorni. Il solo ciclo a 90 giorni dal 2021 fa 67,1% con la lineare e 69,8% con la logistica.

## 7. Le prove di V4 rifatte

V4 giudicava due gruppi di prove spostando il segnale nel tempo. Su mercati inventati quel metodo, con indicatori di prezzo lenti, dà falsi allarmi circa nel 20% dei casi invece del 5%. Qui le stesse prove con 1.000 mercati finti.

| Prova | p corretto in V4 | p corretto qui |
|---|---|---|
| Tempo dal massimo storico, −10% entro 7 giorni | 0,02 | **0,53** |
| Fase del ciclo, rialzo a 90 giorni | 1,00 | **0,04** |
| Regola del ciclo a 90 giorni, valore economico | 0,02 | **0,008** |
| Regola del ciclo a 180 giorni, valore economico | 0,03 | **0,012** |
| Regola della forza a 14 giorni, valore economico | 0,001 | **0,054** |

- **Le 78 letture singole:** 6 sotto p 0,05, per caso ne aspetteremmo 4. Una sola supera la correzione, ed è cambiata: la fase del ciclo.
- **Le regole economiche:** quanto lo Sharpe supera quello di comprare e tenere, costo 0,10%. Con lo 0,30% i p corretti sono 0,008, 0,011 e 0,054.
- **Il ciclo ne esce più solido, la forza meno.** Ma il ciclo è nato guardando questi anni, e la forza è stata scelta tra 141 condizioni: un mercato finto non toglie questo vantaggio.

## 8. Che cosa dicono al 24/12/2026

Chiusura a 49.187 $. Pesi stimati solo fino al 07/12/2025, dati all'ultimo valore uscito. Probabilità che il prezzo sia più alto dopo:

| Insieme | 7 giorni | 30 giorni | 60 giorni | 90 giorni |
|---|---|---|---|---|
| Solo ciclo | 56% | 61% | 66% | 74% |
| Ciclo + dollaro | 51% | 52% | 51% | 55% |
| Ciclo + dollaro + liquidità Fed | 50% | 50% | 49% | 53% |
| Tutti e quattro gli ingredienti | 49% | 54% | 63% | 72% |

- Il ciclo dice «su». Il dollaro frena: l'indice della Fed è salito del 4,6% dal 25 settembre al 18 dicembre.
- Descrizione, non una previsione congelata. Tutti gli insiemi in [`oggi_2026-12-24.csv`](risultati/oggi_2026-12-24.csv).

## 9. Che cosa cambia nelle previsioni quotidiane

- **Niente.** Nessuna combinazione ha superato i criteri, quindi nessuna specifica nuova. Restano v2, v3.0, v3.1 e v4.0.
- Ciclo + dollaro si può confermare o smentire solo su dati che non ha mai visto.

## 10. Limiti

- Gli stessi anni sono stati studiati quattro volte, e l'idea del ciclo è nata guardandoli: anche il confronto con i mercati finti è generoso con lui.
- A 90 giorni dal 2021 le finestre davvero indipendenti sono 19. Un ciclo intero dura quattro anni: i ribassi osservati sono due.
- Sentiment, on-chain e geopolitica hanno lo storico di oggi: non si può provare che non sia stato corretto dopo.
- La regressione è lineare: un legame che esiste solo in casi estremi può sfuggirle. Le regole sì/no coprono in parte questo caso.
- Funding, open interest, liquidazioni e conti long e short degli exchange non entrano: diritti di ripubblicazione non verificati.
- Ricerca, non un consiglio di investimento.

## 11. File

- [`risultati/`](risultati/): tutti i numeri di questa pagina. `dopo_*.csv` contiene l'aggiunta G.
- Codice: [`scripts/v5/`](../../scripts/v5/). Per rieseguire, con `D` e `C` cartelle fuori dal repository:
  - `python scripts/v2/esperimenti.py` scarica i prezzi, `python scripts/v5/esegui_v5.py scarica --dati D` gli export on-chain;
  - `python scripts/v5/esegui_v5.py tutto --dati D --out C`, poi `taratura`, poi `python scripts/v5/aggiunte.py --dati D --out C`.
- La ricerca è stata eseguita due volte, la seconda da una copia pulita del repository: i risultati coincidono riga per riga.
- Prezzo e on-chain: Explore21 (https://charts.explore21.com), CC BY 4.0.
- Sentiment: Alternative.me, Crypto Fear & Greed Index, https://alternative.me/crypto/fear-and-greed-index/
- Geopolitica: Dario Caldara e Matteo Iacoviello, Geopolitical Risk Index, CC BY, https://www.matteoiacoviello.com/gpr.htm
- Posizioni: CFTC. Dollaro e liquidità: Federal Reserve. Tassi: U.S. Treasury. Attenzione: Wikimedia, CC0.
