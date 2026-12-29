# Backtest V8: quanti più metodi possibili da gennaio 2024, e quanto è probabile che siano coincidenze

Scritto e pubblicato **prima** di eseguire le prove. Nasce dalla richiesta del 29/12/2026: provare quanti più metodi possibili con backtest dal gennaio 2024 in poi, vedere se ce ne sono di molto interessanti e con quale probabilità non si tratta di coincidenze.

## Periodi

- **Prova:** dal 01/01/2024 al 07/12/2025, 101 settimane esatte.
- **Controprova:** dal 01/01/2018 al 31/12/2023, 313 settimane. Non serve a scegliere: serve a vedere se quello che ha funzionato dopo il 2024 funzionava anche prima.
- **Prezzi messi da parte.** I file si leggono riga per riga e ci si ferma prima dell'8/12/2025. I prezzi successivi non entrano in nessuna prova.

## Che cos'è un metodo

- Una regola che a ogni candela chiusa dice quanto Bitcoin avere, tra −1 (vendita allo scoperto) e +1 (comprato). Vede solo dati già usciti in quel momento.
- **Guadagno:** posizione per rendimento della candela dopo, meno lo 0,10% per ogni cambio di posizione (0,20% tra entrata e uscita).
- **Abilità:** il guadagno in più rispetto ad avere sempre la stessa quantità media di Bitcoin. Così un mercato che sale non passa per bravura.
- Ogni regola si prova in **sei versioni**: seguirla o fare il contrario; comprando e vendendo allo scoperto, solo comprando, solo vendendo.

## Quali metodi

- **Analisi tecnica** su candele a 1 ora, 4 ore, 1 giorno e 1 settimana, con molti parametri: medie, incroci, MACD, RSI, stocastico, CCI, MFI, Bollinger, Keltner, Donchian, Supertrend, SAR, Ichimoku, ADX, Aroon, Vortex, regressioni, volumi, VWAP, candele giapponesi, figure, armonici, divergenze, Fibonacci, livelli del giorno e della settimana prima, pivot, rotture di volatilità e di apertura, compra il ribasso, candele consecutive, numeri tondi, Smart Money Concepts (fair value gap, order block, prese di liquidità, rotture di struttura).
- **Orologio e calendario:** finestre di ore per giorno della settimana, giorni del mese, mesi, sessioni, FOMC, scadenze delle opzioni, gap del CME.
- **Posizioni e flussi:** funding, open interest, conti long/short, acquisti aggressivi, base, premi Coinbase e Kimchi, margini Bitfinex, book, liquidazioni, volatilità implicita, flussi degli ETF.
- **Altri mercati, macro, liquidità (M2 anche con ritardo), on-chain, sentiment, notizie.**
- **Apprendimento automatico** riaddestrato nel tempo solo sul passato: modelli lineari, vicini, bayesiani, foreste, boosting, reti neurali.
- **Modelli di serie storiche:** autoregressivi, regimi nascosti, analogie con il passato, modelli già addestrati su altre serie (Chronos, TimesFM).
- **Combinazioni:** coppie (uno conferma l'altro, uno filtra l'altro) e voti a maggioranza di tre.
- **Controlli finti:** fasi lunari, macchie solari, segnali tirati a caso. Se la luna va bene quanto i metodi veri, i metodi veri non valgono di più.

## Quanto è probabile una coincidenza: dal conto più generoso al più severo

1. **Da solo:** quante volte un metodo inutile avrebbe fatto almeno così bene, se fosse stato l'unico provato.
2. **Contando tutti i tentativi:** quante volte il **migliore** di tutti i metodi, se fossero tutti inutili, avrebbe fatto almeno così bene. Si calcola cambiando a caso il segno del mercato settimana per settimana, uguale per tutti i metodi, 4.999 volte.
3. **Quota di falsi:** i metodi si riuniscono in gruppi di sosia (guadagni settimanali con correlazione sopra 0,7). Gruppi buoni almeno quanto quello attesi per caso, diviso quelli trovati. Uno meno questa quota è la probabilità di partenza che il metodo sia vero.
4. **Controprova sul 2018-23:** la probabilità di partenza si aggiorna con il teorema di Bayes. Se il metodo è vero ci si aspetta metà della forza vista dal 2024 (nei backtest la forza è sempre gonfiata dalla scelta). Metà del peso va però all'ipotesi che un metodo vero sia nato solo nel 2024, per esempio con gli ETF: in quel caso il passato non dice niente.
5. **Il gioco ripetuto:** i 50 gruppi migliori di ogni biennio (2018-19, 2020-21, 2022-23, 2024-25) quanto guadagnano negli altri bienni? E i migliori del 2024 nel 2025?
6. **Probabilità di overfitting (PBO, Bailey e López de Prado):** quante volte il migliore di metà delle settimane finisce sotto la mediana nell'altra metà.

Gli stessi conti si rifanno su mercati col segno cambiato a caso, per vedere che probabilità darebbe la formula quando non c'è niente di vero.

## Regole di giudizio, fissate adesso

- **Non è una coincidenza:** p contando tutti i tentativi sotto 0,05, e guadagno netto positivo anche nel 2018-23 (se i dati ci sono).
- **Interessante:** probabilità finale di essere vero almeno del 50%; oppure p sotto 0,05 contando tutti i tentativi della sua famiglia e tutte le famiglie (Holm), con guadagno netto positivo nel 2018-23.
- **Tutto il resto:** coincidenza fino a prova contraria, per quanto sia alto il guadagno.
- **Prova del metodo di prova:** si aggiunge un metodo finto che indovina davvero il 53, 55, 57 e 60% dei giorni e si guarda se il conto lo riconosce. Dice quanto deve essere forte un metodo per farsi notare in 23 mesi.
- **Uso reale:** ogni mese si sceglie il metodo migliore degli ultimi 3, 6, 12 o 24 mesi e lo si segue nel mese dopo.
- Si pubblica tutto, anche quello che non funziona. Sono dati già studiati da V1 a V7: anche queste prove sono **esplorative**. I metodi interessanti, se ce ne sono, si seguono dal vivo prima di fidarsi.
- È ricerca, non un consiglio di investimento.
