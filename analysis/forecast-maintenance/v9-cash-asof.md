# V9 — benchmark di liquidità senza accesso al futuro

Audit 30 dicembre 2026, input fissato a `961b2a524ef2c06d16e57f4c73789cde2b92cc50`. Resta sospesa l'esecuzione di V7–V9 sui dati reali, come documentato nell'audit precedente. Non è stato letto il CSV storico né l'holdout.

## Difetto individuato

`scripts/v9/tutti_i_budget.py:cassa()` (blob precedente `23550c1259e11ac3f235798012f474bc304ab856`) calcola l'indice dell'ultima quotazione Treasury con `searchsorted(..., side="right") - 1`. Se nessuna osservazione è disponibile all'inizio della settimana, il risultato è **-1**; NumPy quindi preleva l'ultima riga del dataset, potenzialmente futura. Il codice non impone nemmeno monotonia/distinzione fra osservazione, disponibilità e cattura, né controlla la freschezza. La funzione può essere chiamata direttamente anche quando il runner è sospeso. I conteggi che confrontano il rendimento dei metodi con la cassa dipendono da questo benchmark.

Controesempio sintetico: settimana dal 14 dicembre, unica quotazione osservata il 15 e disponibile il 16, tasso annuo 50%. L'indice -1 del codice precedente sceglierebbe quel tasso e calcolerebbe una crescita positiva, senza alcuna quotazione disponibile. Il riferimento corretto restituisce `missing_prior_quote`, senza rendimento. Non è possibile stabilire con questo test quanto i risultati del V9 storico siano influenzati: richiederebbe una replica completa con input autorizzati e vintage dimostrate.

## Correzione di sicurezza e riferimento

1. Bloccare direttamente `cassa()` prima dell'I/O, senza rimuovere i risultati storici o alterare i runner FREQ.
2. `scripts/v9/cash_reference.py`: funzione pura e isolata, solo quotazioni con timestamp UTC e ordine osservazione <= disponibilità <= cattura. Cattura strettamente precedente all'inizio UTC della settimana, scelta dell'ultima osservazione e poi del vintage ammissibile più recente. Nessun aggiornamento retrodatato, duplicati discordanti rifiutati, limite di età esplicito, date di finestra contigue; mancante o stale implica astensione (non 0%).
3. Il rendimento annuale CMT a 3 mesi non è il rendimento effettivo di una posizione in Treasury bill. La formula `expm1(log1p(y/100) * 7/365)` resta soltanto una convenzione ipotetica a interesse composto; non incorpora prezzo, scadenza, roll, costi e reinvestimento reali. Il riferimento rifiuta il tasso <= -100%, non finito, e non inventa un valore di cash.
4. Si compongono solo finestre complete; eventuali comparazioni devono usare supporto identico, costi e tempi di esecuzione coerenti. Nessuna selezione o promozione, nessuna asserzione di performance o validazione fuori campione. Una fonte Treasury alternativa deve rispettare mercato, maturità, timestamp e vintage; non è automaticamente una prova di ritorno realizzato.

## Test

`python -m unittest discover -s tests -p test_v9_cash_reference.py -v`: dieci test sintetici superati: indice negativo, pubblicazione esattamente sul confine, cattura successiva a disponibilità, revisione tardiva, osservazione più recente, stale nonostante cattura recente, tasso negativo e composizione, duplicati, input invalidi, guard della funzione originale mediante AST senza import del runner. Nessun download, compilazione del motore C o lettura di file di mercato. Le prove storiche V9 restano non convalidate. Non si dichiara completato l'audit dell'intero motore.
