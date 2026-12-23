# Protocollo dei backtest

## Errata tecnica e prerequisiti per riavvio (23/12/2026)

Le sezioni seguenti sono il protocollo **storico**, conservato per riproducibilità.
I risultati pubblicati sono pre-correzione e non confermati. Le regole/parametri
non sono stati selezionati nuovamente dai risultati visti. L'holdout storico
non è stato aperto per questa correzione; altri studi descrittivi del repository
hanno però usato il cutoff 11/12/2025, diverso dall'08/12/2025. Non si può
dichiarare che il progetto non abbia mai letto quelle osservazioni. La conferma
più pulita richiede predizioni prospettiche con specifica congelata prima
dell'emissione, archiviate immutabilmente e valutate solo a target chiuso.

- **Diritti e disponibilità.** Il runner non apre i dati storici del repository,
  le fonti FRED/ALFRED/Yahoo, Binance, Blockchain.com, CoinMetrics, DefiLlama,
  CMC o qualsiasi altra fonte esterna senza export esplicitamente autorizzato
  e separato dall'holdout. Lo stato PIT del catalogo non è prova di diritti o
  vintage. Per OHLCV serve un export fisicamente pre-cutoff (barre chiuse),
  verificato per provenienza e riuso e registrato con digest SHA256 e nota/URL
  della verifica. Il registro inizialmente è vuoto: il comando reale interrompe
  l'esecuzione prima di leggere dati. Non sostituire i file con proxy o dati
  sintetici per far passare il gate. Non si crea un output reale finché mancano
  gli input; i risultati storici non sono sovrascritti.
- **Ritardo.** Stress di 24 ore = sei barre 4h o una barra 1d; prezzi open
  all'orario esatto. Le barre UTC devono essere contigue, senza duplicati e
  con OHLCV validi; nessun compattamento di osservazioni mancanti. Confronto
  base/stress a parità di date. Posizioni mancanti dopo warmup non sono flat:
  la regola non è valutabile se la finestra risulta discontinua.
- **Funding/liquidità.** Nessun RRP o funding mancante viene sostituito con zero.
  La simulazione perpetua resta sospesa: non è lecito usare spot BTC/USD
  Bitstamp assieme a funding Binance BTCUSDT. Occorrono prezzi, valuta, orari
  di pagamento e rate effettive dello stesso strumento, diritti e copertura.
  Il trasferimento Yahoo è sospeso; gli asset esterni non entrano nel modello.
- **Ridge.** Purge con timestamp (target noto a t+h+1 giorni UTC), scaler
  stimato unicamente sul training interno per scegliere lambda; rifit scaler
  e regressione su tutto il training temporale eleggibile solo dopo selezione.
- **HAR.** Esperimento autonomo, non condizionato al complete-case delle
  feature esterne. Decisione alla chiusura UTC t, target log RV annualizzata
  sui sette rendimenti close-to-close da t+1 a t+8 (r_t+2,...,r_t+8),
  con dati giornalieri consecutivi; benchmark persistenza = log RV degli
  ultimi sette rendimenti noti al close t. Stesse date per HAR/baseline,
  R² relativo, MAE e RMSE. Separatamente, confronto campione abbinato
  HAR e HAR+livelli; aggiungere altri blocchi solo dopo verifica degli export.
  Non equivale a previsione direzionale o del prezzo terminale. Nessun
  p-value Clark-West per la persistenza non-nested. L'eventuale inferenza
  deve considerare sovrapposizione degli orizzonti.
- **Livelli.** Tocchi senza intera finestra prospettica esclusi in entrambi i
  casi (anche rottura immediata); decade dei numeri tondi attiva a partire dal
  close precedente, non dal futuro ultimo ritorno. Volume profile mensile
  solo se tutte le ore UTC del mese sono presenti.
- **Benchmark.** Esposizione costante misurata sul medesimo timeframe,
  intervallo, rendimento e costo, non da date/frequenza diverse.
- **Verifica.** `python scripts/run_backtests.py --synthetic-smoke` non legge
  dati reali né rigenera report. I test sintetici controllano le convenzioni.
  Per un esperimento reale serviranno export approvati e nuovi risultati in
  una directory esterna esplicita, senza aprire l'holdout. La modalità
  `--har-only --training-dir ... --output-dir ...` richiede un solo export
  daily BTC/USD approvato e produce predizioni storiche con date target e
  metriche HAR/persistenza, senza altri blocchi. I grafici del report completo
  richiedono un output nuovo e completo, mai quello storico.
- Prossimo protocollo di ricerca: [proposte v2](backtest_proposte_v2.md).

### Protocollo originale (prima dell'audit)


Scritto e committato **prima** di eseguire qualunque backtest. Regole, parametri e soglie qui sotto non si toccano dopo aver visto i risultati.

## Dati

- **Prezzo**: Bitstamp BTC/USD, 1d e 4h. Valutazione dal 01/01/2014; gli anni 2011-2013 servono solo a inizializzare gli indicatori.
- **Dati esterni**: solo tramite `load_pit()` e `asof()`, cioè dal momento in cui erano pubblicati. CPI e M2 usano le versioni dell'epoca (ALFRED).
- **Serie riviste o ricostruite a posteriori** (MVRV, stablecoin, flussi exchange, dominance): provate, ma marcate "esplorativa".
- **Holdout**: dall'**08/12/2025** in poi non si legge niente. La data è fissa. Si apre una volta sola, su regole già scelte.

## Esecuzione

- Decisione alla chiusura della candela, esecuzione all'apertura successiva.
- Posizione 0 o 1 (spot, senza leva). Fuori dal mercato si guadagna zero.
- Costo 0,15% per lato; prova di stress a 0,30% e con un giorno di ritardo.

## Cosa si prova

1. **Regole su BTC**: trend, momentum e mean reversion, volume e volatilità, candele, supporti e resistenze, 4h, altri asset, macro, derivati, on-chain e sentiment, calendario, placebo, combinazioni. Parametri standard, nessuna ottimizzazione. Per gli altri asset il segno atteso viene dalla teoria.
2. **Event study sui livelli**: 14 tipi di supporto e resistenza contro livelli finti, su 1d e 4h.
3. **Modello multi-variabile** walk-forward a 1 e 7 giorni, aggiungendo un blocco alla volta, più la volatilità a 7 giorni.
4. **Robustezza**: lunghezza delle medie, scelta annuale della regola migliore usando solo il passato, stesse regole su 19 altri asset, exchange e costi diversi, long/short con funding.

## Come si giudica

- La misura è l'**alpha di timing**: rendimento della strategia meno quello di una posizione costante con la stessa esposizione media.
- **p**: quota di spostamenti circolari delle posizioni che fanno altrettanto bene.
- **p corretto (FWER)**: probabilità che almeno una di tutte le regole provate faccia così bene per caso.
- **Stabile** = alpha positivo in tutti i periodi disponibili (2014-19, 2020-23, 2024-25), con costi doppi e con un giorno di ritardo.
- Verdetti:
  - **supera**: p corretto < 0,05 e stabile;
  - **indizio**: falsi positivi attesi (q) < 10% e stabile;
  - **no**: tutto il resto.
- Livelli: conta la differenza tra livelli veri e finti, con correzione di Holm.
