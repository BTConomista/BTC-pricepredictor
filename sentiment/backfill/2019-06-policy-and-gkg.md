# Giugno 2019 — campione storico di politica monetaria e GDELT

Raccolta retrospettiva sul mese, separata dai giornalieri live. Cattura del batch GDELT il 1 gennaio 2027, entro 09:10:57.715229663 UTC; non si tratta di un archivio registrato nel 2019. Le pagine ufficiali attuali riportano le date dei documenti dell'epoca; non prova indipendente della loro prima ricezione. Non costruisce un numero di sentiment né copertura completa per ticker.

| Documento ufficiale | Data/precisione | Fatto |
|---|---|---|
| [Federal Reserve, decisione FOMC](https://www.federalreserve.gov/newsevents/pressreleases/monetary20190619a.htm) e [calendario riunione](https://www.federalreserve.gov/monetarypolicy/fomcpresconf20190619.htm) | 19 giugno 2019, 18:00 UTC (14:00 EDT) | Fascia Fed funds mantenuta al 2,25–2,50%; compensazione d'inflazione implicita in discesa e aspettative survey di lungo periodo poco cambiate. Un membro preferiva un taglio. Decisione, non probabilità. |
| [BCE, decisioni monetarie](https://www.ecb.europa.eu/press/pr/date/2019/html/ecb.mp190606~1876cad9a5.en.html) | 6 giugno, precisione giorno | Tassi invariati, orientamento a mantenerli almeno fino al primo semestre 2020; definite modalità TLTRO III. |
| [Bank of Japan, decisione](https://www.boj.or.jp/en/mopo/mpmdeci/state_2019/k190620a.htm) | 20 giugno, 11:45 JST (02:45 UTC), orario indicato dalla fonte | Confermata politica a tasso negativo sulle riserve soggette alla misura e indicazione di mantenere tassi molto bassi almeno fino a circa primavera 2020. |
| [MOFA, dichiarazione G20 Osaka](https://www.mofa.go.jp/policy/economy/g20_summit/osaka19/en/documents/final_g20_osaka_leaders_declaration.html) | Riunione 28–29 giugno, precisione giorno/evento, prima pubblicazione non verificata | Impegni dei leader su cooperazione economica, commercio, innovazione e sviluppo. Documento di fine evento, non attribuito all'apertura del 28. |

## GDELT: un batch, non un mese
- [GDELT GKG v2 20190619181500](https://data.gdeltproject.org/gdeltv2/20190619181500.gkg.csv.zip): batch etichettato 19 giugno 2019 ore 18:15 UTC. CRC ZIP verificato; SHA256 `3582f91d02ea4702c610b67d76ef5581759c023a805228476658c9628cfb1f6f`.
- 3.251 URL HTTP(S) distinti nel campo DocumentIdentifier del batch; 4 candidati per filtro letterale case-insensitive sul solo URL (`bitcoin|btc|cryptocurrenc`).
- Metadato aggregato di produzione propria, niente URL di articoli o testi grezzi. Il filtro è incompleto, non prova una specifica notizia o l'assenza di altre. Il timestamp del batch non è necessariamente quello di pubblicazione degli articoli.
- Questo campione non ricostruisce l'universo dei ticker esistenti nel 2019, non costituisce una serie storica di sentiment e non autorizza il ricorso a dati/posteriori in un backtest.

Prossimo blocco: luglio 2019. Mese di giugno, copertura limitata alle fonti e al singolo batch dichiarati.
