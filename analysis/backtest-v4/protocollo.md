# Backtest V4: probabilità di toccare un livello, eventi noti, valore economico

Scritto e pubblicato **prima** di eseguire gli esperimenti. Nasce da una domanda: quanto è probabile che il prezzo tocchi di nuovo 45.000 $? V2 e V3 non sapevano rispondere per un livello scelto liberamente.

## Dati

- **Prezzo:** la stessa esportazione di V2 e V3 (BTC/USD giornaliero, Explore21, CC BY 4.0), fino al 07/12/2025. Le righe successive non entrano nella verifica né nelle stime.
- **Eventi:** riunioni FOMC (Federal Reserve, pubblico dominio) e calendario calcolato (scadenze opzioni Deribit e futures CME, fine mese, chiusure della borsa USA). Sono date note in anticipo. Impronte in [`fonti.json`](fonti.json).
- **Che cosa si sapeva già:** V1, V2 e V3 hanno studiato lo stesso periodo. La chiusura del 24/12/2026 (49.187 $) è nota; nessuna regola è scelta su dati del 2026.
- **Valutazione:** dal 01/01/2017, stime solo su esiti già maturi, dal 2014.

## A. Probabilità di toccare un livello

- **Evento:** il minimo (o il massimo) di una delle h candele dopo la chiusura di partenza raggiunge il livello.
- **Livelli:** 2, 5, 10, 15, 20 e 30% sotto e sopra. **Orizzonti:** 1, 3, 7, 14, 30, 60, 90, 180, 365 giorni.
- **Metodi:**
  - FREQ, benchmark: quante volte è successo in passato, a parità di distanza percentuale;
  - EWMA e GARCH: lo stesso conteggio, ma con distanza misurata in unità della volatilità prevista;
  - BROWN: formula del moto browniano senza deriva con volatilità EWMA;
  - MEDIA: media di FREQ, EWMA e GARCH.
- **Punteggio:** Brier medio sui 12 livelli. Bootstrap stazionario, 10.000 repliche, blocco max(14, 2h). Holm su 28 confronti (4 metodi, 7 orizzonti fino a 90 giorni). A 180 e 365 giorni solo descrizione.
- **Metodo ufficiale per orizzonte:** tra i promossi con la regola di V2 (p di Holm < 0,05, meglio in ogni sottoperiodo, meglio in almeno il 90% delle partenze non sovrapposte) quello con Brier più basso. Se nessuno è promosso, FREQ.
- **Affidabile** se lo scarto medio tra probabilità dichiarata e frequenza reale è al massimo 5 punti in tutto il periodo e 10 in ogni sottoperiodo.
- La risposta a una domanda concreta riporta sempre anche il minimo e il massimo tra i metodi.

## B. Giorni di eventi noti

- **Domanda:** nei giorni di FOMC, scadenza opzioni, scadenza futures, fine mese e borsa USA chiusa, il prezzo si muove più o meno del previsto? Va in una direzione?
- **Misura:** quadrato del rendimento diviso la varianza GARCH prevista il giorno prima; quota di giorni in rialzo.
- **Confronto:** altri giorni della stessa settimana (lunedì con lunedì) e dello stesso triennio, 10.000 rimescolamenti, due code. Holm su 10 prove. Promosso se p < 0,05 e stesso segno in ogni triennio.

## C. Valore economico delle regole di V3

- **Regole:** investito quando la fase del ciclo dice «su» (90 e 180 giorni); investito nei 14 giorni dopo un segnale di forza. Altrimenti in contanti, a rendimento zero.
- **Costo:** 0,10% a ogni entrata o uscita; sensibilità a 0,30%.
- **Confronto:** comprare e tenere; e la stessa sequenza di posizioni spostata nel tempo a caso (tutti gli spostamenti circolari di almeno 30 giorni), che ha la stessa esposizione e gli stessi costi. p = quota di spostamenti con Sharpe almeno uguale, Holm su 3.
- Le regole sono state trovate su questi stessi anni: il risultato è ottimista per costruzione.

## D. Tornare su un livello già toccato

- **Domanda:** il 45.000 è stato toccato in nove dei 21 giorni prima del 25/12/2026. Un livello visitato di recente si tocca più spesso di uno qualsiasi alla stessa distanza?
- **Caso:** livelli 5, 10, 15 e 20% sotto il prezzo; «visitato» se il minimo degli ultimi 30 giorni lo ha raggiunto. Orizzonti 7, 14, 30, 60, 90 giorni.
- **Misura:** (tocco avvenuto − probabilità del metodo ufficiale di A) nei casi visitati, meno la stessa cosa negli altri. Così distanza e volatilità sono già tolte. Bootstrap come in A, due code, Holm su 20. Promosso se p < 0,05 e stesso segno in ogni triennio.
- **Crolli simili, solo descrizione:** primo giorno con il minimo almeno il 25% sotto la chiusura più alta dei 7 giorni prima; minimo del crollo = il più basso dei 14 giorni dopo; si parte 19 giorni dopo quel minimo, come oggi. Un nuovo episodio solo dopo 60 giorni. Si elencano tutti, dal 2011.

## E. Quattro ingredienti: zone di prezzo, sentiment, cicli, posizioni

Analisi **esplorativa**, chiesta dal proprietario del repo il 25/12/2026. Resta separata dal backtest corretto perché una fonte non ha vintage verificato.

- **Zone:** posizione nel range a 90 giorni; distanza dal minimo e dal massimo a 90 giorni; affollamento, cioè la quota delle ultime 200 chiusure entro il 5% dal prezzo.
- **Sentiment:** Crypto Fear & Greed Index e sua variazione a 30 giorni. Fonte: Alternative.me, uso consentito con attribuzione. Lo storico è quello che la fonte dà oggi: non si può provare che non sia stato corretto (archivio web non raggiungibile). Conta come noto un'ora dopo la fine del giorno successivo, regola del repo.
- **Cicli:** andamento dei cicli passati nella stessa fase dall'halving (regola di V3); ribasso dal massimo storico; giorni dal massimo storico.
- **Posizioni:** COT della CFTC sui futures Bitcoin del CME: posizione netta di fondi a leva e gestori, in rapporto all'open interest, e variazione a 28 giorni. Funding, liquidazioni e long/short degli exchange hanno diritti non verificati: si guardano solo in privato, niente nel repository.
- **E1, letture singole:** ogni variabile divisa in terzi con soglie calcolate sul solo passato (almeno 365 giorni). Differenza tra terzo alto e terzo basso in: quota di volte in rialzo; tocco di −10% meno la probabilità ufficiale di A. Orizzonti 7, 30, 90. Confronto con tutti gli spostamenti circolari di almeno 90 giorni, due code, Holm su 78.
- **E2, tutto insieme:** regressione logistica (stessa regolarizzazione di V3), riaddestrata ogni 91 giorni su esiti maturi, valutata dal 01/01/2021. Rialzo: quattro famiglie insieme e una alla volta, contro la frequenza storica. Tocco di −10%: quattro famiglie più la probabilità ufficiale, contro la sola probabilità ufficiale. Brier, bootstrap come in A, Holm su 18. Promosso con la regola di A, sui periodi 2021-22 e 2023-25.

## F. Volatilità da massimi e minimi (aggiunta)

Scritta il 25/12/2026, **dopo** i risultati di A-E e **prima** di eseguire questa prova. Nasce dal controllo su che cosa mancava: V2, V3 e V4 stimano la volatilità solo dalle chiusure. L'idea non è alla cieca: una prova privata su candele orarie, non pubblicabile, suggeriva che una misura più fine della volatilità aiuti.

- **Domanda:** la probabilità di toccare un livello migliora se la volatilità si legge da apertura, massimo, minimo e chiusura di giornata (varianza di Garman e Klass)?
- **Due scale, nessun'altra:**
  - ESCURSIONE: media esponenziale della varianza di Garman e Klass, con lo stesso peso 0,94 della EWMA;
  - HAR_ESC: regressione del logaritmo della varianza media dei prossimi h giorni su quella di 1, 7 e 30 giorni, ristimata ogni 91 giorni su esiti maturi, almeno 365.
- **Confronto:** contro il metodo ufficiale di A, a 1, 3, 7, 14, 30, 60 e 90 giorni. Stessi livelli, stessi giorni, stesso Brier, stesso bootstrap. Holm su 14. Promosso con la regola di A.
- **Se promossa:** la v4.0 resta com'è; la scala nuova può entrare solo in una specifica separata.

## Dopo

- Tutto viene riportato, anche i fallimenti. Aggiunte successive saranno etichettate.
- Il metodo ufficiale di A diventa una specifica congelata ed entra nel passo giornaliero.
- Ricerca, non un consiglio di investimento.
