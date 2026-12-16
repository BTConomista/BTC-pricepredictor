# Scenari separati per mercato

Questo archivio conserva segnali con fonte, data e orizzonte per ciascun mercato. Non cambia né alimenta i modelli in `models/` e non produce previsioni direzionali, probabilità o segnali di acquisto. L'archivio [sentiment](../sentiment/README.md) resta separato: quello registra notizie, opinioni e contesto; qui registriamo dati e misure. Gli snapshot nuovi non riscrivono i precedenti. Il nome del file è la **data UTC di cattura**, non la data della seduta o l'ora di prima pubblicazione.

## Prima pubblicazione: 16 dicembre 2026

[Snapshot verificato](snapshots/2026-12-16.json). I dati CFTC si riferiscono alle posizioni dell'**8 dicembre**, pubblicate l'**11 dicembre alle 20:30 UTC** secondo il [calendario CFTC](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm). Il 16 dicembre è la data in cui questo archivio li ha registrati, non una nuova uscita CFTC.

| Mercato | Misura pubblicata | Valore iniziale | Cosa non è |
| --- | --- | ---: | --- |
| Nasdaq-100 | CFTC, futures E-mini 209742, leveraged funds | −830 contratti netti, circa −0,28% dell'open interest | Non Nasdaq Composite, prezzo NDX né VXN |
| S&P 500 | CFTC, futures E-mini 13874A, leveraged funds | −228.878, circa −10,61% | Non indice cash, prezzo SPX né VIX |
| Oro | CFTC, futures COMEX 088691, managed money | +98.851, circa +28,04% | Non prezzo spot o curva per scadenze |
| Argento | CFTC, futures COMEX 084691, managed money | −3.400, circa −2,97% | Non prezzo spot o curva per scadenze |
| Elettricità Texas | EIA-930, balancing authority ERCO, previsione e domanda riferita per ora | 48 ore con previsione di carico nei due giorni locali 14–15 dicembre; 24 ore con consuntivo al momento della cattura | Sono MW, non prezzi ERCOT in USD/MWh |

`net_contracts = long - short` e `net_over_open_interest_pct = 100 × net_contracts / open_interest`. Sono posizioni di categorie diverse, non aspettative uniformi: non confrontare il segno con una probabilità di rialzo o il saldo con l'esposizione complessiva a un indice. La variazione rispetto alla settimana precedente è in **punti percentuali**, riportata solo quando la riga precedente è vicina. Le fonti primarie sono [CFTC, Financial Traders Futures Only](https://www.cftc.gov/dea/futures/financial_lf.htm) e [Disaggregated Futures Only](https://www.cftc.gov/dea/futures/other_lf.htm); attribuzione CFTC e [politica per i dati pubblici](https://www.cftc.gov/WebPolicy/index.htm). La copia repo usata è fissata nello snapshot; i valori iniziali sono stati confrontati con le fonti originali. Una rilettura giornaliera della stessa riga resta la stessa pubblicazione settimanale. Se CFTC cambia orari o frequenza, seguire il calendario reale, non la regola “martedì = pubblicazione”.

Per il Texas, [EIA-930](https://www.eia.gov/electricity/930-content/about.html) distingue la previsione di domanda del giorno prima dalla domanda riferita, entrambe in MW. Il file semestrale consolidato è riutilizzabile secondo le [condizioni EIA](https://www.eia.gov/about/copyrights_reuse.php), limitatamente ai campi ufficiali ERCO utilizzati, e non prova quando il dato fosse effettivamente disponibile in passato. Il primo snapshot è **retrospettivo**: zero ore erano ancora future al momento della cattura. Il 14 dicembre sono confrontabili 24 coppie (errore assoluto medio descrittivo di 360,04 MW); per il 15 il consuntivo non era nel file e non è stato imputato. L'errore non convalida la previsione in tempo reale. Salviamo data operativa in America/Chicago, inizio/fine ora UTC e momento di cattura. Giorni di cambio orario possono durare 23 o 25 ore.

## Limiti incontrati e verifica futura

| Dato desiderato | Limite attuale | Verifica e condizione per attivarlo |
| --- | --- | --- |
| Nasdaq-100 e S&P 500: chiusure, trend, stagionalità | Non abbiamo verificato per le serie degli indici il diritto di acquisizione automatica e riuso nel repo pubblico. Non accediamo a Yahoo/FRED in questo progetto per aggirarlo. | Cercare un fornitore diretto/licenziato, con storia aggiustata quando pertinente, calendario di seduta, unità, licenza e orario originario. Solo allora calcolare media mobile, rendimenti/volatilità realizzata e stagionalità di singoli periodi con test fuori campione. Una quota ETF è un proxy distinto. [SEC N-PORT](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) può offrire rendimenti mensili ufficiali di SPY/QQQ, con ritardo di pubblicazione: non è una serie di chiusure e non va usato prima del deposito. |
| VIX e VXN | Visualizzabili, ma [termini Cboe](https://www.cboe.com/terms) non costituiscono un'autorizzazione per estrazione, conservazione, elaborazione e redistribuzione **in questo uso**. | Verificare licenza esatta per fonte, dati derivati e ricerca pubblica prima di attivare. Separare VIX (S&P 500) e VXN (Nasdaq-100); la volatilità implicita descrive ampiezza, non direzione. |
| Oro e argento: curve COMEX, CVOL, benchmark spot | [CME Group](https://www.cmegroup.com/trading/market-data-explanation-disclaimer.html) limita l'uso dei dati, compresi quelli per AI/ML; [accesso ai settlement](https://www.cmegroup.com/articles/faqs/access-to-cme-group-settlement-data-faq.html) e [LBMA/ICE](https://www.lbma.org.uk/prices-and-data/lbma-precious-metal-prices) hanno condizioni proprie. Una quotazione pubblica non è permesso per la pipeline. | Verificare licenza esplicita per scadenze/settlement e uso pubblico con metadati di contratto e valuta. Se autorizzato, salvare scadenze fisse e spread, mai trasformarli automaticamente in target spot. Nessun dato grezzo o curva non autorizzata è stato scaricato per questo archivio. |
| ERCOT: prezzi day-ahead e real-time | I [termini ERCOT](https://www.ercot.com/help/terms) consentono il riuso dei dati grezzi pubblici in analisi nei limiti indicati; è un problema di accesso, non una licenza negata. Test dei collegamenti pubblici per il download: HTTP 403 nell'ambiente di raccolta. L'[API del report DAM, NP4-190-CD](https://www.ercot.com/mp/data-products/data-product-details?id=NP4-190-CD) richiede accesso autenticato. Nessuna registrazione, workaround o prezzo sintetico. | Ricontrollare se il download pubblico del report torna disponibile oppure usare l'API ufficiale con accesso autorizzato. Avviare con un hub esplicito, es. HB_NORTH, USD/MWh e gestione DST. Affiancare il corrispondente real-time, aggregando gli intervalli solo se completi, e calcolare gli scarti a parità di hub e ora. Verificare ora di pubblicazione e preservare la prima cattura. |
| EIA-930: domanda ERCO con vintage realmente prospettico | Il file semestrale può aggiornarsi tardi e contenere correzioni; il primo prelievo non dimostra l'orario originale. | Cercare un endpoint EIA ufficiale con pubblicazione e storico delle versioni; fino ad allora registrare come prospettiche solo le ore che non erano ancora iniziate al momento di cattura verificato. Domanda e prezzo rimangono distinti. |
| Tutti gli altri asset già nel repo | Non ancora inclusi in questo pilota; alcuni non hanno un modello o dati legalmente ripubblicabili. | In ordine: altre serie CFTC identificate con contratto esatto (es. dollaro, valute ed energia), poi asset con storico autorizzato. Inventariare ogni asset dalle fonti del repo; indicare cosa è disponibile, misurato come proxy, non verificato o non pubblicabile. Non riempire i mancanti con zero, duplicare il segnale di un settore su tutti i titoli né cambiare i modelli BTC. |

Rivalutare i blocchi di accesso/licenza al massimo settimanalmente o quando arriva un cambiamento verificabile. Tenere traccia di data, fonte e cambiamento effettivo; niente acquisti, credenziali nei commit, download non autorizzati o iscrizioni automatiche.

## Riproduzione e controlli

Conservare localmente i quattro CSV CFTC del branch verificato (`data/external/cftc/cot_{nasdaq_mini,sp500_emini,gold,silver}.csv`) e il [file EIA-930 semestrale pertinente](https://www.eia.gov/electricity/gridmonitor/dashboard/electric_overview/US48/US48). Stabilire la data ufficiale delle posizioni CFTC dal Report Futures Only e dal calendario prima dell'esecuzione; se una nuova riga non è stata verificata, non trattarla come attuale. Le quattro misure non sono una storia di prezzi. Il comando usa Python standard e non accede alla rete:

```sh
(cd market-scenarios && python -m unittest -v)
python market-scenarios/build.py --inputs /tmp/scenario-inputs --out /tmp/market-scenario-output \
  --eia-csv /tmp/scenario-inputs/eia930.csv --eia-url https://www.eia.gov/electricity/930-content/about.html \
  --cftc-confirmed-day YYYY-MM-DD --repo-sha SHA40
```

Gli output JSON contengono provenienza, orizzonte osservato e risultati mancanti. Una fonte bloccata non blocca le altre; se non c'è alcun dato verificato, nessun file viene scritto. Pubblicare solo nuovi snapshot già controllati, con aggiornamento non forzato sul branch attivo. I dataset grezzi non fanno parte del commit. Niente correlazioni o regressioni con Bitcoin in questa fase.

## Estensioni

Vedi [futures, aspettative e nuove schede Treasury/FX/energia](futures-and-expectations.md).
