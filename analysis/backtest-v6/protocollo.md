# Backtest V6: quale livello arriva prima? Tutti i dati, tutta l'analisi tecnica, tutte le combinazioni

Scritto e pubblicato **prima** di eseguire la ricerca. Nasce da tre richieste: provare tutte le combinazioni possibili con tutti i dati del repository, aggiungere l'analisi tecnica, e capire se sentiment, politica, aspettative e il resto rendono più precisa la probabilità che Bitcoin arrivi prima a un livello o a un altro.

## Che cosa si sapeva già

- **V1** ha provato le regole tecniche classiche (medie, MACD, Supertrend, Ichimoku, RSI, livelli, Fibonacci): nessuna affidabile. Mai provati: pattern armonici, figure classiche, divergenze, quasi tutte le candele, volume profile, trendline, confluenze.
- **V5** ha provato singoli, coppie e terne di 43 indicatori: niente supera la correzione per il numero di prove. Il risultato più vicino è ciclo + dollaro.
- Prezzi e risultati fino al 07/12/2025 sono già stati studiati più volte: anche questa ricerca è **esplorativa**. Nessun prezzo successivo entra nelle stime.
- **Fonti.** Il 25/12/2026 il proprietario del repository ha chiesto di usare anche Yahoo, FRED e gli exchange, prima esclusi dai backtest pubblicati. Le condizioni di queste fonti non concedono la ripubblicazione dei dati.

## Che cosa si prova a prevedere

1. **Quale livello arriva prima**, la domanda principale. Distanze dalla chiusura del 24/12/2026 (49.186,63 $), fissate prima dei risultati:
   - 45.000 o 55.000 $: −8,51% o +11,82%;
   - 40.000 o 55.000 $: −18,68% o +11,82%;
   - 45.000 o 60.000 $: −8,51% o +21,98%;
   - 40.000 o 60.000 $: −18,68% o +21,98%.
   - Tempo massimo 90 giorni; se non arriva nessuno dei due conta il più vicino alla fine. Tutti e due nello stesso giorno: quello più vicino all'apertura.
2. **Direzione** a 7, 14, 30, 60 e 90 giorni.
3. **Tocco**: l'errore della probabilità ufficiale di V4 di toccare ±10% e ±20% entro 7, 30 e 90 giorni si può prevedere?

## Con che cosa

Circa 1.350 indicatori, tutti già noti alla chiusura del giorno. Impronte dei file in [`fonti.json`](fonti.json).

- **Analisi tecnica (circa 450):** tutte le funzioni di TA-Lib sulle candele giornaliere, le principali anche a 4 ore e settimanali; medie e un giudizio complessivo su quindici regole classiche; le 61 candele; incroci e rotture; doppi e tripli massimi e minimi, testa e spalle, triangoli, cunei, rettangoli, bandiere; pattern armonici (Gartley, Bat, Butterfly, Crab, Deep Crab, Shark, Cypher, AB=CD); divergenze regolari e nascoste di RSI, MACD e OBV; supporti e resistenze, Fibonacci, trendline, VWAP ancorati, volume profile, numeri tondi, confluenze. Un'inversione si conosce solo quando il prezzo la conferma. Fuori perché troppo soggettive: onde di Elliott e Wyckoff.
- **Altri mercati (circa 420):** 16 serie di borsa USA, 20 borse mondiali, 21 singole azioni, 16 materie prime, 17 cambi, obbligazioni, tassi e curve di USA, euro e Giappone, correlazioni di Bitcoin con gli altri mercati.
- **Aspettative (circa 100):** inflazione attesa dal mercato e dai sondaggi (NY Fed, Michigan, Cleveland Fed), tagli e rialzi attesi della Fed, probabilità di recessione, VIX, MOVE, SKEW e simili.
- **Politica e notizie (circa 50):** indici di incertezza della politica economica (USA giornaliero, Europa, mondo), rischio geopolitico, attenzione su Wikipedia a recessione, inflazione e Fed, fallimenti bancari, posizione nel mandato presidenziale USA.
- **Posizioni long/short (circa 120):** 25 mercati CFTC, funding, open interest e conti long/short di Binance.
- **Economia e liquidità (circa 85):** M2, inflazione, occupazione, PIL, produzione, vendite e sussidi con le cifre pubblicate allora (ALFRED); bilancio della Fed, reverse repo, conto del Tesoro, M2 dell'euro, stablecoin, condizioni finanziarie.
- **Il resto:** sentiment (Alternative.me, Crypto Fear & Greed Index), ciclo dell'halving, modelli di prezzo (Power Law, Rainbow, Stock-to-Flow, difficoltà, Metcalfe), on-chain, dominance, altre cripto, stagione, FOMC.
- **Controllo:** macchie solari, fasi lunari e temperatura del Texas. Se funzionano loro, il metodo è rotto.

Ogni serie diventa pochi numeri: livello dove ha senso, variazione a 28 e 91 giorni, distanza dalla media dell'ultimo anno. Regole uguali per tutte le serie dello stesso tipo. Serie riviste senza versioni dell'epoca: entrano nella ricerca ma non possono essere promosse. Serie ricostruite col senno di poi e Blockchain.com (in quarantena): fuori.

## Tre arene

- **Dal 2014, dal 2017, dal 2021**, sempre fino al 07/12/2025. Un indicatore entra in un'arena se c'è per almeno il 70% del tempo.
- Storia da cui si impara: dal 2012. Tocco: solo dal 2017 e dal 2021, perché la probabilità ufficiale comincia nel 2016.
- In tutto 51 celle (12 gare, 15 direzioni, 24 tocchi).

## Cinque ricerche

1. **Tutte le combinazioni.** Tutti i singoli e tutte le coppie (via i doppioni: correlazione oltre 0,95), tutte le terne (oltre 0,70), tutte le quaterne (oltre 0,40) nelle cinque celle principali: 45k o 55k nelle tre arene, direzione a 30 e 90 giorni dal 2017. I doppioni si tolgono guardando solo gli indicatori, mai l'esito. Circa 3 miliardi di prove.
   - Regressione regolarizzata, ristimata ogni 91 giorni sui soli esiti già noti. Si parte dalla frequenza passata dell'esito: un indicatore vale solo se toglie errore (Brier) a quella.
   - Il motore è in C ([`motore.c`](../../scripts/v6/motore.c)); i test lo confrontano con lo stesso calcolo scritto in modo semplice.
2. **Le migliori scelte solo sul passato.** A ogni ristima si fa la media delle 25 combinazioni che fino ad allora avevano tolto più errore. È quanto si sarebbe ottenuto davvero.
3. **Modelli che guardano tutto insieme**, e un blocco alla volta: regressione su tutti gli indicatori; processo gaussiano, che pesa di più i giorni passati più simili a oggi; media dei 15 episodi più simili, distanti almeno 30 giorni. In più la sola frequenza degli ultimi 2 e 4 anni, e nelle celle principali alberi decisionali in serie (gradient boosting, solo descrittivi: 40 mercati).
4. **Regole «A e B (e C)»**: ogni indicatore nel terzo basso o alto della propria storia passata, ogni segnale tecnico acceso. Le 25 migliori fino al 2020 si seguono dopo il 2021 (per l'arena dal 2021: prima e dopo il 2023).
5. **Che cosa succede dopo ogni segnale tecnico**, contro la frequenza di base.

## Il confronto con il caso

- **207 mercati finti:** i rendimenti veri rimescolati a blocchi di circa 30 giorni dentro ogni tratto (2012-13, 2014-16, 2017-20, 2021-25), con la stessa salita complessiva. Gli indicatori restano quelli veri: qualunque accordo è un caso. L'intera ricerca si ripete su tutti.
- **Una correzione sola per ricerca:** ogni prova si misura in unità della propria dispersione tra i mercati (z). Il p corretto è la quota di mercati in cui la migliore di tutte le prove, in qualunque cella, arriva almeno così lontano. Vero e finti sono trattati allo stesso modo.
- **Taratura:** la procedura gira su 40 mercati senza direzione trattati come veri, con gli indicatori di prezzo ricalcolati. Si pubblica quante volte grida al risultato.
- **Più prove, più fortuna:** provare più combinazioni alza anche l'asticella. Dati nuovi e periodi nuovi aiutano davvero; altre combinazioni sugli stessi giorni, da sole, no.

## Quando qualcosa è promosso

- p corretto sotto **0,01**: le ricerche sono cinque, così l'errore complessivo resta al 5%;
- meglio della frequenza passata in ogni sottoperiodo (2014-16, 2017-20, 2021-22, 2023-25);
- almeno 30 finestre indipendenti (una gara occupa in media 30 giorni);
- solo dati con il valore di allora. I modelli che guardano tutto si provano anche così («solo dati di allora»); le scelte sul passato mescolano le due cose: se superassero la soglia si rifarebbero con i soli dati di allora prima di promuoverle.
- Se qualcosa è promosso diventa una specifica congelata nuova. Quelle esistenti non cambiano.

## Dopo

- Si riporta tutto, anche i fallimenti: quanto spesso ha ragione un modello quando dice 50-55%, 55-60% e così via.
- Lettura di oggi con pesi stimati solo fino al 07/12/2025 e i giorni passati più simili a oggi, con quello che è successo dopo. Descrittiva.
- Aggiunte successive saranno etichettate. Ricerca, non un consiglio di investimento.
