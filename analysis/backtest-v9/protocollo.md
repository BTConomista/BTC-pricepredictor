# Backtest V9: tutti i metodi provati finora, con 164 regole su quanto budget usare

Scritto e pubblicato **prima** di vedere i risultati. Nasce dalla richiesta del 29/12/2026: riprendere tutti i metodi, i modelli e le combinazioni provati da V1 a V8, aggiungerne altri, e per ognuno vedere se con delle regole sul budget si riesce ad andare in positivo: budget fisso, oppure variabile in base alla probabilità della previsione, agli ultimi risultati o ad altro. Con notizie e sentiment.

## Periodi

- **Prova:** dal 2/1/2023 (primo lunedì dell'anno) e dal 1/1/2024, fino al 7/12/2025.
- **Donald Trump** è stato eletto il 5/11/2024 ed è in carica dal 20/01/2025. Si guarda quindi anche da lì in poi: dall'11/11/2024 (primo lunedì dopo l'elezione) e dal 20/01/2025. Sono 56 e 46 settimane: poche per giudicare, servono solo a descrivere.
- **Controprova:** gli anni prima, dal 2018 al 2022 oppure al 2023.
- **Prezzi messi da parte:** i file si leggono riga per riga e ci si ferma prima dell'8/12/2025.

## Che cos'è una regola di budget

- Un numero tra 0 e 100%, deciso ogni giorno alle 00:00 UTC, che dice quanta parte del capitale affidare al metodo in quella giornata. Vede solo quello che è successo prima.
- **Niente leva:** al massimo il 100% del capitale. La parte ferma rende zero.
- **Costi:** 0,10% per ogni cambio di posizione, compresi i cambi dovuti alla regola di budget. Si riportano anche 0,05% e zero.
- Esempio: capitale 10.000 €, metodo che dice «compra», budget al 40%: si comprano 4.000 € di Bitcoin e si pagano 4 €. Se il giorno dopo il budget sale al 60%, se ne comprano altri 2.000 circa e si pagano altri 2 €.

## Le regole

L'elenco completo, con i parametri, è in [`regole_budget.csv`](regole_budget.csv).

- **Budget fisso (6):** 100, 50, 25, 10%; importo fisso in euro, rivisto ogni gennaio.
- **Probabilità (24):** quante volte il metodo ha avuto ragione finora, in 90 giorni, un anno o tutto il passato. Soglie dal 50 al 55%, budget proporzionale, criterio di Kelly intero, a metà, a un quarto e a un decimo, quanto è sicuro il guadagno passato, la quota fissa che finora avrebbe reso di più.
- **Ultimi risultati (31):** solo se è in guadagno (o in perdita) da 7 giorni a un anno, curva dei guadagni sopra la sua media, fermo dopo 2, 3 o 5 perdite, martingala, antimartingala, d'Alembert, meno budget quando il metodo scende dal massimo, e il contrario.
- **Rischio (11):** budget per avere oscillazioni costanti, stop e obiettivi mensili, protezione del capitale (CPPI, TIPP).
- **Dentro la giocata (13):** stop, obiettivo, mediare al ribasso, aggiungere quando va bene, entrare un po' alla volta, solo i primi giorni, solo quando il segnale regge.
- **Climi (8):** solo nelle condizioni in cui quel metodo ha guadagnato finora (tendenza e volatilità, paura, tono delle notizie, giorno della settimana).
- **Mercato (22):** tendenza, volatilità passata e prevista, VIX, volatilità delle opzioni, distanza dal massimo storico, fine settimana, giorni di Fed, inflazione e lavoro, funding, liquidità della Fed, ciclo dell'halving, ETF.
- **Probabilità dei modelli (5):** più budget a chi va d'accordo con il modello a ore di V8, con i modelli di apprendimento automatico o con la maggioranza dei segnali tecnici, e il contrario.
- **Notizie e sentiment (17):** vedi sotto.
- **Due regole insieme (11), meno cambi per pagare meno costi (5), tutte insieme (6).** In queste ultime c'è anche «ogni mese la regola che finora ha reso di più su questo metodo».
- **A caso (5):** budget tirati a sorte ogni settimana. Una regola che non fa meglio di questi non serve.

## I metodi

1. **Tutti quelli di V8:** 173.809 versioni di regole semplici e 2.609.950 coppie e maggioranze di tre, seguite o al contrario. In tutto 5.567.518. Comprendono le regole di V1 e V7.
2. **Tutti i modelli che danno una probabilità,** da V3 a V8: regole di 1, 2 e 3 condizioni, logistiche, foreste, reti, vicini, tutte le combinazioni di 1, 2 e 3 indicatori di V5, i 34 modelli d'insieme di V6 e le medie delle migliori tra le sue 3,2 miliardi di combinazioni, scelte ogni volta sul solo passato, i modelli già addestrati. Ogni probabilità diventa una posizione in 16 modi: tutto sul lato più probabile, solo oltre una soglia, in proporzione, Kelly, rispetto al solito, corretta con i risultati passati.
3. **Notizie e sentiment, nuovi.** Ogni serie passa per le stesse trasformazioni di V8, da sola, insieme al prezzo, in coppia con i metodi di V8, e dentro 15 algoritmi di apprendimento automatico.
4. **Le scommesse con due livelli** (V4, V6, V7): si compra quando il livello sopra è più probabile di quanto dica il caso, si vende quando lo è quello sotto, si chiude al primo dei due.
5. **Un modello che giudica i metodi:** stima ogni giorno la probabilità che il segnale di un metodo sia giusto, da come è andato di recente, dal mercato e dalle notizie, e decide il budget.
6. **Dividere il budget tra più metodi:** in parti uguali, in base al rischio, al rendimento passato, minima varianza, massimo Sharpe, parità gerarchica, pesi che si aggiornano da soli (Hedge, gradiente esponenziale), i primi 1, 10 o 50.
7. **Controlli finti:** 4.000 segnali tirati a caso e le fasi della luna, con le stesse 164 regole.

## Notizie e sentiment

- **367 mila titoli** di notizie sulle cripto dal 2011, da tre archivi. Un modello linguistico finanziario (FinBERT) dà a ognuno un tono, buono o cattivo, su un campione di al massimo 40 titoli al giorno per archivio. Più 15 argomenti: ETF, regole, Fed, Trump e dazi, furti, miner, balene, crolli, record, paura, Cina, guerra e altri.
- **Twitter, Reddit e Bitcointalk** (Augmento): di quali 93 argomenti e umori si parla, dal 2017.
- **I post di Donald Trump** su Truth Social, dal 2022: quanti, e su dazi, cripto, Fed, Cina, economia.
- **Incertezza** su dazi, politica economica e guerre; **tono dei giornali di economia** (Fed di San Francisco); **Fear & Greed** di cripto e azioni; **piccoli investitori** (AAII); **put/call** delle opzioni di Chicago; visite a Wikipedia.
- Ogni dato vale solo da quando si poteva leggere. Se dell'articolo si sa solo la data, vale dalla mattina dopo. Tre fonti sono state calcolate o riviste in seguito (etichette date da un'intelligenza artificiale, indice sui dazi, giornali di economia): sono segnate, il loro risultato può essere più bello del vero.

## Come si giudica

1. **In positivo.** Per ogni regola di budget, la quota di metodi che guadagna dopo i costi, accanto alla stessa quota per i segnali tirati a caso.
2. **La regola aggiunge qualcosa?** Mettere meno soldi riduce perdite e guadagni insieme: da solo non è un merito. Si confronta quindi l'**abilità**, cioè il guadagno in più rispetto ad avere sempre la stessa quantità media di Bitcoin, diviso per la sua incertezza, con quella dello stesso metodo a budget fisso. Media per famiglia, poi tra le famiglie.
3. **Il caso.** Si cambia a caso il segno del mercato settimana per settimana, uguale per tutti, e **si rifà tutto il conto del budget**, perché le regole dipendono da come è andata prima. 200 mercati su un campione fissato di metodi per ogni famiglia. Per il migliore di tutti i tentativi, 1.000 mercati con i guadagni già calcolati.
4. **Scegliere la regola guardando solo il passato:** per ogni metodo si prende la regola migliore fino al 2022 (o al 2023) e si guarda come va dopo.
5. **Uso reale.** Ogni quattro settimane, dal 2023, si sceglie il metodo con la sua regola di budget migliore degli ultimi 3, 6, 12, 24 mesi o di tutto il passato, e lo si segue per le quattro settimane dopo. Uno solo, i primi 10, i primi 50.

## Regole di giudizio, fissate adesso

- **Una regola di budget serve** se migliora l'abilità sia nel 2018-22 sia dal 2023, e la probabilità che sia fortuna, contando tutte le 164 regole, è sotto il 5% sugli otto anni.
- **Un metodo con il suo budget non è fortuna** se la probabilità, contando **tutti** i tentativi metodo per regola, è sotto il 5%, e il guadagno netto è positivo anche negli anni prima.
- **Interessante:** la stessa soglia contando i tentativi della sua famiglia e tutte le famiglie (Holm), con guadagno netto positivo negli anni prima.
- **Tutto il resto** è coincidenza fino a prova contraria, per quanto alto sia il guadagno. Con miliardi di tentativi qualcuno guadagna moltissimo per forza.
- Si pubblica tutto, anche quello che non funziona. Sono anni già studiati da V1 a V8: le prove restano **esplorative**. Se qualcosa regge, si congela e si segue dal vivo.
- È ricerca, non un consiglio di investimento.
