# Backtest V4: probabilità di toccare un livello, e quattro ingredienti alla prova

Eseguito il 25/12/2026. Regole fissate prima in [`protocollo.md`](protocollo.md) (commit `f71aba0`, precedente a ogni risultato). Risultati **storici esplorativi** dal 2017 al 07/12/2025, su anni già studiati in V1, V2 e V3. La conferma può venire solo dalle previsioni in [`prospettico/`](prospettico/), partite il 25/12/2026.

La situazione del giorno, con la risposta sui 45.000 $, sta in [`lettura_2026-12-24.md`](lettura_2026-12-24.md).

## In breve

- **Probabilità di toccare un livello: funziona.** Per un livello lontano come i 45.000 $ di oggi, quando il metodo ha detto circa 34% entro 7 giorni è successo nel 33% dei casi. Scarto medio tra 1 e 3 punti, da 1 a 90 giorni.
- **Zone di prezzo, sentiment, ciclo e posizioni insieme: non funzionano.** Dal 2021 azzeccano la direzione nel 51%, 47% e 51% dei casi a 7, 30 e 90 giorni. Dire sempre «su»: 52%, 53% e 57%.
- **Da solo, il ciclo a 3 mesi** arriva al 70% contro il 57%, ma non supera la correzione per il numero di prove.
- **Un livello appena visitato non attira il prezzo** più di un altro alla stessa distanza.
- **Riunioni FOMC, scadenze di opzioni e futures, fine mese, borsa USA chiusa:** nessun effetto dimostrato.
- **Le regole di V3 su ciclo e forza** avrebbero reso più di comprare e tenere a parità di rischio, anche con i costi. Ma sono state trovate su questi stessi anni.

> **Correzione del 25/12/2026, dal [Backtest V5](../backtest-v5/README.md#7-le-prove-di-v4-rifatte).** Le letture singole della sezione 3 e il valore economico della sezione 5 erano giudicati spostando il segnale nel tempo. Su mercati inventati quel metodo, con indicatori di prezzo lenti, dà falsi allarmi circa nel 20% dei casi invece del 5%. Rifatti con 1.000 mercati finti:
>
> - il **tempo dal massimo storico** non supera più la correzione: p corretto 0,53 invece di 0,02;
> - la **fase del ciclo a 90 giorni** la supera per poco: 0,04 invece di 1;
> - **valore economico:** ciclo a 90 giorni 0,008, a 180 giorni 0,012, forza 0,054, invece di 0,02, 0,03 e 0,001.
>
> Il testo originale qui sotto resta com'era. Le altre sezioni usano altri metodi e non cambiano.

## 1. Toccare un livello

![Calibrazione](calibrazione.png)

- **Idea:** si conta quante volte, in passato, il prezzo si è allontanato almeno di tanto entro h giorni. Fino a 14 giorni la distanza si misura in unità della volatilità recente (EWMA); a 30 si fa la media di tre metodi; a 60 e 90 basta il conteggio semplice, perché nessun metodo lo batte con certezza.

| Entro | Metodo | Errore (Brier) | Conteggio semplice | p corretto | Scarto medio | Scarto nel triennio peggiore |
|---|---|---|---|---|---|---|
| 1 giorno | EWMA | 0,063 | 0,068 | 0,003 | 0,8 punti | 1,0 |
| 3 giorni | EWMA | 0,096 | 0,103 | 0,003 | 1,3 | 1,7 |
| 7 giorni | EWMA | 0,129 | 0,135 | 0,003 | 1,6 | 2,1 |
| 14 giorni | EWMA | 0,156 | 0,162 | 0,035 | 2,1 | 3,1 |
| 30 giorni | media dei tre | 0,181 | 0,185 | 0,027 | 2,6 | 6,2 |
| 60 giorni | conteggio semplice | 0,192 | 0,192 | – | 2,3 | 9,2 |
| 90 giorni | conteggio semplice | 0,190 | 0,190 | – | 2,5 | 9,3 |

- **Scarto:** quanto la probabilità dichiarata è lontana dalla frequenza reale.
- **Dove sbaglia:** i livelli vicini (5% sotto) sono stati toccati da 4 a 6 punti più spesso del previsto tra 7 e 90 giorni; quelli lontani (20% sotto), a 30-90 giorni, da 3 a 7 punti meno.
- **A un anno non è affidabile:** nel triennio peggiore lo scarto arriva a 14 punti.

**Aggiunto dopo i risultati**, per la distanza della domanda (−8,5%, da 49.187 a 45.000 $):

| Entro | Quando ha detto circa lo stesso numero di oggi | Giorni con volatilità 60-100% e prezzo oltre il 50% sotto il massimo storico |
|---|---|---|
| 7 giorni | previsto 34%, successo 33% (112 finestre indipendenti) | previsto 32%, successo 26% (92) |
| 14 giorni | 47%, 45% (64) | 45%, 36% (53) |
| 30 giorni | 53%, 57% (75) | 52%, 52% (31) |
| 60 giorni | 61%, 62% (50) | 61%, 61% (18) |
| 90 giorni | 66%, 67% (31) | 66%, 70% (14) |

**Aggiunta F, volatilità letta da massimi e minimi** (regole scritte nel [protocollo](protocollo.md) prima di eseguirla):

- A 1 giorno la probabilità migliora: errore da 0,0630 a 0,0618, in ogni triennio, p corretto 0,001. Qui la volatilità viene dalla candela intera, non dalla sola chiusura.
- A 3, 7 e 14 giorni il miglioramento c'è ma non supera la correzione (p corretto 0,11, 0,11 e 0,06). A 30, 60 e 90 giorni niente di dimostrato.
- Il metodo congelato v4.0 resta com'è.

## 2. Un livello già toccato

- **Venti prove, nessuna passa.** La differenza più grande è di 10 punti (livello 15% sotto, 60 giorni; p 0,05, corretto 0,94).
- **Dopo 27 crolli simili dal 2011** (almeno 25% in una settimana, si parte 19 giorni dopo il minimo), un livello dell'8,5% più basso è stato toccato entro 7, 14, 30, 60 e 90 giorni nel 41%, 56%, 63%, 67% e 70% dei casi. Dal 2017 i casi sono 14: 29%, 43%, 50%, 50% e 57%.
- **Il minimo del crollo** è stato superato entro 30 giorni nel 44% dei casi ed entro 90 nel 48%.
- **Dopo i minimi di ciclo (aggiunto dopo i risultati):** dal 5 dicembre 45.000 $ sta il 10,3% sopra il minimo. L'equivalente è stato toccato di nuovo nel 2019 (19 giorni dopo il punto confrontabile) e nel 2022 (2 giorni dopo), mai nel 2015. Un minimo di ciclo si riconosce però solo a cose fatte.

## 3. Quattro ingredienti

![Ingredienti](ingredienti.png)

Fonti: prezzo Explore21; sentiment **Alternative.me, Crypto Fear & Greed Index** (storico di oggi, non si può provare che non sia stato corretto); posizioni CFTC (COT sui futures Bitcoin del CME). Per questo la sezione è esplorativa.

- **Una variabile alla volta:** 78 letture, 9 con p singolo sotto 0,05 (per caso ne aspetteremmo 4), **una** supera la correzione.
- **Quella che passa, il tempo dal massimo storico:** poco dopo un massimo, un −10% entro 7 giorni è arrivato 6 punti più spesso del previsto; molto tempo dopo, 4 punti meno spesso (p corretto 0,02). Stesso segno a 30 e 90 giorni, ma lì non passa.
- **Paura estrema non vuol dire comprare.** Con l'indice nel terzo basso il prezzo era più alto dopo 7, 30 e 90 giorni nel 52%, 55% e 54% dei casi, contro il 54%, 57% e 61% di tutti i giorni.
- **Stare in basso nel range a 90 giorni non aiuta:** più alto dopo 7, 30 e 90 giorni nel 50%, 51% e 51% dei casi, contro il 55%, 57% e 60%.
- **Ciclo a 90 giorni:** più alto nel 71% dei casi quando la fase dice «su», nel 29% quando dice «giù». Pochi cicli: p 0,03, che sparisce con la correzione.
- **Posizioni del COT:** nessun segnale, né sulla direzione né sul rischio di −10%.
- **Tutto insieme peggiora:** anche la probabilità di toccare −10%, a cui si aggiungono i quattro ingredienti, diventa meno precisa di quella della sezione 1.

## 4. Giorni di eventi noti

Movimento del giorno (rendimento al quadrato diviso quello previsto), contro giorni uguali della settimana e dello stesso triennio:

- FOMC: 1,34 contro 1,29 (70 giorni, p 0,91).
- Scadenza opzioni Deribit: 0,83 contro 1,05 (107, p 0,35).
- Scadenza futures CME: 0,98 contro 1,04 (96, p 0,83).
- Fine mese: 0,71 contro 1,06 (107, p 0,20).
- Borsa USA chiusa: 0,78 contro 1,31 (85, p 0,10; corretto 0,99). Stesso segno in ogni triennio: è l'indizio più forte, ma non basta.
- Nessuno di questi giorni spinge il prezzo in una direzione.

## 5. Valore economico delle regole di V3

Costo dello 0,10% a ogni entrata o uscita, contanti a rendimento zero, 2017-2025:

| Regola | Resa annua | Sharpe | Perdita massima | Tempo investito | p corretto |
|---|---|---|---|---|---|
| Ciclo a 90 giorni | 87,7% | 1,42 | −60% | 64% | 0,02 |
| Ciclo a 180 giorni | 78,5% | 1,33 | −63% | 69% | 0,03 |
| Forza, 14 giorni | 63,6% | 1,46 | −53% | 29% | 0,001 |
| Comprare e tenere | 66,1% | 1,08 | −83% | 100% | – |

- **Il p** confronta la regola con la stessa sequenza di posizioni spostata nel tempo.
- **È un numero ottimista:** le regole sono nate guardando questi anni, e quella della forza è stata scelta tra 141 condizioni.
- **Perdite del 53-63%** restano enormi: nessuna di queste regole evita i mercati orso, li accorcia.
- Con un costo dello 0,30%: 84,1%, 77,3% e 61,2%.

## 6. Che cosa parte da oggi

- **v4.0:** ogni giorno la probabilità di toccare i livelli tondi (ogni 5.000 $, fino al 40% di distanza) entro 1, 3, 7, 14, 30, 60 e 90 giorni, con minimo e massimo tra cinque metodi. Parametri congelati sui dati fino al 07/12/2025.
- Riassunto quotidiano in [`STATO.md`](../backtest-v2/prospettico/STATO.md). Gli esiti si contano solo a finestra completa.
- **Non partono** regole sui quattro ingredienti: nessuna ha superato i criteri.

## 7. Limiti

- Gli stessi anni sono già stati studiati tre volte: i p sono ottimisti.
- «Toccare» vuol dire minimo o massimo di giornata su Bitstamp. Su un'altra piattaforma può cambiare di poche decine di dollari.
- Le finestre lunghe si sovrappongono: a 90 giorni i casi davvero indipendenti sono 36.
- Funding, open interest, liquidazioni e long/short degli exchange non entrano qui: i diritti di ripubblicazione non sono verificati.
- Ricerca, non un consiglio di investimento.

## 8. Che cosa manca

- **La prova sui prezzi dall'8 dicembre 2025 a oggi.** Le regole congelate di V2, V3 e V4 non ci sono mai passate. Si può fare una volta sola, quindi serve una decisione esplicita.
- **Storico delle liquidazioni.** Le fonti gratuite conservano da pochi giorni a pochi mesi: per averlo bisogna registrarle ogni giorno da adesso.
- **Dati degli exchange nel backtest pubblico** (funding, open interest, conti long e short, candele orarie): fermi finché i diritti di ripubblicazione non sono verificati.
- **Flussi degli ETF:** esistono da gennaio 2024, troppo pochi per una prova seria.
- **Data di confine mobile in tre script vecchi** (`explore_correlations.py`, `study_moving_averages.py`, `study_dominance_expectations.py`): si fermano a «oggi meno 12 mesi», quindi rieseguiti adesso leggerebbero prezzi successivi al 7 dicembre 2025. Va fissata prima di usarli di nuovo.
- **Chiave gratuita di Explore21:** dal 1° gennaio 2027 serve per lo storico completo.

## 9. File

- [`risultati/`](risultati/): tutti i numeri di questa pagina. `dopo_*.csv` contiene i controlli aggiunti dopo.
- Codice: [`scripts/v4/`](../../scripts/v4/). Per rieseguire: `python scripts/v2/esperimenti.py` per scaricare i prezzi, poi `python scripts/v4/esegui.py`.
- Data: Explore21 (https://charts.explore21.com), CC BY 4.0, https://charts.explore21.com/bitcoin-price
- Sentiment: Alternative.me, Crypto Fear & Greed Index, https://alternative.me/crypto/fear-and-greed-index/
