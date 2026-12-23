# Protocollo dei backtest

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
