# Scoring probabilistico corretto e riferimento walk-forward V6

25 dicembre 2026. **Infrastruttura sperimentale, nessun modello promosso.** Non modifica touch-v1.0, RACE4, risultati storici V1–V6 o dati di mercato. Il vecchio motore è ancora sospeso.

## Errore risolto nel nuovo percorso
Il kernel C storico [motore.c](../../scripts/v6/motore.c) aggrega un miglioramento quadratico del residuo con prodotti e somme. È algebricamente coerente con una regressione **non limitata**, ma non con una perdita di probabilità effettiva dopo clipping. Esempio: p0=0,9, correzione +0,5, esito 1; la probabilità non limitata 1,4 riceve Brier 0,16 pur non essendo una probabilità. La previsione limitata a 1 ha Brier 0; il benchmark p0=0,9 ha Brier 0,01. Ciò non dimostra né che una correzione sia calibrata né che sia opportuno emettere 100%; log loss penalizza fortemente gli estremi errati. Un confronto correttamente definito deve usare la stessa probabilità per previsione, correzione e punteggio. Il vecchio aggregato non può ricostruire il clipping senza calcolare le previsioni riga per riga.

Nuovo percorso Python/NumPy e C, in [bounded_scoring.py](../../scripts/v6/bounded_scoring.py) e [bounded_scoring.c](../../scripts/v6/bounded_scoring.c):
- p = min(1,max(0,p0 + correzione)); Brier = (p−y)^2. Per log loss si limita p nel solo calcolo del log a [10^-12, 1−10^-12]; identica regola per benchmark, nessuno zero artificiale per un esito mancante.
- y deve essere esattamente 0/1 o NaN (mancante). p0 deve essere una probabilità valida o NaN. Infinito e valori invalidi respinti. NaN di una correzione significa astensione, non zero o «giù».
- **shared**: stessa maschera per tutti i candidati, esclude righe ove qualunque correzione è mancante. Per suddividere in batch occorre costruire prima la maschera globale sul gruppo dichiarato e passarla a ogni batch, non riottimizzarla separatamente.
- **fallback**: se una correzione manca usa esplicitamente p0 sulle righe in cui y e p0 sono validi; tutte le strategie valutate sul medesimo campione. Distingue numero di fallback, copertura disponibile del candidato, righe richieste, eleggibili, effettivamente valutate, esclusioni, clipping e guadagni contro benchmark appaiato. Nessuna riga valida significa punteggio assente, non zero.
- La maschera sample_mask è definita prima dell'esperimento dal calendario, disponibilità e maturazione effettiva; il punteggio non crea un campione di validazione né prove indipendenti. In caso di confronto tra molti modelli registrare copertura e periodo di valutazione, non selezionare sul punteggio di campioni diversi.

Il codice C richiede esplicite previsioni per riga e non tenta di accelerare lo stesso aggregato dopo clipping, che richiederebbe altre informazioni. Compilazione locale esplicita, senza -ffast-math (altererebbe il trattamento di NaN) e con controlli C/Python. Nessuna esecuzione di una ricerca di 3 miliardi di combinazioni; scalabilità full-search non dimostrata.

## Fit reference con disponibilità effettiva
[bounded_walkforward.py](../../scripts/v6/bounded_walkforward.py) è un piccolo riferimento walk-forward separato, non il motore storico riattivato. Per ogni candidato e origine, allena ridge sul residuo y−p0 con:
- righe storiche antecedenti all'origine di previsione, outcome noto solo quando il timestamp di maturazione è ≤ origine corrente;
- ciascuna caratteristica e baseline disponibili già alla loro origine storica, valori finiti, esclusione dei mancanti; nessun forward-fill e nessuna standardizzazione usando futuro;
- scaling e intercetta stimati unicamente sui dati ammessi alla singola stima, minimo di righe e regolarizzazione prespecificati; eventuale lookback prespecificato, niente selezione automatica;
- astensione per input non disponibile, campione insufficiente o fit non finito, con conteggi e stato espliciti. Uscita di correzioni, non probabilità; aggiungere p0 e valutare solo attraverso il nuovo scorer. Applicare la maschera baseline disponibile e gli esiti realmente maturati all'evaluation; fallback non deve ricreare una baseline non disponibile all'origine.

Il chiamante deve fornire timestamp UTC di effettiva disponibilità e maturazione, non inferirli dalla riga o dalla data di osservazione. Il codice non può verificare da solo i diritti e i vintage di un indicatore. Nessun input esterno reintegrato, nessun dato storico letto, nessuna nuova specifica live. Non si presume che un valore mancante sia assenza di un segnale.

## Verifica
    python -m pytest -q tests/test_bounded_scoring.py tests/test_bounded_walkforward.py

15 test nuovi passati, includendo il confronto C/NumPy/implementazione scalare indipendente su 50 dataset sintetici per ciascuna delle due policy (11 candidati × 203 righe), input invalidi, clipping, esiti o baseline mancanti, fallback, assenza di righe, stesso campione tra batch, maturità e disponibilità, invariance alla modifica del futuro, un segnale sintetico e overflow numerico. Integrati con touch-v1.0, RACE4 e copertura: 36 test passati in copia isolata, rete disabilitata. Questi sono test funzionali: il segnale sintetico non dimostra previsione del prezzo.

## Resta da fare
Sostituire il percorso ottimizzato dell'intera ricerca con fitting e scoring coerenti sulle reali previsioni consentite, strutturare batch efficienti e campioni condivisi, verificare scaling e memoria; l'aggregato storico rimane visibile e non si usa per promuovere o per probabilità live. Definire e testare null realistici con dipendenza temporale, ricalcolo dei segnali endogeni per ogni mondo, selezione identica, correzione multipla completa. Migliorare registro delle fonti/date/vintage e testare risultati su campioni prospettici nuovi. Per RACE4 occorre una perdita multiclass coerente e categorie ambigua/neither/censura distinte; questo scorer binario non viene applicato alle etichette di una gara a 4 classi. Nessun risultato V5/V6 viene ricalcolato o riscritto e nessun dato con diritti incerti viene letto.
