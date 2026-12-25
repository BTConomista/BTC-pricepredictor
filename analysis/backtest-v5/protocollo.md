# Backtest V5: due o tre indicatori insieme, e ogni indicatore con altri mercati

Scritto e pubblicato **prima** di eseguire la ricerca. Nasce da una domanda: V4 ha provato zone di prezzo, sentiment, ciclo e posizioni una alla volta o tutte e quattro insieme. E a due o tre? E insieme ad altri dati, come Nasdaq, S&P 500 e oro?

## Che cosa si sapeva già

- **V3** ha provato tutte le regole con una, due o tre condizioni, ma solo su 141 condizioni tecniche, cicliche e macro: niente sentiment, zone affollate, azioni, oro, on-chain, attenzione.
- **V4 (E2):** dal 2021, il ciclo da solo a 90 giorni azzecca il 70% contro il 57% di «sempre su». Le altre famiglie e l'insieme delle quattro non battono «sempre su». Il ciclo non superava la correzione per il numero di prove.
- Prezzi, regole e risultati fino al 07/12/2025 sono già stati studiati tre volte: anche questa ricerca è **esplorativa**. Nessun dato successivo entra nelle stime.
- La fase del ciclo è un'idea nata guardando questi stessi anni: per lei il confronto con il caso è troppo generoso.

## Indicatori

43 in 15 famiglie, tutti già noti alla chiusura del giorno. Impronte in [`fonti.json`](fonti.json) e nei registri di V2, V3 e V4.

- **Le quattro famiglie di V4:**
  - zone di prezzo: posizione nel range a 90 giorni, distanza da minimo e massimo a 90 giorni, affollamento;
  - sentiment: Crypto Fear & Greed Index (fonte: Alternative.me) e variazione a 30 giorni;
  - ciclo: fase dall'halving, ribasso dal massimo storico, giorni dal massimo storico;
  - posizioni BTC: netto di fondi a leva e gestori sui futures CME (COT) e variazione a 28 giorni.
- **Altre undici:**
  - tendenza: momento a 30 e 90 giorni, distanza dalle medie a 50 e 200 giorni, volatilità a 30 giorni;
  - on-chain: MVRV e Puell multiple (Data: Explore21, CC BY 4.0);
  - attenzione: visite alla voce Bitcoin di Wikipedia in 10 lingue, 7 giorni su 90 e 30 su 365;
  - geopolitica: Geopolitical Risk Index (Caldara e Iacoviello, CC BY), livello e rispetto all'ultimo anno;
  - dollaro: indice del dollaro a 30 e 90 giorni, yen a 30;
  - tassi: decennale USA a 90 giorni, tasso reale e sua variazione, pendenza della curva;
  - liquidità della Fed: variazione a 28 e 91 giorni;
  - posizioni su **Nasdaq**, **S&P 500**, **oro** e **VIX**: netto degli speculatori (e dei gestori per i due indici) sui futures, dal COT della CFTC, livello e variazione a 28 giorni.
- **Prezzi di Nasdaq, S&P 500 e oro:** nel repository vengono da Yahoo, esclusa dai backtest pubblicati per i diritti d'uso. La stessa ricerca con quei prezzi si fa in privato: i risultati si danno al proprietario del repo e non si pubblicano qui.
- **Solo esplorativi** perché senza vintage: sentiment, on-chain, geopolitica.

## Due arene, cinque orizzonti

- **Dal 2017:** valutazione dal 01/01/2017 al 07/12/2025. Solo le famiglie con storia lunga: fuori sentiment, posizioni BTC e attenzione. 35 indicatori.
- **Dal 2021:** valutazione dal 01/01/2021. Tutti e 43.
- **Orizzonti:** 7, 14, 30, 60, 90 giorni.

## A. Combinazioni di indicatori

- **Quante:** tutti i singoli, tutte le coppie, tutte le terne. 13.287 per orizzonte dal 2021, 7.175 dal 2017: 102.310 in tutto.
- **Previsione:** regressione lineare con la regolarizzazione della logistica di V4 (se ne verifica l'accordo), ristimata ogni 91 giorni su esiti già maturi, storia dal 2012. Probabilità di rialzo fino al 50% = «giù», altrimenti «su».
- **Metro:** punti percentuali di azzeccate in più di «sempre su».

## B. Famiglie intere

- Tutti i 15 sottoinsiemi delle quattro famiglie di V4; ognuna con una o due delle altre undici; ogni coppia delle quattro con una delle undici. 345 insiemi per orizzonte dal 2021, stessa logica dal 2017.
- Stessa previsione e stesso metro di A.

## C. Scegliere le migliori solo sul passato

- Ogni 91 giorni si prendono le 25 combinazioni che fino a quel momento avevano guadagnato di più su «sempre su»; nel trimestre dopo si vota a maggioranza. Quattro gruppi: singoli, coppie, terne, famiglie.
- È la sola lettura che dice quanto si sarebbe ottenuto davvero, senza il senno di poi.

## D. Tocco di −10%

- Le stesse combinazioni di A correggono la probabilità ufficiale di V4 di toccare −10% entro 7, 30 e 90 giorni? Metro: Brier tolto.

## E. Regole sì/no

- «A basso e B alto (e C)»: ogni indicatore nel terzo basso o alto della propria storia passata, più la fase del ciclo su o giù. 86 condizioni, 106.081 regole per orizzonte.
- **Scelte sul passato:** procedura di V3, almeno il 70% di azzeccate nel passato, le 25 più solide votano nel trimestre dopo.
- **Col senno di poi:** le migliori dentro la valutazione, solo per mostrare quanto inganna guardarle.

## Il confronto con il caso

Con centinaia di migliaia di tentativi la migliore sembra sempre brava. Per questo la ricerca intera si ripete su **mercati finti**.

- **Come sono fatti:** i rendimenti veri rimescolati a blocchi di circa 30 giorni, dentro tre tratti (2012-16, 2017-20, 2021-25), con la stessa salita complessiva di ogni tratto. Restano deriva e grappoli di volatilità, sparisce ogni legame con gli indicatori, che restano quelli veri.
- **Quanti:** 1.000 per A, B e C; 200 per D ed E, più lenti.
- **Una sola correzione per ricerca:** ogni combinazione si misura in unità della propria dispersione nei mondi finti. Il p corretto è la quota di mondi in cui la più fortunata, in qualunque orizzonte e arena, arriva almeno così lontano.
- **Taratura:** la stessa procedura gira su 100 mercati senza direzione trattati come veri, con gli indicatori di prezzo ricalcolati. Si pubblica quante volte grida al risultato.
- **Perché non lo spostamento nel tempo usato in V4:** provato su mercati inventati, con indicatori di prezzo lenti dà falsi allarmi circa nel 20% dei casi invece del 5%. Le 78 letture singole di V4 si ricontrollano qui con i mercati finti, prezzi e indicatori ricalcolati, due code.

## Quando una combinazione è promossa

- p corretto sotto **0,01**: le ricerche sono cinque, così l'errore complessivo resta al 5%;
- metro positivo in ogni sottoperiodo (2017-19, 2020-22, 2023-25; oppure 2021-22, 2023-25);
- almeno 30 finestre indipendenti. A 60 e 90 giorni dal 2021 non ci sono: lì nessuna promozione è possibile, qualunque sia il risultato.
- L'obiettivo del 70% di azzeccate si riporta a parte.
- Se qualcosa è promosso, diventa una specifica congelata nuova. Quelle esistenti non cambiano.

## Dopo

- Tutto viene riportato, anche i fallimenti. Aggiunte successive saranno etichettate.
- Ricerca, non un consiglio di investimento.
