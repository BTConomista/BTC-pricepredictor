# Quale soglia viene raggiunta per prima? RACE4-v1.0

**25 dicembre 2026: benchmark storico esplorativo completato; nessun nuovo modello operativo.** Il protocollo è stato fissato prima del calcolo ([protocollo](protocollo.md), SHA256 `f7be34e5ea534e029c7b8fcb0fbffe2b0491da1ab1dcf03fa5f4ef6e2a4dac7f`). Il metodo touch-v1.0 quotidiano rimane invariato.

Il problema del V6 era che trasformava in vittorie binarie anche le situazioni in cui nessun livello era stato toccato o in cui entrambi erano stati toccati nella stessa candela giornaliera. La distanza dall'apertura non dimostra l'ordine intraday. RACE4 invece distingue quattro categorie, con censura separata: prima la soglia superiore, prima quella inferiore, entrambe nella prima candela di tocco (ordine ambiguo), nessuna entro l'orizzonte. La candela del giorno d'emissione è esclusa (gap di 1 giorno), come in touch-v1.0. Il risultato non è una probabilità di chiusura del prezzo o una simulazione di rendimento. 

## Risultati
L'intero [risultato verificabile](results.json) contiene 49 celle (7 coppie relative e 7 orizzonti), 2.442 origini walk-forward per cella, tutte dentro l'estratto con cutoff fisico 07/12/2025. I 91 giorni finali non vengono usati come origini complete. Si riportano conteggi delle 4 categorie, Brier multiclass, log score, calibrazione per classe e campione disgiunto. Nessuna osservazione recente del periodo riservato è stata utilizzata per selezione o valutazione.

| Orizzonte | Finestre disgiunte | Celle FREQ4 con supporto minimo / 7 | Brier FREQ4 disgiunto | Brier RECENT730 disgiunto |
|---:|---:|---:|---:|---:|
| 1g | 1.221 | 1 | 0,24657 | 0,24402 |
| 3g | 611 | 1 | 0,40416 | 0,40067 |
| 7g | 306 | 1 | 0,51816 | 0,51148 |
| 14g | 163 | 0 | 0,58236 | 0,57602 |
| 30g | 79 | 0 | 0,56520 | 0,57423 |
| 60g | 41 | 0 | 0,50755 | 0,51251 |
| 90g | 27 | 0 | 0,48506 | 0,53310 |

Brier medi descrittivi sulle 7 celle, non una conferma di significatività; più basso è meglio. Le finestre disgiunte non dimostrano indipendenza. Il campione è stato già studiato in V1-V6; non è una verifica su storia mai vista. RECENT730 sottrae poco errore sul breve e peggiora sul lungo, in particolare a 90 giorni; non viene promosso. Il criterio minimo di tutte le quattro classi è soddisfatto in sole **3 celle su 49**: la coppia -5%/+5% a 1/3/7 giorni. Nemmeno queste sono pronte per dichiarare una probabilità live: serve validazione prospettica indipendente.

Esempio per -10%/+10%, su 27 finestre disgiunte a 90 giorni: 18 superiori-prima, 9 inferiori-prima, 0 ambigue e 0 senza tocco. Non equivale a una probabilità di vincita futura del 67%, proprio perché nessun caso delle altre due classi è presente nel campione disgiunto e il campione è piccolo. L'assenza di un evento in un campione finito non implica probabilità zero. A 7 giorni nella stessa coppia si osservano 78 superiori-prima, 54 inferiori-prima e **174 senza tocco**, su 306 finestre disgiunte; l'assegnazione arbitraria di questi ultimi altererebbe il bersaglio. Non pubblichiamo probabilità di gara correnti quando supporto e validazione mancano. I risultati storici derivati, non una previsione, sono conservati per riproducibilità.

## Riproduzione e test
```sh
python scripts/race_baseline.py --training /esterno/history_usd.csv --manifest analysis/live-touch/training-manifest.json --protocol analysis/backtest-race-v1/protocollo.md --output /esterno/race4-results.json
python -m pytest -q tests/test_race_baseline.py tests/test_live_touch.py
```
Il codice convalida hash del protocollo, manifest, loader e dataset prima del calcolo; non effettua richieste di rete. 8 test sintetici RACE4 + 8 touch-v1.0 passati in copia isolata, rete disabilitata. Verifiche: soglie esatte inclusivamente, censura, ambiguità, gap, assenza di look-ahead, monotonia delle probabilità per categoria assorbente lungo gli orizzonti, probabilità valide, scoring. 1.470 confronti di etichette vettoriali vs classificatore scalare indipendente sull'estratto storico autorizzato, tutti coincidenti. Non si pubblica nessun dato OHLC grezzo.

Fonte: Explore21 [Bitcoin Price](https://charts.explore21.com/bitcoin-price), CC BY 4.0, catturato 25/12/2026, solo risultati derivati per ricerca non commerciale. Nessuna licenza commerciale upstream verificata; nessun uso del dataset per promettere rendimento. 

## Prossimi passi
Implementare sulla base delle nuove categorie un candidato calibrato e una verifica prospettica separata, non addestrare la vecchia gara binaria. Per distinguere l'ordine nella stessa candela serve una fonte intraday che abbia copertura, disponibilità e diritti verificati. Rimangono da correggere il motore C/Python per scoring probabilità limitate, trattamento dei mancanti, e la taratura di falsi segnali con procedure coerenti per mercati simulati (ricalcolo endogeno, dipendenza temporale, selezione identica, correzione multipla). Nessuna gara entrata nel runner quotidiano.
