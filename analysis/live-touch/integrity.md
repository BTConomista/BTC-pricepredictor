# Controllo indipendente di integrità e disponibilità — touch-v1.0

Il modello congelato, la specifica, il runner e le previsioni originali rimangono invariati. Il nuovo script `scripts/live_touch_integrity.py` è un controllo secondario offline, **non** un algoritmo predittivo. Usa hash noti per runner, compressore, specifica e manifest di addestramento. È pensato per impedire che un file formalmente leggibile ma incoerente entri nella valutazione.

## Prima della pubblicazione

1. Verificare identità del repo e ref corrente. Verificare che **nessuna** delle due forme (JSON e gzip), né il relativo manifest di archivio, esista già per la nuova data. Mai rigenerare un record.
2. Generare con il runner congelato e copia isolata la previsione canonica, il manifest di cattura e la tabella leggibile; fare pack e ripristino esatto se si usa gzip.
3. Preparare una nuova directory staging con `forecasts/touch-v1.0/AAAA-MM-GG.json` (oppure .json.gz e `archive-manifests/touch-v1.0/AAAA-MM-GG.json`) e `captures/touch-v1.0/AAAA-MM-GG.json`. Non includere ricevute di pubblicazione o record precedenti in staging.
4. Eseguire:

```bash
python scripts/live_touch_integrity.py --root STAGING --pins ROOT_LIVE_TOUCH --staged-day AAAA-MM-GG --current CAPTURE.csv
```

ROOT_LIVE_TOUCH contiene esattamente spec-v1.0.json e training-manifest.json congelati. CAPTURE è il CSV canonico autorizzato e già verificato, con l'hash del manifest. Il check verifica fonte, diritti dichiarati, integrità, contiguità, prezzo d'origine identico all'ultima chiusura, cattura/verifica/emissione, giorno escluso, inizio e fine UTC. Controlla tutti i 7 orizzonti e tutti i livelli esatti, ogni bracket di validazione, la decisione di astensione, conteggi, smoothing FREQ e compatibilità Wilson e monotonia. Non ricalcola da zero la storia: il calcolo originale resta responsabilità del runner congelato. Cambiare l'input richiede una nuova approvazione, non modificare gli hash.

## Dopo la pubblicazione: prova di osservazione

Controllare realmente il ref tramite GitHub **prima** che inizi la finestra, verificando SHA del commit osservato, tree non troncato e tutti i blob del forecast e capture (anche manifest gzip se presente). Verificare anche la tabella e gli altri file previsti dal commit. Non usare l'orario programmato, l'orario del commit autore o la data dei file come prova di pubblicazione.

Salvare una ricevuta canonica append-only in `publication-receipts/touch-v1.0/AAAA-MM-GG.json`, seguendo [l'esempio reale](publication-receipts/touch-v1.0/2026-12-26.json). Campi: schema, repository, repository_id, ref, method, observed_head, tree_sha, forecast_id, forecast_sha256, artifacts (mappa path completi nel repo → Git blob SHA, in ordine canonico), observed_at_utc. Usare l'ora effettiva **dopo** la verifica del ref e dei blob. Per costruire artifacts: `live_touch_integrity.artifact(local_root, day, canonical_forecast_bytes)` e confrontarla con la tree realmente osservata. Salvare la ricevuta in commit separato, non correggere l'emissione già avvenuta; verificare anche questo commit. Preservare il riscontro effettivo nel registro operativo. Se impossibile verificare entro lo start, quella previsione non è eleggibile per valutazione prospettica verificata. Non creare ricevute retrodatate.

Una ricevuta non è un timestamp firmato indipendente: il check locale può verificare coerenza e hash, ma **non** provare che l'autore della ricevuta abbia realmente letto il ref all'ora dichiarata. L'operatore deve conservare il riscontro di lettura e verificarne attendibilità; ricontrollare che il commit/tree indicato esista e che i blob coincidano. Prima ricevuta emessa mediante effettivo riscontro del ref e tree 25 dicembre, prima della finestra del 26 dicembre; il file originale resta identico.

## Prima di score/coverage/weekly

Scaricare al ref fissato tutti i file immutabili verificati, con ricevute, capture, forme miste plain/gzip e rispettivi manifest, outcome e manifest di valutazione. Mantenere il layout originale in una directory isolata. Eseguire:

```bash
python scripts/live_touch_integrity.py --root ARCHIVE --pins ROOT_LIVE_TOUCH
```

Nessuna acquisizione di dati da parte del guard. Rifiuta catture/ricevute mancanti o orfane, doppia forma anche se identica (nessuna seconda emissione), forecast ID duplicati, mismatch temporali o di contenuto. Verifica gli esiti esistenti solo rispetto al loro forecast originale, manifest, extrema dichiarati, esito binario e loss arithmetic. Non si può dimostrare la correttezza degli extrema di una cattura non più disponibile solo con un hash.

Per ogni **nuovo** esito, dopo il controllo, ripristinare l'archivio nel formato plain richiesto dal runner invariato. Usare il runner con l'export OHLC effettivo e manifest di valutazione, solo finestre mature complete. Copiare esclusivamente i nuovi esiti nel layout misto di staging, insieme al manifest canonico `evaluation-captures/touch-v1.0/<outcome_manifest_sha256>.json` e verificare:

```bash
python scripts/live_touch_integrity.py --root ARCHIVE_WITH_NEW_OUTCOMES --pins ROOT_LIVE_TOUCH --evaluation-manifest-sha HASH --evaluation REALIZED.csv
```

Il guard ricalcola dagli OHLC **tutti** gli esiti che fanno riferimento a quel manifest e richiede uguaglianza esatta con il runner, incluso timestamp di scoring già registrato. Fallisce se manifest non collegato ad alcun outcome: non archiviare un manifest senza esito. Se si usano più catture, validare separatamente ogni digest con il relativo CSV (nessun raw pubblicato). Non riscrivere gli esiti precedenti né i manifest. Poi eseguire il coverage e il weekly sul root ripristinato come documentato; il guard non colma finestre mancanti e non sostituisce la riconciliazione della copertura.

## Verifiche

16 test sintetici: 8 nuovi, 8 del runner congelato. Test su sorgente/cattura, emissione tardiva, livelli/target/bracket, riferimento manomesso, archivio doppio e orfani, ricevuta tardiva o incoerente, esiti incompleti o manomessi, ricalcolo OHLC. Dry run sul primo snapshot reale già pubblicato: 1 previsione, 1 ricevuta effettivamente verificata, 0 esiti, nessuna nuova previsione e nessun dato futuro consultato. Il guard è fail-closed, non estende l'uso commerciale delle fonti.
