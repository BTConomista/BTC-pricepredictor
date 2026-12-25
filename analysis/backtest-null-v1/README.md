# NULL-PILOT-v1: ricerca di falsi segnali, prima taratura coerente

**Ricerca su mercati sintetici, non Bitcoin. Nessun modello promosso.** Protocollo fissato prima dei risultati ([protocollo](protocollo.md), SHA256 92eede8e7eb62d1968fdc55026aecdb58ec542106fa1f8c67b91918a46159343). Il runner touch-v1.0, le previsioni emesse, RACE4, e le raccolte dati rimangono invariati.

## Risultato: perché conta correggere per tutte le prove

Abbiamo generato 299 mercati finti indipendenti, con volatilità raggruppata in regimi persistenti e innovazioni di rendimento simmetriche. In ciascuno, 225 combinazioni complete, identica procedura walk-forward con etichette già mature, stessi campioni, limitazione delle probabilità e baseline. I 199 mondi di calibrazione costruiscono la distribuzione del miglior risultato dovuto al caso. I 100 pseudo-reali successivi sono indipendenti e servono a verificare il tasso di falsi allarmi. Le caratteristiche endogene (rendimenti, volatilità, distanza dal massimo) sono ricalcolate in ciascun mercato, mentre gli indicatori esterni sono processi autocorrelati indipendenti. Nessuna serie reale, nessun holdout letto.

| Famiglia | Celle | Falsi positivi nominali 5%, senza correzione | Falsi positivi con massimo familiare | IC Wilson 95% condizionato |
|---|---:|---:|---:|---:|
| Direzione | 165 | 38/100 | 6/100 | 2,8–12,5% |
| Tocco, incremento dei dati esterni | 60 | 67/100 | 4/100 | 1,6–9,8% |
| Ricerca congiunta | 225 | **79/100** | **5/100** | 2,2–11,2% |

Il conteggio non corretto indica quanti mondi hanno almeno una cella nominalmente significativa a 5%. Correggendo sull'intera ricerca limitata, il numero scende da 79 a 5 su 100 mondi. A soglia nominale 1%, i conteggi non corretti/corretti sono rispettivamente direzione 9/0, tocco 23/1, congiunti 29/0 su 100 mondi. Zero falsi allarmi osservati non dimostra probabilità zero: l'IC Wilson condizionato arriva a circa 3,7% con 0/100. Nessun risultato è stato selezionato o calibrato dopo avere visto i 100 pseudo-reali.

Il risultato è coerente con una riduzione dei falsi segnali nella procedura **simulata**. Non certifica un tasso vero esattamente al 5%: gli intervalli sono ampi e condizionati ai 199 mondi che hanno determinato la soglia. Le 67.275 valutazioni di celle (299 × 225) non sono osservazioni indipendenti. L'unità dell'esperimento è il mondo intero, con 769 origini di valutazione per cella e finestre temporali sovrapposte.

## Cruciale: due ipotesi nulle diverse
- Direzione: nel generatore simmetrico non c'è segnale sulla direzione condizionale; il riferimento è p0=0,5. Resta volatilità prevedibile.
- Tocco: la volatilità e il prezzo possono essere informativi. Il test riguarda soltanto l'**incremento di informazione esterna**, con quattro processi generati indipendentemente dal prezzo, rispetto a una baseline che usa le sei caratteristiche endogene. Non si presume che tutte le probabilità di tocco siano 0,5 o costanti; si confronta Brier della stessa baseline con candidati che aggiungono uno/due processi esterni. 

Questo evita una distorsione del precedente null che teneva indicatori derivati dal mercato reale fissi mentre cambiava i rendimenti. Ogni mondo ha i propri indicatori endogeni e il proprio fit; refit e ricerca identici. Non stiamo dimostrando che le caratteristiche di prezzo non abbiano alcun potere predittivo nel mercato reale. Il generatore è semplice, non convalida i prezzi effettivi, non comprende tutte le proprietà del mercato e neppure tutte le famiglie di V5/V6. 

## Riproduzione

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python scripts/v6/null_pilot.py --protocol analysis/backtest-null-v1/protocollo.md --output /esterno/null-pilot-results.json
    python -m pytest -q tests/test_null_pilot.py

[Codice](../../scripts/v6/null_pilot.py), [risultati](results.json) (massimi, p-value corretti, minimo p marginale per pseudo-reale, seme e hash). 8 nuovi test sintetici: riproducibilità e coerenza OHLC, caratteristiche causali ricalcolate, gap/target, fit batched vs scalare, maturità etichette, massimi e parità, griglia completa e rifiuto dati incompleti. Suite combinata dei riferimenti corretti, touch/RACE4/copertura: 44 test passati, rete bloccata. Ripetuta integralmente l'esecuzione di tutti i 299 mondi: output identico per tutte le statistiche e gli array, escluso il timestamp di esecuzione. 

## Limite e prossima operazione
Non è la taratura della ricerca V6 da oltre 3 miliardi di combinazioni. Per riattivarla serve applicare l'intera identica procedura a tutte le famiglie effettivamente cercate, ricalcolare tutti gli indicatori endogeni per ogni mondo e preservare la dipendenza di ciascun gruppo esogeno; benchmark specifici per rischio e direzione, registri diritti/vintage, supporto dei campioni, matched scoring e calibrazione fuori campione. Non possiamo promuovere indicatori sulla base di questa simulazione né ricalcolare risultati storici su dati non ammessi.
