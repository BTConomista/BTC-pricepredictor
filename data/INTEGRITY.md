# Correzioni di integrità temporale — 23 dicembre 2026

Queste correzioni modificano codice e test, non riscrivono i CSV storici, gli snapshot
pubblicati, il catalogo storico o i risultati dei precedenti backtest. Il risultato di una
vecchia analisi non diventa verificato solo perché è stato corretto il codice.

## Risposte incomplete e revisioni

- Una cella vuota (anche di testo) o una colonna omessa dalla nuova risposta non è prova
  di cancellazione: si conserva il precedente valore disponibile. Anche le righe assenti
  da una nuova risposta rimangono. Una vera cancellazione deve essere documentata da una
  procedura specifica alla fonte, non dedotta da un vuoto.
- Le modifiche non vuote e i nuovi valori su periodi già conosciuti vengono registrati
  in `revisioni.csv` con il timestamp di riscontro (se il logging è attivo), non con un
  ipotetico timestamp di revisione alla fonte.
- Il loader rifiuta per default le serie con revisioni registrate senza ricostruzione
  dei vintage, anche se il vecchio catalogo le dichiara `ok`, inclusi i timeframe che
  ne derivano. La possibilità di caricare esplicitamente le serie riviste per indagine
  temporale è distinta dall'autorizzazione al riuso dei dati. Non costituisce un
  metodo per ricostruire i valori noti in passato. Serie ristimate, come ACM e GSCPI,
  restano non ammesse per default; è necessario acquisire i vintage autorizzati.

## Metadati Polymarket

Il file privato operativo `markets.csv` non è una serie point-in-time. Volume, esito,
stato e termini del mercato sono aggiornabili, e il fatto che il mercato fosse aperto
non prova che tali valori fossero noti. Il vecchio file viene conservato byte per byte
in `markets_legacy_unverified.csv` alla prima migrazione. Entrambi sono rifiutati da
`load_pit`, anche se il catalogo precedentemente diceva `ok`.

Le nuove acquisizioni registrano solo i mercati effettivamente osservati in
`markets_snapshots.csv` privato append-only, con la data di acquisizione reale
conservativa, non la data di apertura. Nessun vintage retroattivo per le rilevazioni
mancanti. I join asof devono essere filtrati su un singolo mercato; quanto al dato
del prezzo implicito, l'archivio può seguire il bucket temporale soltanto quando
l'uso è autorizzato e la provenienza è dimostrabile. Nessuno storico privato
è stato acquisito, letto o pubblicato durante questa correzione.

## Timeframe

Un periodo concluso sul calendario non implica copertura completa. I futuri aggregati
hanno `coverage_status`:

- `complete`: griglia osservata identica a quella attesa, nessuna duplicazione o
  mancanza di valori essenziali;
- `gap`: griglia non rispettata o dato essenziale mancante;
- `calendar_unverified`: il calendario della fonte/seduta o delle festività non è
  verificato, quindi non si deduce un buco né si certifica una candela.

Il passo UTC continuo è esplicito, non inferito per una borsa. Per serie lavorative
si può fornire un calendario giornaliero con elenco esplicito delle festività. Non
si impone il calendario federale USA a tutte le borse. Per default gli aggregati
non completi o senza verifica di copertura sono esclusi dai join; i vecchi aggregati
senza campo di copertura sono rifiutati finché non vengono verificati. La
rigenerazione non legge Blockchain.com e mantiene le sue voci precedenti; dal
25/12/2026 rigenera di nuovo gli aggregati di FRED, Yahoo, Binance, Coin Metrics,
DefiLlama, CMC e capitalizzazioni, con lo stato di copertura di ogni periodo. Questo non cancella i vecchi file e non certifica
retroattivamente alcun dato. Serviranno calendari ufficiali per ciascuna serie e
una verifica separata dei diritti prima di una rigenerazione completa.

## Blockchain.com e COT

Blockchain.com e i relativi derivati sono in quarantena, anche se gli stati PIT
storici dicono `ok`: le selezioni giornaliere e le letture intraday possono cambiare
tra acquisizioni, senza prove di timestamp storico di disponibilità e senza
diritti di riuso verificati. Nessun download o riscrittura dei file esistenti.
Rimane il trasformator puro testato su dati inventati; non riattiva l'acquisizione.

Per i nuovi scenari COT, il cambiamento rispetto a circa una settimana prima
include ora data di osservazione precedente, istante di rilascio precedente e
distanza in giorni, tutti null se manca una riga di confronto valida. Non cambia
la selezione del precedente (5–9 giorni, più vicino a sette). Gli snapshot
già pubblicati rimangono invariati.

## Verifica e limiti

Il comando `python scripts/check_point_in_time.py` verifica solo la struttura del
catalogo, calendari e casi sintetici; non apre i dati storici. I test sintetici della
correzione coprono risposta parziale, revisione, metadati Polymarket, calendario e
festività, quarantena e confronto COT. Non sono stati verificati con questo
intervento i valori nei dataset reali, i diritti dei vendor, dati non osservati,
lo storico privato Deribit o la ricostruzione dei vintage. Lo stato di completezza
del precedente archivio Deribit rimane da riconciliare in una sede autorizzata.
