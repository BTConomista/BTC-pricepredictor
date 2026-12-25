# Registro prospettico delle osservazioni macro originali

**Versione primary-macro-observation-v1 — solo audit prospettico.** Non
è un backtest, non autorizza addestramento o promozione dei modelli e non
cambia touch-v1.0, la raccolta quotidiana numerica o il branch principale.

Il problema: dopo una revisione, una tabella con il valore più recente
può far sembrare che quel valore fosse noto mesi prima. Un calendario
di pubblicazione da solo non risolve il problema: occorre conservare
il contenuto della versione, le sue evidenze e il primo istante in
cui era utilizzabile dal processo di ricerca.

## Contratto

- Gli artefatti originali sono immutabili. Ogni registrazione approva
  *esattamente* percorso, commit, SHA-256, Git blob, fonte, misura,
  unità, periodo, frequenza, versione e URL originale. Il chiamante
  deve fornire il digest del registro da una decisione indipendentemente
  verificata. Una URL pubblica o uno stato PIT non è una licenza.
- Un registro successivo può soltanto aggiungere artefatti a quelli
  già approvati: verificare con `verify_registry_extension` i due digest
  e la conservazione dei record precedenti. Le nuove registrazioni
  non si possono retrodatare. Conservare ogni versione del registro
  e il suo digest in un commit distinto.
- Tempi in UTC e separati: rilascio (data e ora, se nota), cattura,
  disponibilità dichiarata, verifica, limite superiore della prima
  osservazione pubblica del ref e dei blob, registrazione del permesso.
  La disponibilità operativa è il massimo di questi tempi. Non
  dedurre il momento di un push dal solo timestamp del commit.
  Se l'ora di rilascio è ignota, tenerla nulla; la cattura effettiva
  comprovata e le verifiche successive sono il limite prudente.
  La registrazione di oggi non trasforma una ricerca di oggi in
  una decisione di ieri.
- Identità: fonte, serie, unità, frequenza esplicita, periodo. In
  particolare PCE m/m e y/y sono due misure distinte; un dato
  trimestrale annualizzato non è una variazione mensile. Non fondere
  con FRED o con un indice di livello con lo stesso nome.
- La vista seleziona il periodo di riferimento più recente disponibile
  a quell'istante (o il periodo esplicito richiesto); all'interno
  del periodo seleziona il rilascio più recente già noto. La revisione
  di un vecchio mese non sostituisce un nuovo mese. Una ricattura più
  tardiva della medesima versione non sovrascrive una revisione
  successiva. Duplicati esatti conservano il primo limite di
  disponibilità; conflitti di versione allo stesso istante e ordine
  intragiornaliero ambiguo bloccano la ricostruzione.
- I lag sono di calendario, non posizione della riga: mensili,
  trimestrali, giornalieri e settimane di riferimento con fine sabato.
  Se il periodo non è disponibile il valore è nullo; non si prende
  il precedente per comodità. L'età massima della pubblicazione e
  del periodo più recente sono scelte obbligatorie del chiamante;
  una serie vecchia è marcata stale, non riempita indefinitamente.
- Solo osservazioni effettive. Una stima precedente riportata nella
  nuova pubblicazione (`previous_estimate_value`) è un confronto
  testuale, non un vintage registrato alla data precedente. Niente
  previsioni, consenso, sorpresa macro, stime implicite o addestramento
  sotto questa autorizzazione. Questi richiederebbero contratti diversi
  con la propria disponibilità effettiva. I valori sono stringhe
  decimali finite, senza arrotondamento a float.

## Primo controllo su artefatti già pubblicati

Due rapporti di fonti dirette già verificati nelle raccolte numeriche:
- [24/12](https://github.com/BTConomista/BTC-pricepredictor/blob/e37c7df86194639fe74f0e0d9e69f9a994dfd883/reports/data-publications/primary-macro-2026-12-24.json),
  12 osservazioni, ref e blob pubblici verificati entro 07:50:26.072 UTC.
- [25/12](https://github.com/BTConomista/BTC-pricepredictor/blob/c9ab59cff688370b1e269c9f75dfa1bca9b323ec/reports/data-publications/primary-macro-2026-12-25.json),
  10 osservazioni, ref e blob pubblici verificati entro 07:58:43 UTC.

Il [registro congelato](registry-2026-12-25.json) approva solo queste
estrazioni originali, per ricerca non commerciale derivata; le fonti
BEA, EIA, Census/HUD hanno già la loro attribuzione e la prova dei
diritti nelle pubblicazioni precedenti e nell'audit delle fonti.
Il rapporto EIA con giorno ma senza ora di rilascio non riceve
un'ora inventata. I valori restano nei report originali sui ref
indicati: non vengono copiati nelle nuove registrazioni.
Conteggio verificato [audit](audit-2026-12-25.json): 22 versioni
(9 BEA, 6 EIA, 3 Census, 4 Census/HUD), 22 chiavi distinte
fonte/serie/unità/frequenza. I dati sono stati registrati alle
19:41:16.303359 UTC del 25 dicembre per questa nuova vista. Prima
di quell'istante la vista non dichiara alcun record disponibile
(0 alle 08:00 UTC); dopo, 22 risultano registrati. Questo non
nega che i report fossero pubblici prima: rappresenta lo scopo
operativo ristretto del nuovo registro, non una certificazione di
tutto ciò che un investitore conosceva allora. Non sarà utilizzato
dai modelli finché non sarà provata e congelata una specifica
separata e valida fuori campione.

## Riproduzione

Preparare in una directory isolata i due report originali scaricati
dai ref sopra, mantenendo esattamente il percorso e i byte. Non
eseguire downloader del repository. L'operatore deve verificare
anche il ref/blob e la reale prova dell'osservazione pubblica; il
programma non effettua richieste esterne e la verifica del digest
non autentica da sola la licenza o il momento di pubblicazione.

```sh
python scripts/primary_macro_vintage.py --root /staging \
  --registry analysis/primary-macro-vintage/registry-2026-12-25.json \
  --registry-sha256 39ab2ce26a800c7bd18ce93ce4185b3e840b2880f93170ed6734a63409f40259 \
  --as-of 2026-12-25T19:41:17Z audit
```

Per una vista delle osservazioni, sostituire `audit` con `query`
e specificare esattamente `--source`, `--series`, `--unit`,
`--frequency`, `--max-release-age-days`, `--max-period-age-days`;
facoltativi `--period` e `--lag` (ripetibile). Gli istanti futuri
non sono query operative valide. Il programma non restituisce
feature dei modelli né segnali di trading.

16 prove sintetiche offline passate: orologi, revisioni e ricatture,
unità, lags mancanti, limite di età, conflitti, ora sconosciuta, hash,
approvazione, cronologia, estensione immutabile e input ostili.
Controllo dei 22 record esistenti solo per schema, provenienza e
tempo; nessuna selezione sui loro valori, nessun accesso all'holdout
per addestramento o tuning, nessuna nuova previsione. La routine
numerica sul branch principale continua senza modifiche. I nuovi
report potranno essere registrati in estensioni separatamente
verificate, conservando questa versione ed esplicitando eventuali
misure non approvate.
