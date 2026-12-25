# Archivio immutabile e compatto: touch-gzip-v1

Il formato di trasporto non cambia touch-v1.0, l'evento, il modello FREQ, il
manifest di cattura, la specifica congelata o il digest delle previsioni.
La prima previsione (26 dicembre 2026) resta nel suo JSON originale.
Per i nuovi giorni, il JSON canonico completo può essere pubblicato in gzip
con un manifest separato. La tabella Markdown leggibile resta invariata.

## File e flusso

- `forecasts/touch-v1.0/AAAA-MM-GG.json`: formato storico o fallback.
- `forecasts/touch-v1.0/AAAA-MM-GG.json.gz`: byte gzip (livello 9, mtime zero).
- `archive-manifests/touch-v1.0/AAAA-MM-GG.json`: versione, giorno di inizio,
  ID della previsione, dimensioni e SHA-256 dei byte originali e compressi.
- `captures/touch-v1.0/AAAA-MM-GG.json` e
  `summaries/touch-v1.0/AAAA-MM-GG.md`: sempre pubblicati separatamente.

Verificare il ramo, i blob e l'istante effettivo della pubblicazione completa
prima dell'inizio della finestra. Non ricreare una previsione già pubblicata
in uno dei due formati. Non convertire retroattivamente vecchi file.

Dopo il normale comando forecast, creare una directory temporanea nuova:
```sh
python scripts/live_touch_archive.py pack \
  --source /staging/analysis/live-touch/forecasts/touch-v1.0/AAAA-MM-GG.json \
  --dest /staging/packed
python scripts/live_touch_archive.py restore \
  --archive /staging/packed --dest /staging/roundtrip
```
Confrontare il JSON ripristinato byte per byte con l'originale. Pubblicare
gzip e manifest nello stesso commit, con cattura e sommario; il manifest è
obbligatorio e non sostituisce la verifica dell'origine o dell'orario.
Se il trasporto non è disponibile, pubblicare il JSON canonico non compresso
insieme ai consueti file, senza inventare una seconda emissione.

Per valutare e riconciliare: scaricare l'inventario completo dei forecast e
dei manifest di un ref immutabile, verificare i blob remoti e la pubblicazione
prima dello start. Ricostruire in una nuova directory isolata:
```sh
python scripts/live_touch_archive.py restore \
  --archive /checkout/analysis/live-touch --dest /staging/evaluation
```
Copiare nella directory di valutazione gli esiti JSON immutabili esistenti,
verificati separatamente; eseguire score, coverage e weekly sulla directory
di valutazione. Pubblicare solo i nuovi esiti/report, non i forecast
ripristinati. Il digest semantico rimane quello del JSON canonico congelato.
Non interpretare l'assenza del JSON in chiaro come assenza di una previsione.

Il ripristino fallisce su file mancanti o manifest orfani, identità/giorno
incoerenti, byte alterati, gzip troncato o concatenato, JSON non canonico,
file inattesi o symlink. Un giorno presente in entrambi i formati è un solo
record, accettato soltanto se i byte originali coincidono. Dimensione massima
2 MiB per JSON o gzip, 8 KiB per manifest; non estrarre un archivio non
verificato. Il comando produce una nuova directory, non sovrascrive i file.

## Verifica 25 dicembre 2026

Dry-run sul primo snapshot già pubblicato, senza generare nuove previsioni:
451.217 byte originali, 43.339 byte gzip + 410 byte manifest (circa 90,3%
in meno per il JSON, senza contare i file di cattura e sommario). SHA-256
originale e ripristinato identico:
`bbc6e23b430935756e8b1a8ab24b252a1cb07aa753476724457f49c5f5d8664e`.
La riconciliazione del ripristino ha zero finestre maturate, zero mancanti,
zero record invalidi. Nessun dato futuro consultato. Venti test sintetici
integrati passati (7 nuovi, 8 touch, 5 coverage). Nessun cambiamento del
modello né prova addizionale di capacità predittiva.
