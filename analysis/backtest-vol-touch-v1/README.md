# Volatilità recente e probabilità di tocco BTC/USD — pilot 1

**Verdetto: nessuna promozione.** Il modello operativo `touch-v1.0` rimane invariato. Si tratta di ricerca sullo storico ricostruito, non di una conferma indipendente su previsioni emesse realmente.

## Domanda

Sapere che nell'ultimo mese il prezzo si è mosso molto (anche durante la giornata) aiuta a stimare la probabilità futura di attraversare un livello rispetto alla semplice frequenza storica? Il confronto riguarda i tocchi, non la direzione o la chiusura del prezzo. Non aggiunge informazioni macroeconomiche.

Il [protocollo](protocol.json) è stato fissato prima del calcolo: nessuna ricerca su parametri, periodi o livelli. Quattro metodi:

- FREQ: frequenza empirica dei massimi/minimi futuri, con smoothing di Jeffreys, baseline congelata.
- VOL30: distribuzione delle escursioni logaritmiche normalizzate per la volatilità quadratica dei rendimenti degli ultimi 30 giorni (modello già candidato nel pilot iniziale).
- EWMA30: stessa normalizzazione, ma i rendimenti quadratici degli ultimi 30 giorni sono pesati con decadimento 0,94, normalizzato; i più recenti pesano di più. Non è un EWMA infinito né un parametro stimato.
- RANGE30: volatilità di Parkinson ricavata dagli ultimi 30 massimi e minimi giornalieri, invece che dalle sole chiusure. Non è un modello HAR/GARCH.

Ogni stima divide le escursioni passate per la rispettiva scala al momento d'origine e confronta la soglia d'interesse divisa per la scala corrente, senza usare candele future. Stesso floor della baseline, stessa griglia relativa ±0,5/1/2/5/10/15/20/30/40/50%, stessi orizzonti 1/3/7/14/30/60/90 giorni. L'evento conserva il gap di un giorno UTC e l'intera finestra futura. Anche qui i tocchi sopra e sotto possono entrambi verificarsi.

## Verifica temporale e dati

Solo l'export BTC/USD giornaliero Explore21 fisicamente limitato al 7 dicembre 2025, cinque colonne OHLC, con hash e manifest già approvati in `analysis/live-touch/`. Nessun dato successivo o holdout letto per selezione; nessun export originale pubblicato. Fonte Explore21, CC BY 4.0, ricerca derivata non commerciale, vintage storico ricostruito; la licenza commerciale upstream non è verificata.

2.442 origini walk-forward, dal 1 gennaio 2019 al 7 settembre 2025. Ogni train considera solo esiti completamente maturati per il massimo orizzonte (purge 91 giorni); stessa origine, soglia e outcome per tutti i metodi. Le metriche FREQ e VOL30 coincidono per tutte le celle con quelle della specifica congelata, tolleranza assoluta 1e-12. I conteggi di finestre disgiunte (non necessariamente statisticamente indipendenti) sono 1.221/611/306/163/79/41/27. Nessuna assunzione di successo su target assoluti in USD al di fuori della griglia validata.

## Risultati

Media Brier sulle 112 celle supportate dalla baseline, usando finestre disgiunte (minore è meglio):

| Metodo | Brier | Riduzione relativa | Log loss | Massimo peggioramento Brier in una cella |
|---|---:|---:|---:|---:|
| FREQ | 0,147192 | — | 0,455126 | — |
| VOL30 | 0,146151 | 0,71% | 0,450615 | 0,024980 |
| EWMA30 | 0,146112 | 0,73% | 0,450701 | 0,024634 |
| RANGE30 | 0,145140 | 1,39% | 0,447713 | 0,026154 |

Tutti mantengono il supporto delle 112 celle, ma nessuno supera la soglia predefinita del 2% di miglioramento e nessuno rispetta il limite di peggioramento di 0,01 in ogni cella supportata. Inoltre, l'incertezza congiunta è ampia: sulle differenze Brier giornaliere appaiate, 1.999 bootstrap circolari a blocchi di 180 giorni, massimo errore assoluto centrato nella famiglia 3 metodi × 8 aggregati, raggio comune 0,005905. Per RANGE30 il miglioramento medio giornaliero su tutte le 140 celle è 0,002704, intervallo simultaneo descrittivo [−0,003201; 0,008609]. Gli intervalli di tutti i metodi a tutti gli orizzonti comprendono zero. È una sensibilità alle dipendenze temporali, non un test definitivo: i regimi non sono stazionari e il periodo di sviluppo è già stato usato per altri studi.

RANGE30 è il candidato che riduce maggiormente il Brier medio, ma aumenta l'errore in alcune celle. Non selezionare ora i singoli orizzonti vincenti o cambiare i parametri dopo aver visto i risultati. La routine quotidiana continuerà a pubblicare solo la baseline FREQ congelata. Eventuali nuovi modelli richiederanno variante, criteri, disponibilità e confronto prospettico distinti.

## Riproduzione

- [Protocollo fissato](protocol.json), [risultato sintetico](results.json), [tutte le celle e metriche](cells.csv.gz), CSV compresso senza timestamp; decomprimere con `gzip -dc cells.csv.gz`.
- Codice `scripts/vol_touch_pilot.py` e test `tests/test_vol_touch_pilot.py`.
- Eseguire offline: `python scripts/vol_touch_pilot.py --history <export esatto approvato> --manifest analysis/live-touch/training-manifest.json --spec analysis/live-touch/spec-v1.0.json --protocol analysis/backtest-vol-touch-v1/protocol.json --out <nuova directory>`. L'input deve avere l'hash del protocollo, non un download completo. Python 3.12, NumPy 2.3.5.
- 15 test sintetici: 7 nuovi e 8 del runner congelato; controllo di causalità, pesi/scala, supporto, bootstrap, formato JSON. Replay esatto di JSON e CSV; gzip verificato decomprimendo.
- Nessun modello o snapshot live modificato. Nessuna raccomandazione di investimento.
