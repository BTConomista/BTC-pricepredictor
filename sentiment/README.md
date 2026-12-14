# Archivio del sentiment

Una traccia citabile di ciò che si sapeva su mercati, macro e politica a una certa data. Non costituisce una previsione, non assegna un punteggio ai ticker per i quali non c'è una fonte e non sostituisce le serie numeriche del repo.

- **`daily/YYYY/MM/DD.json`**: giornata UTC chiusa, con fonti, orari, verifiche e lacune. La raccolta può avvenire il mattino dopo. Prima cattura e ora della notizia sono campi distinti. I dati raccolti dopo il cutoff decisionale sono inutilizzabili per una simulazione a quel cutoff.
- **`pilot/`**: primo snapshot intraday, volutamente parziale. **`backfill/`**: ricostruzioni storiche, con evidenza di data/versione e limiti espliciti. Non fingono di essere state raccolte in passato.
- **Inventario**: unione dei CSV dell'albero Git effettivo e dei cataloghi. Il pilota ha 1.243 percorsi, 382 entità di verifica. I timeframe che dipendono dallo stesso input ereditano il suo stato; i diagnostici restano identificati come tali. Contesto paese o di settore non equivale a verifica diretta del singolo titolo. I nomi e la borsa vanno disambiguati prima di attribuire notizie ai ticker.
- **Copertura**: `checked_with_signal`, `checked_no_signal` (nei canali controllati, non assenza universale di notizie), `not_checked`, `source_unavailable`. Le assenze non sono zero né neutralità. Per notizie pertinenti a una famiglia soltanto, annotare il contesto senza moltiplicare il segnale.
- **Segnali**: fatti osservati, aspettative con orizzonte e attribuzione, indicatori con unità e fornitore, comunicati di politica USA, UE e Giappone. Un sondaggio, una quotazione implicita e una proiezione della banca centrale non sono intercambiabili. Conservare solo dati ripubblicabili, link e brevi sintesi originali: niente articoli riprodotti o archivi grezzi. L'indice Alternative.me riguarda Bitcoin, non ogni criptovaluta o titolo azionario. La sospensione del download automatico Yahoo resta in vigore.

Il task esterno pubblica le sole aggiunte sotto `sentiment/` sul branch attivo. Non è un workflow GitHub Actions e non pubblica le copie private dei dati macro. In caso di rettifica, aggiungere una versione con ora di cattura e non riscrivere il primo snapshot.

## Costruire e controllare il registro

Passare al comando albero GitHub ricorsivo non troncato e cataloghi acquisiti al medesimo commit. I file input `signals.json` e `reviews.json` sono rispettivamente una lista di segnali e un oggetto indicizzato per entità. Il programma valida struttura, associazioni e tempo; non scarica notizie e non verifica in autonomia che una fonte sia attendibile. Non racchiudere un giorno storico in una falsa osservazione live.

```sh
python3 sentiment/build_ledger.py --tree tree.json \
  --catalog data/external/catalog.csv --timeframes data/external/timeframes/catalog.csv \
  --date YYYY-MM-DD --cutoff YYYY-MM-DDTHH:MM:SSZ --commit SHA40 \
  --signals signals.json --reviews reviews.json --output sentiment/daily/YYYY/MM/DD.json
(cd sentiment && python3 -m unittest -q)
```

Per ricostruzioni, usare `--mode backfill`, output separato e compilare `vintage_evidence`. Se la fonte non fornisce un orario di pubblicazione affidabile, segnalarne la precisione e usare un limite conservativo; non inventare mezzanotte come ora di pubblicazione. Conservare il cutoff della cattura e la data della fonte come campi distinti. Il [pilota](pilot/2026-12-14.md) copre solo i canali dichiarati.
