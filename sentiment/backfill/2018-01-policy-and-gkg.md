# Backfill mirato · gennaio 2018

Tre ancore ufficiali di politica monetaria e due finestre GKG con metadati aperti verificati. Non è un archivio giornaliero, non include tutte le notizie del mese, non trasforma l'universo di ticker 2026 in un universo 2018 e non genera punteggi per giorni mancanti.

| Data evento | Paese/area | Fonte ufficiale e ciò che documenta | Precisione temporale |
|---|---|---|---|
| 23 gennaio 2018 | Giappone | [Banca del Giappone](https://www.boj.or.jp/en/mopo/mpmdeci/state_2018/k180123a.htm): mantenuto il quadro di controllo della curva e il tasso negativo sulle riserve soggette alla policy. | Archivio BoJ: 12:14 JST (03:14 UTC), orario indicato per il comunicato. |
| 25 gennaio 2018 | Area euro | [BCE](https://www.ecb.europa.eu/press/pr/date/2018/html/ecb.mp180125.en.html): tassi ufficiali invariati; prosecuzione del programma di acquisti, indicazioni sui tassi distinte dalla decisione osservata. | Data del comunicato; nessun orario esatto del comunicato assegnato. |
| 31 gennaio 2018 | USA | [Federal Reserve](https://www.federalreserve.gov/newsevents/pressreleases/monetary20180131a.htm): mantenuto il corridoio obiettivo; la dichiarazione indicava ulteriori aggiustamenti graduali attesi, non un calendario certo. | Comunicato per le 14:00 EST (19:00 UTC). |

| Batch GDELT GKG UTC | Record | URL distinti | URL candidati BTC/Bitcoin | SHA-256 ZIP |
|---|---:|---:|---:|---|
| [23 gennaio 12:15](https://data.gdeltproject.org/gdeltv2/20180123121500.gkg.csv.zip) | 2.787 | 2.787 | 5 | `d996fc65be797dc6f47b5e9fdab4e886034a4afcc356254dfc290203f5abb19d` |
| [25 gennaio 12:45](https://data.gdeltproject.org/gdeltv2/20180125124500.gkg.csv.zip) | 2.761 | 2.761 | 5 | `318a47594565bf849e57101f8511e945c428df288e3f5fba5965be25c9aa8d72` |
| 31 gennaio 19:00 | Non verificato (HTTP 404 per il batch richiesto) | — | — | — |

Sono state validate struttura ZIP/CRC e parsing dell’URL nel quinto campo GKG, e contati gli URL distinti contenenti bitcoin o il token BTC. I candidati non sono conferme di rilevanza; il timestamp GKG è di indicizzazione, non di pubblicazione dell'articolo. Nessun testo o archivio grezzo ripubblicato. Cattura effettuata il 15 dicembre 2026, quindi separata dalle date documentate sulle fonti. I due nuovi batch aggiungono 30 minuti di finestre indicizzate, non due giornate di copertura. Fear & Greed resta nello [storico separato](README.md) e non ha dati a gennaio.
