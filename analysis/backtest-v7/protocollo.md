# Backtest V7: dati mai usati prima, e un solo simulatore per tutte le previsioni

Scritto e pubblicato **prima** di eseguire le prove. Nasce dalla richiesta del 28/12/2026: continuare a fare prove, dare nuove previsioni e scrivere tutto nel repository.

## Perché dati nuovi e non altre combinazioni

V6 ha provato 3,2 miliardi di combinazioni sugli stessi giorni: nessuna promossa, e più prove si fanno più cresce la fortuna da battere. Qui entrano informazioni che finora non erano mai state usate:

- le **candele orarie** di Bitcoin (circa 96.000 ore invece di 4.000 giorni) e il **CVD**, cioè chi compra o vende con aggressività;
- l'analisi tecnica su **circa 125 altri mercati**, con candele giornaliere, settimanali e mensili;
- **un secolo di borsa americana**, per verificare il ciclo di 4 anni fuori da Bitcoin;
- la **volatilità implicita nelle opzioni** su Bitcoin.

## Difetti trovati dalla revisione del 25/12 e come si evitano qui

- **Previsioni partite a finestra già iniziata:** ogni previsione dal vivo comincia dalla prima ora intera dopo l'emissione.
- **Gara con un vincitore per forza:** gli esiti sono quattro (prima sopra, prima sotto, nessuno dei due entro il tempo, ordine non osservabile). L'ordine si legge sulle candele orarie.
- **Probabilità fuori da 0-1:** il simulatore conta percorsi, quindi non può produrle.
- **Mercati finti che perdono i grappoli di volatilità:** il simulatore li conserva; nelle prove A e B si cambia segno a blocchi interi di calendario, senza rimescolare i giorni.

## Dati

- **Bitcoin giornaliero:** Explore21 (Bitstamp), CC BY 4.0, fino alla chiusura del 07/12/2025.
- **Bitcoin orario:** Bitstamp, e Binance per gli acquisti aggressivi, dai file già nel repository. **DVOL** di Deribit dall'archivio privato, dal 24/03/2021.
- **Altri mercati:** le candele giornaliere Yahoo già nel repository, dal 2005.
- **Borsa USA dal 1926:** rendimenti giornalieri della Kenneth R. French Data Library.
- **Prezzi messi da parte.** I file si leggono riga per riga e ci si ferma prima dell'8/12/2025: i prezzi successivi non entrano in nessuna prova. Le ultime 230 chiusure servono solo a descrivere la situazione di oggi.
- **Fonti sospese.** La revisione del 25/12 esclude Yahoo e gli exchange dai modelli del repository perché i diritti non sono verificati. Il proprietario ha chiesto in chat di usarle. Qui servono solo a calcolare percentuali: nessuna serie viene ripubblicata, nessuno script sospeso viene riattivato, `touch-v1.0` resta com'è.

## A. Le ore

- **Periodo:** dal 01/01/2015; CVD dal 01/01/2018. Si decide alla chiusura di ogni candela oraria.
- **Segnali:** tutti quelli tecnici di V6 su candele a 1 ora e a 4 ore; indicatori continui (rendimenti da 1 a 720 ore, distanza dalle medie, RSI, stocastico, MACD, bande, CCI, MFI, ADX, posizione tra minimo e massimo, volume, VWAP, CVD e divergenze prezzo-CVD) trasformati in una posizione tra −1 e +1 col posto che occupano nell'ultimo anno; ora del giorno, giorno della settimana, sessione precedente.
- **Orizzonti:** 1, 4, 12, 24, 72 e 168 ore.
- **Punteggio:** posizione per rendimento successivo, tolta la media di tutte le ore e diviso per la volatilità del momento.
- **Un segnale passa se:** p corretto sotto 0,05; stesso segno in 2015-17, 2018-20, 2021-23 e 2024-25; guadagno medio per operazione oltre 0,20%, cioè i costi di entrata e uscita.
- **Tutte le combinazioni insieme:** alberi decisionali in serie (gradient boosting) a 1, 4, 24 e 168 ore, riaddestrati ogni anno solo sul passato, dal 2018 al 2025. Contro la frequenza di base, con correzione di Holm.

## B. L'analisi tecnica negli altri mercati

- **Gruppi:** Bitcoin; altre cinque cripto (Ethereum, Litecoin, XRP, Dogecoin, Solana); tutti gli altri mercati.
- **Candele e orizzonti:** giornaliere (1, 5, 21), settimanali (1, 4, 13), mensili (1, 3, 6 candele).
- **Domanda 1:** qualche segnale batte la correzione in un gruppo?
- **Domanda 2:** i segnali che vanno bene su Bitcoin vanno bene anche altrove? Se l'analisi tecnica contiene informazione, i risultati devono somigliarsi.
- **Un segnale regge se:** p corretto sotto 0,05 negli altri mercati, e stesso segno sia nelle altre cripto sia in Bitcoin.

## C. Fibonacci e numeri tondi

- Si prendono tutte le inversioni di prezzo confermate (tre ampiezze) su Bitcoin orario e su tutti i mercati giornalieri.
- **Ritracciamenti** (0,236 · 0,382 · 0,5 · 0,618 · 0,786) ed **estensioni come obiettivi** (1 · 1,272 · 1,618 · 2,618): il prezzo si gira lì più spesso che a un rapporto qualunque? Il confronto è con tutti gli altri rapporti tra 0,2 e 3.
- **Numeri tondi:** le inversioni di Bitcoin si addensano vicino ai 5.000 $ tondi (500 $ sotto i 10.000)?
- Soglia 0,05, corretta per il numero di prove.

## D. Il ciclo di 4 anni, fuori da Bitcoin

- I minimi di Bitcoin del 2015, 2018 e 2022 sono caduti vicino alle elezioni USA di metà mandato. Con tre soli casi non si distingue il ciclo dal caso, né l'halving dal calendario politico.
- **Prova:** la borsa USA nei 365 giorni dopo ognuna delle elezioni di metà mandato dal 1926, contro gli altri tre anni dello stesso ciclo. Test a una coda cambiando segno ciclo per ciclo, e confronto con lo stesso calcolo a calendario spostato.
- Anche: i 365 giorni prima; prima e dopo il 1976; 90, 180 e 365 giorni dal 28 dicembre degli anni di metà mandato.
- **Litecoin:** segue il proprio halving o quello di Bitcoin? Solo descrittivo, sono tre casi.
- **Avvertenza:** l'effetto delle elezioni di metà mandato sulla borsa è noto in letteratura. Non è una scoperta: serve a capire se il ciclo di Bitcoin può essere altro da un caso.

## E. Un solo simulatore

Da qui escono tutte le probabilità, coerenti tra loro: tocchi, chi arriva prima, direzione, intervalli.

- **Come funziona:** dal prezzo di partenza si generano 4.000 percorsi giornalieri. Ogni giorno simulato prende la forma (apertura, massimo, minimo, chiusura) di un giorno vero del passato, riscalata sulla volatilità prevista. La volatilità di domani dipende da quella di oggi e dal livello medio delle ultime 200 candele.
- **Tre misure della volatilità:** sola chiusura; massimo e minimo; candele orarie. Dal 2022 anche il DVOL, come confronto a parte.
- **Cinque spinte** (quanto il prezzo tende a salire): nessuna; storica; ciclo di 4 anni (media tra la spinta storica e quella della stessa fase nei cicli passati); distanza dalla Power Law; media delle ultime tre.
- **Prova:** una partenza ogni 7 giorni dal 01/01/2017, sempre con i soli dati precedenti.
  - **Tocchi:** ±2, 5, 10, 15, 20 e 30% entro 1, 3, 7, 14, 30, 60 e 90 giorni, contro il metodo ufficiale di V4.
  - **Gare entro 90 giorni**, alle distanze di oggi (48.724 $ alle 21:41 UTC): 45.000 o 55.000 $ (−7,64% o +12,88%), 40.000 o 55.000 (−17,90% o +12,88%), 45.000 o 60.000 (−7,64% o +23,14%), 40.000 o 60.000.
  - **Direzione** a 7, 30 e 90 giorni; a 180 e 365 solo descrittiva.
  - **Intervalli:** quante volte la chiusura cade in quelli al 50, 70 e 90%.
- **Scelta della volatilità:** la misura con l'errore (Brier) medio sui tocchi più basso. Sostituisce V4 se lo batte in tutti e tre i trienni con p di Holm sotto 0,05; altrimenti per i tocchi restano i numeri di V4.
- **Scelta della spinta:** la base è quella storica. Un'altra la sostituisce se riduce la perdita logaritmica media di gare e direzioni in tutti e tre i trienni con p di Holm sotto 0,05.
- **Il ciclo, in particolare:** entra nella previsione principale anche se il miglioramento in tutti e tre i trienni non raggiunge quel p, purché la prova D dia p sotto 0,05. Se vale una condizione sola, si pubblicano i due numeri, con e senza ciclo, e il principale resta senza.

## F. Previsioni dal vivo, versione v7.0

- Congelate dopo i risultati, una al giorno. Partenza: prima ora intera dopo l'emissione, dal prezzo di quel momento.
- Contenuto: tocchi di 40, 45, 50, 55 e 60 mila dollari; chi arriva prima; direzione; intervalli. Con e senza ciclo.
- Ogni previsione è un file nuovo che non si modifica più. Gli esiti si leggono sulle candele orarie. Nessun giudizio prima di 30 finestre non sovrapposte.
- Affiancano `touch-v1.0`, non lo sostituiscono.

## Come si leggono i numeri

- **p corretto (A, B):** a ogni giro si cambia a caso il segno di blocchi interi di calendario (4 settimane per le ore, un trimestre per giorni e settimane, un anno per i mesi), uguale per tutti i segnali. È la quota di 4.999 giri in cui il migliore di tutti fa almeno altrettanto.
- **p in E:** bootstrap a blocchi lunghi almeno due orizzonti, come in V2.
- Si pubblica tutto, anche quello che non funziona. Gli anni fino al 2025 sono già stati studiati da V1 a V6: anche queste prove sono **esplorative**, la conferma può venire solo dalle previsioni dal vivo.
- È ricerca, non un consiglio di investimento.
