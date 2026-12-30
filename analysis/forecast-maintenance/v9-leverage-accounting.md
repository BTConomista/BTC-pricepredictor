# V9: leva, margine e costi (audit 30 dicembre 2026)

Stato: **correzione di sicurezza e riferimento sintetico**, nessuna valutazione storica nuova o promozione. Il modello prospettico touch-v1.0 non cambia.

## Difetto osservato

Nel file `scripts/v9/altre_idee.py` al commit `9cfd9be1156a7ff3ccd65a1709038445876b8768` (blob `e52a9212ed812b253619be4184281bb41679cb09`), la funzione `leva` calcola il moltiplicatore del capitale dal rendimento della chiusura, sottrae interessi e turnover, ma nella cumulata impone un pavimento di `1e-9`. Il minimo intrabar contribuisce soltanto alla colonna «ora peggiore», non al calcolo del patrimonio. L'esposizione del benchmark ribilanciato giornalmente può anche diventare indefinita o negativa quando il denominatore del patrimonio si annulla. Il costo del cambio è sottratto in una seconda operazione senza ricalcolare la quantità finanziata e la quota dopo il costo; non c'è una ricostruzione esplicita di cassa, quantità e debito. I vecchi risultati non verificano né il momento effettivo di disponibilità del segnale, né il prezzo d'esecuzione, né la continuità delle barre.

**Controesempio sintetico**: capitale 1, apertura 100, esposizione 5×, minimo 70, chiusura 100, costi e interessi zero. La vecchia formula di chiusura produce 1 (nessuna perdita); il capitale è invece già arrivato a zero o sotto durante l'ora, prima del recupero. Con margine di mantenimento positivo la soglia è ancora più alta. Una simulazione che ignora tale evento non può essere interpretata come rendimento attuabile con leva.

## Nuovo riferimento isolato

- `scripts/v9/leveraged_reference.py`: modello unitario long-only, solo input espliciti in memoria, nessuna rete o lettura di dati. Prezzo d'esecuzione: apertura di barra con decisione disponibile **strettamente prima** dell'apertura; nessuna assunzione implicita di esecuzione alla stessa chiusura utilizzata per il segnale. La scelta `None` rappresenta esplicitamente mantenere la quantità, non un dato mancante.
- Contabilità separata di unità BTC, cassa (anche negativa) e patrimonio. Si risolve il costo del ribilanciamento sul patrimonio effettivamente residuo: dopo il costo, il nuovo valore della posizione è il target moltiplicato per il patrimonio netto residuo. Interessi sul debito effettivo, non sull'intero patrimonio.
- Margine verificato al minimo di ogni barra e finanziamento della barra intera per prudenza. Se la soglia di mantenimento è raggiunta, lo stato diventa assorbente a patrimonio zero; non viene reimpiegato un residuo fittizio. Non è una ricostruzione del prezzo di liquidazione reale, del recupero di collaterale o delle passività eccedenti.
- Si rifiutano barre invalide, discontinue, gap di prezzo non modellati, timestamp non UTC, segnale tardivo o esposizione fuori perimetro. Il controllo preventivo riguarda anche le barre successive alla liquidazione. Non ci sono vendite allo scoperto, commissioni a scaglioni, slippage, spread, regole exchange, finanziamento variabile o depositi.
- La vecchia funzione `leva` è bloccata anche se richiamata direttamente; il suo corpo storico e i file dei risultati restano conservati. Il CLI era già sospeso. Non è stata sostituita la metodologia empirica con un modello sintetico.

## Verifiche e seguito

Dieci test unitari passati (contabilità della compravendita, interessi, perdita intrabar con recupero, margine positivo, patrimonio assorbente, controllo di gap/tempo/valori, guard diretto verificato via AST senza caricare le dipendenze del runner). Nessun dataset, holdout, exchange, previsione live o storico dei prezzi utilizzato per questi test. La tabella V9 `leva.csv` è un risultato storico esplorativo non ricalcolato, non una prova di utilità della leva. Non è stata riabilitata alcuna pipeline legacy.

Prima di qualsiasi futuro confronto, occorrono fonti OHLC e disponibilità del segnale documentate, regole di esecuzione e margine esplicite per lo strumento specificato, costi/finanziamento realistici e test comparabili con benchmark a parità di calendario e assunzioni, oltre a una validazione temporale predefinita. Il riferimento sintetico non dimostra un vantaggio economico e non è un consiglio di trading.
