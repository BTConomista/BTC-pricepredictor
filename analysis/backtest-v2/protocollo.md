# Backtest V2: protocollo

Scritto e committato **prima** di eseguire gli esperimenti sui dati reali. Incarico: [`backtest v2.md`](../../backtest%20v2.md). Dopo i risultati, target, candidati, soglie e famiglie di test non cambiano. Se cambiano, serve una nuova versione.

## Natura dei risultati

- **Storico esplorativo**: esperimenti 1, 2, 4 e parte storica del 5, fino al 07/12/2025. Non sono una conferma indipendente. Lo stesso periodo era già stato studiato in V1: sapevamo già che HAR batteva la media storica sulla volatilità a 7 giorni e che le regole di direzione non superavano i controlli.
- **Prospettico**: solo le previsioni emesse dopo il congelamento della specifica, in [`prospettico/`](prospettico/).
- **Sintetico**: i test in `tests/test_v2.py`. Non dicono nulla sul mercato.

## Dati

- Una sola serie: BTC/USD giornaliero OHLC, Bitstamp via Explore21, CC BY 4.0. Diritti, vintage, cutoff e SHA-256 in [`fonti.json`](fonti.json). Il caricatore rifiuta qualunque altro file.
- L'esportazione arriva già troncata dalla fonte al 07/12/2025. Le righe dal cutoff V1 (08/12/2025) in poi non entrano negli esperimenti storici.
- Il registro del runner V1 resta vuoto. V2 ha il suo registro e il suo caricatore, con le stesse regole di blocco.
- Decisione alla chiusura UTC del giorno t, con i soli prezzi fino a t. Un esito a h giorni è noto a t+h.
- Addestramento dal 01/01/2014. Valutazione dal **01/01/2017**, uguale per tutti. Le medie e la Power Law usano i prezzi dal 18/08/2011.
- Sottoperiodi: 2017-19, 2020-22, 2023-25.

## Regole statistiche comuni

- Differenza di perdita = benchmark − modello. Positiva: il modello è migliore.
- Bootstrap stazionario, 10.000 repliche, seme 20261223, stessi blocchi per tutti i modelli di un confronto. Lunghezza media: il maggiore tra 14 giorni e due orizzonti. Sensibilità: 7, 14, 30, 60 e 90 giorni, mai sotto l'orizzonte.
- Correzione di Holm dentro ogni famiglia dichiarata. Test SPA di Hansen come controllo aggiuntivo negli esperimenti 1 e 2A.
- **Promosso** solo se tutte queste condizioni valgono:
  - p di Holm sotto 0,05 (una coda);
  - differenza positiva in tutti e tre i sottoperiodi;
  - differenza positiva in almeno il 90% delle partenze con finestre non sovrapposte;
  - le condizioni aggiuntive del singolo esperimento.
- Chi non è promosso resta nel rapporto. Se nessuno batte il benchmark, si tiene il benchmark.

## 1. Volatilità

- **Target:** V(t,h) = (365/h) × somma dei quadrati dei rendimenti logaritmici close-to-close da t+1 a t+h. h = 1, 7, 30.
- **Benchmark:** PERS, varianza degli ultimi h giorni; PERS30, varianza degli ultimi 30 giorni; MEDIA, media dei target maturati.
- PERS30 è un'aggiunta. A 1 giorno la persistenza pura è il quadrato di un solo rendimento: quando è quasi zero la QLIKE esplode e qualunque modello la batte. Per essere promosso un modello deve battere **entrambe**.
- **Candidati:**
  - EWMA con λ = 0,94;
  - HAR: regressione del log della varianza su log delle varianze a 1, 7 e 30 giorni, riportata alla media con il rapporto medio V/previsione dell'addestramento;
  - GARCH(1,1): quasi-verosimiglianza gaussiana, varianza di lungo periodo fissata alla media campionaria, α da 0,01 a 0,30, α+β da 0,80 a 0,999 su griglia fissa.
- HAR e GARCH: finestra crescente, ristima ogni 30 giorni, minimo 365 giorni.
- Pavimento uguale per tutti: volatilità annua dell'1%.
- **Perdita principale:** QLIKE. Riportati anche MAE e RMSE sulla volatilità, MSE della log-volatilità, R² contro le due persistenze e contro la media.
- **Famiglia:** 3 candidati × 3 orizzonti × 2 benchmark. A 30 giorni i due benchmark coincidono: 15 test.
- **Esperimento separato:** HAR con la convenzione V1 (target da t+2 a t+8), senza confronto con gli altri.

## 2A. Prezzo terminale

- Quantili 5, 25, 50, 75, 95% del prezzo a 1, 7 e 30 giorni. Il centro è il prezzo di oggi.
- **Benchmark EMP:** quantili dei rendimenti passati a h giorni già maturati, meno la loro mediana.
- **Candidati:** EMP_DERIVA (stessi quantili senza togliere la mediana); PERS30, EWMA, HAR, GARCH (residui divisi per la volatilità prevista allora, moltiplicati per quella di oggi). Minimo 365 residui maturati.
- **Diagnostico, fuori dai test:** EWMA con code gaussiane, per misurare il costo dell'ipotesi di normalità.
- **Perdita principale:** pinball media sui cinque quantili, in % del prezzo iniziale. Riportati interval score, copertura e ampiezza al 50 e 90%.
- **Famiglia:** 5 × 3 = 15 test. Condizione aggiuntiva: copertura entro 5 punti dal nominale, sia al 50 sia al 90%.

## 2B. Barriere

- Distanze (sopra, sotto) in deviazioni standard EWMA dell'orizzonte: (1,1), (1,2), (2,1). h = 1, 7, 30.
- Stati: superiore prima, inferiore prima, nessuna, **ordine ambiguo** (entrambe nella stessa candela giornaliera). Le ambigue si contano e si escludono. Come sensibilità si assegnano tutte sopra o tutte sotto.
- Finestra incompleta = censurata, qualunque sia l'esito.
- **Benchmark FREQ:** frequenze storiche maturate della stessa configurazione.
- **Candidati:** RW, moto browniano senza deriva in forma chiusa; TREND, frequenze condizionate a prezzo sopra o sotto SMA200, con 50 osservazioni fittizie verso FREQ.
- **Perdita:** Brier a tre classi. Valutazione principale su una finestra ogni h giorni, senza sovrapposizioni; le altre partenze sono la sensibilità.
- **Famiglia:** 2 × 9 = 18 test. Potenza bassa a 30 giorni: poco più di 100 finestre.
- **Supporti e resistenze:** barriere sulla resistenza e sul supporto swing più vicini (N = 5, 90 giorni) tra 0,25 e 3 deviazioni standard. Si confronta la frequenza del tocco con quella storica di barriere qualsiasi alle **stesse distanze**. Se il livello respinge, il tocco è più raro dell'atteso. Due code, h = 7 e 30: 4 test.

## 3. Macro

- **Non eseguito sui dati reali.** Mancano consenso storico e prezzo al minuto con diritti verificati.
- Pronti e provati su dati inventati: archivio in sola aggiunta delle aspettative, sorprese sulla prima pubblicazione, scala sui soli eventi precedenti (minimo 8), event study −5/+30/+60 minuti, previsione a 24 ore dal primo prezzo dopo l'uscita.
- Un'aspettativa catturata dopo l'uscita viene rifiutata. Se l'ora di uscita non è verificata, vale solo se catturata prima della fine del periodo misurato.

## 4. Modelli BTC esistenti

- **Previsioni di prezzo:** Power Law, Stock-to-Flow, Rainbow HPR, Cycle Repeat. Formule di `models/run.py`, ristimate a ogni data con le sole chiusure note.
  - Rainbow esiste dal terzo halving noto (11/05/2020): copertura parziale.
  - S2F: l'offerta viene dal calendario del protocollo (halving già avvenuti, poi 144 blocchi al giorno), perché la serie on-chain non ha vintage storici. È una **variante** del modello giornaliero.
- **Benchmark:** prezzo invariato. Perdita principale: errore quadratico sul log del prezzo. Riportati MAE, RMSE, R² fuori campione, hit rate contro «sempre su» e contro il segno del rendimento passato.
- **Famiglia:** 4 × 3 = 12 test.
- **Riferimenti di valutazione:** SMA200/Mayer con lo schema del punto 5. Realized Price/MVRV e Mining Difficulty: **solo prospettici**, nessun vintage prima del 18/11/2026.
- Fotografie già archiviate in `models/snapshots/`: punteggio descrittivo, senza test. Sono pochi giorni.

## 5. Blocchi informativi

- **Base di solo prezzo:** rendimento: rendimenti a 1, 7, 30, 90 giorni, volatilità a 30 giorni e rapporto 7/30; volatilità: le tre variabili HAR; coda: volatilità a 7 e 30 giorni.
- **Blocchi:** Mayer; distanza dalla Power Law; livelli tecnici (distanza da supporto e resistenza, tocchi, distanza dal massimo); tutti e tre.
- **Target:** rendimento a h giorni, log-volatilità, evento di coda (rendimento sotto il decimo percentile dei rendimenti già maturati).
- Ridge e logistica walk-forward: ristima ogni 30 giorni, minimo 3 anni, scala e penalità stimate solo sul passato, vuoto di h+1 giorni. Logistica con penalità fissa 10.
- **Perdite:** errore quadratico; Brier per la coda. Stesse date per base e blocchi.
- **Famiglia A:** 4 blocchi × 3 target × 3 orizzonti = 36 test contro la base. **Famiglia B:** 5 modelli di rendimento × 3 = 15 test contro il prezzo invariato.
- Macro, altri asset, derivati, on-chain, sentiment: **non eseguiti**, nessun input verificato.

## Prospettico

- Parametri stimati una volta sul campione fino al 07/12/2025 e congelati in `specifica_v2.0.json`. Si congelano **tutti** i modelli degli esperimenti 1 e 2, promossi o no.
- All'emissione si scaricano solo le ultime 230 chiusure, per lo stato dei modelli. Nessuna ristima, nessun punteggio sui mesi dopo il cutoff.
- Un file per giorno, creato in modo esclusivo. Rifiutato se l'esito è già osservabile. Esiti in file separati.
- Prima lettura non prima di 90 giorni di emissioni, conferma non prima di 12 mesi. Stesse regole di promozione, senza sottoperiodi.

## Comandi

```sh
python scripts/v2/esperimenti.py prova
python -m pytest -q tests/test_v2.py
python scripts/v2/esperimenti.py prepara --dati /percorso/dati
python scripts/v2/esperimenti.py tutto --dati /percorso/dati --out /percorso/nuovo
python scripts/v2/esperimenti.py volatilita --dati /percorso/dati --out /percorso/nuovo   # o intervalli, barriere, modelli, blocchi
```
