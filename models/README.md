# Quattro modelli sperimentali BTC/USD

Implementazioni autonome, ispirate ai tipi di modello elencati in
[fonti del video](../reports/btc-price-model-sources.md). Non replicano i coefficienti, i dati o le bande di Bitbo.
Ogni file in `snapshots/` è datato per l'ultima chiusura UTC disponibile, ma
`issued_at_utc` è il momento in cui è stato realmente prodotto. Gli orizzonti di
1, 7 e 30 giorni sono riferiti alla chiusura della data base, non al momento preciso dell'emissione.
Per un test a 24 ore esatte servirebbe una regola separata con un prezzo d'ingresso all'ora di emissione.
Le curve di lungo periodo sono **livelli impliciti**, non aspettative affidabili per la prossima chiusura.
Il modello HPR ha soltanto quattro osservazioni di calibrazione. Nessun backtest o vantaggio predittivo è dimostrato.

- **Power Law**: regressione log-log del prezzo di chiusura sul tempo in giorni dal genesis; usa tutte le chiusure ammesse fino alla data base.
- **Stock-to-Flow**: stima dello stock come capitalizzazione di mercato / stessa chiusura USD; flow = emissione netta degli ultimi 365 giorni di calendario. Regressione log-log del prezzo sul rapporto. Alle scadenze la previsione è **condizionata a rapporto invariato**: non è una proiezione dell'emissione futura.
- **Rainbow HPR**: regressione log-log del prezzo sul tempo dal genesis con le sole chiusure nelle date UTC degli halving. Bande puramente illustrative pari a metà e al doppio della stima, non intervalli di confidenza. Le date sono verificabili nel [documento SEC sul protocollo](https://www.sec.gov/Archives/edgar/data/2031069/000121390025091390/ea0258697-424b3_hashdex.htm).
- **Cycle Repeat**: scenario con ritardo fisso di 1.461 giorni. Alla chiusura di oggi si applicano i rendimenti osservati agli stessi orizzonti partendo dalla data analogica; non si scelgono a posteriori massimi e minimi.
- **Confronto**: baseline a prezzo invariato, stessa chiusura base per tutti. Le valutazioni future devono usare le fotografie già salvate, non ricalibrare le serie dopo aver osservato l'esito.

## Input e aggiornamento

Dati [Explore21](https://charts.explore21.com/data), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) con attribuzione. La chiusura BTC/USD proviene dal mercato Bitstamp, non è un prezzo composito o BTC/USDT. I dati on-chain provengono dal nodo Explore21. I CSV sorgente non vengono rispecchiati nel repository: qui pubblichiamo soltanto le elaborazioni di ricerca con un riferimento al prezzo base e l'attribuzione accanto ai valori. Non si amplia il perimetro di riuso dei feed proprietari. Gli hash descrivono gli input ricevuti, non provano che quelle versioni esistessero prima della cattura.

Da questa directory, con Python 3 e curl:

```sh
set -eu
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for metric in bitcoin-price bitcoin-realized-cap bitcoin-puell-multiple; do
  curl -fsS --max-time 30 "https://charts.explore21.com/data/$metric.csv" -o "$tmp/$metric.csv"
done
python run.py --input-dir "$tmp" --out snapshots
python -m unittest -v
```

**Dal 1° gennaio 2027 lo storico completo di Explore21 richiede una chiave gratuita** ([annuncio](https://charts.explore21.com/data)): senza chiave restano solo gli ultimi valori. Non è confermato se la regola varrà anche per i CSV usati qui sopra. Se il download fallisce, serve la chiave: il calcolo ha bisogno di tutta la storia e non va sostituito con un'altra fonte di prezzo senza cambiare `model_version`.

Al calcolo entrano solo giorni precedenti al giorno UTC corrente. Se manca la più recente
chiusura o un input indispensabile, il comando fallisce invece di riutilizzare dati obsoleti
o scrivere un file di valori inventati. Un file giornaliero esistente non si sovrascrive.
