# Audit delle fonti e delle versioni: primo passaggio

25 dicembre 2026. Ref analizzato: `e1563309c11d6363bd20406bd8828059875af3b7`.
Lo stato operativo del modello touch-v1.0 e la raccolta quotidiana su branch separati rimangono invariati. Nessun dato di mercato, macro o crypto ricaricato per la selezione di modelli, nessun accesso a dati privati e nessuna modifica allo storico.

## Il catalogo non è una licenza e non è un vintage

Verifica riproducibile dei soli due cataloghi, con SHA-256 e Git blob nel [report JSON](catalog-metadata.json):

| Catalogo | Percorsi | Fonti in quarantena | Di cui etichettati PIT ok | Candidati primari da verificare | Altre fonti non verificate/miste |
|--|--:|--:|--:|--:|--:|
| Serie base | 467 | 332 | 214 | 102 | 33 |
| Timeframe | 899 | 734 | 679 | 128 | 37 |
| Totale voci | 1.366 | 1.066 | 893 | 230 | 70 |

I percorsi non sono asset o osservazioni indipendenti; per esempio una stessa
serie può avere diversi timeframe. Lo stato `ok` storico concerne la
regola di disponibilità, non prova una licenza né il momento effettivo in
cui il valore era noto. Non viene promossa alcuna serie da questo audit.

Il caricatore storico `load_pit` / `as_known_at` ora rifiuta ancora prima
della lettura fonti FRED, ALFRED, Yahoo, Coin Metrics, DefiLlama, Binance,
CoinMarketCap, Blockchain.com e Deribit (licenza e/o provenienza non
verificate per il progetto), anche tramite un permesso esplorativo PIT.
Cerca anche le dipendenze dei timeframe, comprese quelle transitive:
una serie derivata non acquisisce diritti o un vintage cambiando cartella.
Un percorso non sicuro o una dipendenza ciclica è un errore.
Non è una dichiarazione che qualunque uso di tali servizi sia vietato:
è una quarantena conservativa del progetto; per FRED in particolare la
[sezione II delle condizioni ufficiali](https://fred.stlouisfed.org/legal/terms/)
limita l'accesso tramite API per sviluppo/addestramento di software e ML.
L'accesso libero, il download gratuito e i connettori di consultazione
non autorizzano automaticamente un utilizzo diverso.

Le fonti primarie candidate sono invece da verificare per singolo artefatto:
[BEA](https://www.bea.gov/help/faq/145) consente il riuso dei propri
dati pubblici salvo eccezioni; [EIA](https://www.eia.gov/about/copyrights_reuse.php)
e [CFTC](https://www.cftc.gov/WebPolicy/index.htm) richiedono attribuzione e
distinguono eventuale materiale di terzi; [Census](https://www.census.gov/about/policies/citation.html)
richiede la citazione appropriata dei prodotti divulgati. Queste politiche
non attestano che un CSV storico proveniente da un aggregatore contenga i
valori di allora. Non si procede per analogia da una fonte all'altra.
Le altre fonti, miste o non verificate, non entrano nella pipeline
predittiva finché non registrate. Il nuovo runner live resta limitato
alla fonte già autorizzata nella sua specifica.

## Difetti riprodotti e corretti

1. **Revisioni numeriche nascoste.** Prima il confronto considerava simili
   valori entro una tolleranza relativa di 1e-9: per un importo sintetico
   di 40.800 miliardi USD anche una correzione di un dollaro veniva
   ignorata (la tolleranza consentiva differenze di circa 40.800 USD).
   Confronto esatto dei valori rappresentati con Decimal, distinguendo
   100.01 da 100.02, ma non 100.010 da 100.01. Non vengono ricreate cifre
   già perse nella conversione a float: per interi grandi e decimali precisi
   si devono acquisire stringhe/Decimal dalla fonte. Anche la prima
   importazione rifiuta date/chiavi mancanti o duplicati dopo normalizzazione UTC.
2. **Registro non eludibile.** Se il valore cambia, il registro registra
   l'istante effettivo di rilevazione senza troncamento ai secondi.
   Disattivare il registro mentre si sostituiscono valori è ora un errore.
   I due vecchi download dei modelli NY Fed (GSCPI e ACM) non disattivano
   più il registro, ma non sono stati eseguiti né autorizzati.
   Una rilevazione di oggi non è prova di quando fu pubblicata la revisione:
   la serie e le sue derivate rimangono bloccate per il backtest con `ok`.
3. **Orologio di rilascio.** Una nuova lettura dello stesso valore non
   riscrive in anticipo (o ritarda) la disponibilità già registrata.
   Per orari non verificati, la stringa "False", una cella vuota e un
   valore sconosciuto non valgono True; la modalità prudente fine giornata
   di New York si applica correttamente anche con l'ora legale.
   La modalità legacy con ora assegnata non costituisce una prova.
4. **Join ambiguo.** Se più righe allo stesso istante contengono valori
   confliggenti, il join temporale legacy si ferma invece di scegliere
   l'ultima riga per ordine arbitrario. Duplicati esatti dei campi richiesti
   non cambiano il risultato. Una revisione di un periodo vecchio non
   equivale a un nuovo periodo macro; serve un archivio esplicito di
   periodo, unità e versione, non una semplice join di ultime notifiche.

Non vengono riscritti i risultati storici. Anche con questi controlli
i runner V2–V6 rimangono bloccati per dati reali finché non esistono
dataset troncati e autorizzati, ricostruzione delle versioni e verifica
del motore. I test sintetici usano percorsi fittizi, non scaricano da
Binance o da altri fornitori.

## Prossimo passaggio

Implementare una vista point-in-time per i rilasci primari append-only
già raccolti separatamente: conservare fonte, definizione/unità e periodo,
versione, rilascio, cattura, verifica, digest dell'artefatto e pubblicazione
effettiva; usare il massimo dei tempi comprovati. Non retrodatare
`previous_estimate_value` senza prova della sua pubblicazione originaria.
Selezionare la versione nota a quella data del periodo più recente,
mantenendo i periodi precedenti disponibili per i lag di calendario
espliciti; non usare un cambio di unità come revisione, né riempire buchi
indefinitamente. Un report giornaliero dopo il cutoff potrà essere
controllato come prova operativa, non usato per scegliere un modello
sulla storia che si presume non vista. Questo passaggio non fornisce
un nuovo backtest, una previsione o una prova di superiorità.

Riproduzione metadati:
```sh
python scripts/source_policy_audit.py --catalog data/external/catalog.csv \
  --timeframes data/external/timeframes/catalog.csv \
  --ref e1563309c11d6363bd20406bd8828059875af3b7
```
Eseguire da ref immutabile; non scarica alcun valore. Il risultato riferisce
il catalogo a quel ref, non la copertura di un altro branch o di tutti i
file presenti nel repository.

## Verifica dei test

Suite isolata di codice e metadati, rete bloccata: 459 test passati,
24 fixture storiche non autorizzate esplicitamente escluse, 11 avvisi.
Diciannove regressioni sintetiche nuove; le fixture legacy restano
conservate e non sono state usate per ricostruire risultati di mercato.
Comando integrato: `python -m pytest -q tests models/test*.py market-scenarios/test*.py sentiment/test*.py --disable-warnings`.
Un primo passaggio ha evidenziato un'incompatibilità nel messaggio
di errore per i percorsi privati root-level assenti dal catalogo; corretta
e ripetuta l'intera suite. La sola descrizione nel docstring di data_store
è stata allineata dopo i test, senza modifica funzionale.
