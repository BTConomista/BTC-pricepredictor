# Controllo delle serie Fed Board — 15 dicembre 2026

Verifica di `data/external/fed_board/` sul [commit `0998cb9`](https://github.com/BTConomista/BTC-pricepredictor/commit/0998cb9bd120aa307b3c564b969374fbda38b86b). Confrontate 154 osservazioni recenti su 32 serie: nessuna differenza nei valori della finestra verificata e nessun periodo più recente da aggiungere. La verifica non certifica l'intero storico.

| Fonte primaria | Serie | Finestra verificata | Esito |
|---|---:|---|---|
| [H.6, 24 novembre 2026](https://www.federalreserve.gov/releases/h6/20261124/) | 3 | giugno–ottobre 2026 (M1 e M2 destagionalizzati, M2 non destagionalizzato) | 15 valori coincidono |
| [H.10, 14 dicembre 2026](https://www.federalreserve.gov/releases/h10/20261214/) | 26 | 7–11 dicembre 2026 (23 cambi e 3 indici) | 130 valori coincidono |
| [G.5, ultimo comunicato verificato: 8 dicembre 2026](https://www.federalreserve.gov/releases/g5/current/) | 3 | settembre–novembre 2026 (indici Broad, AFE ed EME) | 9 valori coincidono |

## Disponibilità e aggiornamenti

- Le date di osservazione non sono le date di disponibilità. Il G.5 di novembre reca l'8 dicembre; i tre CSV riportano il 7 dicembre. Un'eventuale distribuzione anticipata attraverso un altro canale non è stata verificata. Non usare il 7 dicembre come dato certo in un backtest.
- Gli orari H.10 calcolati dal downloader non sono stati verificati riga per riga. I CSV H.6 non sono un archivio di vintage: possono includere revisioni e non attestano la prima pubblicazione dei valori.
- Nel controllo quotidiano confrontare il comunicato originale con l'ultimo periodo in archivio. Registrare nuove uscite e revisioni separatamente, con fonte, periodo, uscita verificata e ora di acquisizione. Se l'ora effettiva non è documentata, usare l'acquisizione come limite conservativo. Nessuna riscrittura dello storico e nessun dato fittizio nei giorni senza pubblicazione.
- L'H.10 contiene cambi di riferimento, non prezzi di chiusura. I dati sono del Federal Reserve Board; si applica il suo [avviso di riuso](https://www.federalreserve.gov/disclaimer.htm). Per questo controllo non si usano FRED o ALFRED.
