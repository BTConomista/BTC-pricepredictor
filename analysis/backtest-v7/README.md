# Backtest V7: le ore, 126 mercati, un secolo di borsa e un solo simulatore

Eseguito il 28/12/2026. Regole fissate prima in [`protocollo.md`](protocollo.md) (commit `7f172a1`, precedente a ogni risultato). Risultati **storici esplorativi** fino al 07/12/2025, su anni già studiati da V1 a V6. Quello che è stato deciso o aggiunto **dopo** aver visto i risultati è nella sezione 8.

## In breve

- **45.000 o 55.000 $, quale prima?** Dai 48.585 $ del 28/12/2026 alle 22:18 UTC: **45.000 $, 57 a 42**. Sopra i 49.360 $ torna favorito 55.000 $.
- **Quanto fidarsi di quel 57.** Dal 2017, partendo da distanze quasi uguali, il livello sotto è arrivato prima 56 volte su 100, ed era favorito in tutti e tre i trienni. L'incertezza va da 48 a 63.
- **Le prossime ore si prevedono, ma i costi si mangiano il vantaggio.** Il modello azzecca il 54,8% delle ore e il 54,0% dei periodi di 4 ore, su circa 69.500 prove. Nel 2025 è sceso a circa 52%.
- **Analisi tecnica su 126 mercati:** nessun segnale funziona insieme su Bitcoin, sulle altre cripto e sugli altri mercati, una volta tolti i prezzi difettosi dei cambi.
- **Fibonacci e numeri tondi:** il prezzo non si gira lì più spesso che altrove. Nessuna eccezione su 28 prove.
- **Il ciclo di 4 anni si vede anche nella borsa USA dal 1926:** +16,5% nell'anno dopo le elezioni di metà mandato, contro +8,5% negli altri anni. Rende meno probabile che quello di Bitcoin sia solo un caso, ma non lo dimostra.
- **Previsioni dal vivo:** la v7.0 parte il 28/12/2026, una al giorno, e si legge in [`prospettico/ULTIMA.md`](prospettico/ULTIMA.md).

## 1. La previsione del 28/12/2026

![Previsione](previsione_2026-12-28.png)

**Chi arriva prima, entro 90 giorni.** Quello che manca a 100 è «nessuno dei due».

| Livelli | Prima sotto | Prima sopra | Con il ciclo | Prezzo di pareggio |
|---|---|---|---|---|
| 45.000 o 50.000 $ | 27% | 73% | 30 e 70 | 47.347 $ |
| **45.000 o 55.000 $** | **57%** | **42%** | 61 e 38 | 49.360 $ |
| 40.000 o 55.000 $ | 28% | 62% | 31 e 58 | 45.889 $ |
| 45.000 o 60.000 $ | 65% | 29% | 69 e 26 | 51.029 $ |
| 40.000 o 60.000 $ | 32% | 42% | 36 e 39 | 47.575 $ |

**Toccato almeno una volta:**

| Livello | 7 giorni | 30 giorni | 90 giorni |
|---|---|---|---|
| 40.000 $ | 6% | 21% | 40% |
| 45.000 $ | 30% | 54% | 69% |
| 50.000 $ | 68% | 85% | 92% |
| 55.000 $ | 15% | 44% | 68% |
| 60.000 $ | 4% | 22% | 51% |

**Dove sarà il prezzo,** 7 volte su 10: tra 44.695 e 54.331 $ dopo 7 giorni, tra 40.176 e 65.397 $ dopo 30, tra 36.223 e 100.134 $ dopo 90. Più alto di adesso: 55%, 58% e 63%; dopo un anno 73%.

- **Il 25/12 il favorito era 55.000 $, 59 a 41.** Il prezzo era 50.010 $, sopra il pareggio. Da allora è sceso del 2,8%: è questo che ha girato il pronostico, non il metodo. Il simulatore nuovo, da 50.010 $, avrebbe detto 56 a 43 per 55.000 $.
- **Più probabile non vuol dire più conveniente.** Da 48.585 $ mancano il 7,4% a 45.000 e il 13,2% a 55.000. Chi compra e vende al primo dei due va in pari se vince il 36% delle volte; il simulatore dice 42%. In media fa +1,3% a operazione, prima dei costi.
- **Lo stesso conto sul passato:** +1,4% a operazione, con un'incertezza da −0,05% a +3,0%. Viene dalla salita di lungo periodo di Bitcoin, non da un segnale.

## 2. Le ore

![Ore](ore.png)

- **Da soli:** 256 segnali su sei orizzonti, da 1 ora a una settimana, 1.536 prove. In 120 superano la correzione per il numero di prove. Quasi sempre dicono la stessa cosa: il prezzo tende a proseguire nella direzione delle ultime ore.
- **I 10 che rispettano tutte le regole fissate prima** (p corretto, stesso segno in quattro periodi, guadagno oltre i costi):
  - 1 ora: RSI che rientra dagli estremi, a 12 ore, ma al contrario di quanto dicono i manuali;
  - 4 ore: rottura dopo uno squeeze e canale di Donchian a 55 candele, a 12 ore; candela «doji star», a 12 e 24 ore, anche questa al contrario;
  - posizione nell'intervallo dell'ultima settimana, a 24 ore; bande di Bollinger, MFI, RSI e VWAP settimanale, a 72 ore.
- **Il vantaggio però si sta spegnendo.** Guadagno mediano dei 120 segnali per operazione: 0,13% nel 2015-17, 0,11% nel 2018-20, 0,02% nel 2021-23, 0,01% nel 2024-25. Nell'ultimo periodo solo 3 dei 10 superano ancora lo 0,20% di costi.
- **CVD** (chi compra o vende con aggressività): niente, p corretto 0,86.
- **Sessioni:** dopo la sessione europea (dalle 16:00 UTC) il prezzo tende a proseguire nella stessa direzione, 0,15% in 12 ore. È meno dei costi.
- **Tutto insieme, con gli alberi decisionali.** Prova dal 2018 al 2025, riaddestrando ogni anno solo sul passato:

| Orizzonte | Azzecca | Sempre «su» | Errore tolto | p di Holm |
|---|---|---|---|---|
| 1 ora | 54,8% | 50,7% | 1,1% | 0,0004 |
| 4 ore | 54,0% | 51,0% | 0,8% | 0,0004 |
| 24 ore | 51,8% | 51,8% | −1,8% | 1 |
| 1 settimana | 50,2% | 52,5% | −11,2% | 1 |

- **È un effetto vero, non un difetto di Bitstamp:** misurato sui prezzi di Binance, Coinbase e Bitfinex resta tra 54,3% e 54,6% a un'ora. Entrando un'ora dopo scende a 52,4%.
- **Quando è molto convinto** azzecca il 62% a un'ora, ma succede 3 volte su 100.
- **Con i costi.** Senza commissioni renderebbe dal 18 al 150% l'anno, a seconda della versione, contro il 24% di comprare e tenere. Allo 0,05% per ogni cambio di posizione va da −204 a +35%. Allo 0,10%, tipico dello spot, sono in perdita 21 versioni su 24, e nessuna batte comprare e tenere.
- **Allo 0,02%** qualcosa resterebbe, fino al 74% l'anno nella versione migliore. Servono però ordini limite sempre eseguiti, cosa che questo test non può verificare. E dal 2023, nella stessa versione, il guadagno medio per operazione è circa un terzo.

## 3. L'analisi tecnica in 126 mercati

- **Che cosa:** 122 segnali su Bitcoin, altre cinque cripto e 120 tra azioni, ETF, indici, future e cambi, dal 2005. Candele giornaliere, settimanali e mensili, 3.294 prove.
- **Bitcoin e altre cripto:** nessuno supera la correzione. Il migliore su Bitcoin è la rottura del canale di Donchian a 20 giorni, p corretto 0,22; nelle altre cripto si arriva a 0,085.
- **Altri mercati:** 22 superano la correzione e 2 rispettavano formalmente tutte le regole: il cambio di verso del SAR e la figura «hikkake», a un giorno. **Vengono da un difetto dei dati:** nei 14 cambi le candele di Yahoo sono sbagliate. Dopo una «dragonfly doji» un cambio scenderebbe il giorno dopo 9 volte su 10; nelle azioni succede 5 volte su 10.
- **Rifatto senza i cambi:** ne restano 4, tutti su candele lunghe o «hanging man», e dicono che nei giorni dopo azioni e future tornano un po' indietro. In Bitcoin e nelle cripto il segno è opposto: **nessuno regge**.
- **Se l'analisi tecnica contenesse informazione,** i segnali buoni su Bitcoin sarebbero buoni anche altrove. La somiglianza con le altre cripto c'è (0,48), ma le cripto si muovono insieme. Con gli altri mercati è −0,03, cioè zero.

## 4. Fibonacci e numeri tondi

![Fibonacci](fibonacci.png)

- **18.808 inversioni di Bitcoin** su candele orarie e **104.492 in tutti i mercati** su candele giornaliere.
- **Ritracciamenti** (0,236 · 0,382 · 0,5 · 0,618 · 0,786): il prezzo si gira lì 1,05 volte quanto a un rapporto qualunque su Bitcoin, 0,97 negli altri mercati. Un effetto vero darebbe numeri ben sopra 1.
- **Estensioni come obiettivi** (1 · 1,272 · 1,618 · 2,618): 0,86 e 1,02.
- **Numeri tondi:** vicino ai 5.000 $ tondi cade tra il 3,8 e il 5,0% delle inversioni, contro il 4,0% atteso. Il p più basso è 0,18.
- Tutti i p corretti sono 1.

## 5. Il ciclo di 4 anni, fuori da Bitcoin

![Secolo](secolo.png)

I minimi di Bitcoin del 2015, 2018 e 2022 sono caduti vicino alle elezioni USA di metà mandato. Tre casi non bastano per dire se è un caso: la borsa americana ne ha 25.

- **Nell'anno dopo le elezioni di metà mandato** la borsa ha reso in media +16,5%, negli altri tre anni +8,5%. È salita 23 volte su 25. p 0,02.
- **Prima e dopo il 1976:** +16,7% contro +6,1% (p 0,04), poi +16,2% contro +11,1% (p 0,16). Lo stesso segno, ma nella seconda metà da solo non basta.
- **L'anno prima delle elezioni** è il più debole: +3,2% contro +12,3%, p 0,03.
- **Partendo dal 28 dicembre degli anni di metà mandato,** come oggi: borsa più alta dopo 90, 180 e 365 giorni nell'84, 92 e 84% dei casi, contro 58, 62 e 67%.
- **Bitcoin negli stessi punti,** solo tre casi: dopo 90 giorni −22%, +12% e +63%; dopo un anno +33%, +102% e +160%.
- **Litecoin** è salito molto dopo gli halving di Bitcoin (+1.091%, +805%, poi −9%) e poco dopo i propri (+31%, −41%, −20%). Se conta un halving, è quello di Bitcoin. Sono tre casi, solo descrittivo.
- **Avvertenza:** l'effetto sulla borsa era già noto in letteratura, non è una scoperta.

## 6. Il simulatore

Un solo motore per tocchi, gare, direzione e fasce. Ogni giorno simulato prende la forma di un giorno vero, riscalata sulla volatilità prevista. Provato su 454 partenze settimanali dal 2017.

- **Volatilità:** la misura migliore usa le candele orarie. Sui tocchi sbaglia meno di V4 in tutti e tre i trienni (errore 0,1389 contro 0,1407), ma il p di Holm è 0,20: **non lo sostituisce**.
- **Spinta:** nessuna alternativa sostituisce quella storica.
  - Il ciclo di 4 anni migliora molto fino al 2022 e peggiora nel 2023-25. p di Holm 0,14.
  - La distanza dalla Power Law migliora di poco in tutti e tre i trienni. p di Holm 0,13.
- **Il ciclo resta accanto, non dentro.** Il protocollo chiedeva due condizioni: un miglioramento in tutti i trienni e la prova sulla borsa. È passata solo la seconda, quindi si pubblicano i due numeri.
- **Direzione con il ciclo:** a 90 giorni azzecca il 65% contro il 61% di «sempre su». A 180 e 365 giorni 71 contro 64% e 77 contro 74%, solo descrittivo.
- **Volatilità delle opzioni (DVOL)**, dal 2022: non aggiunge niente, p da 0,06 in su.

## 7. Quanto fidarsi

- **45.000 o 55.000 $.** Quando il simulatore dava al livello sopra tra il 40 e il 50%, è arrivato prima il 44% delle volte (451 casi). Diceva 44%.
- **Quanto è sicuro che il favorito sia davvero 45.000 $?** Ricampionando la storia a blocchi, il livello sotto resta favorito 93 volte su 100.
- **Le altre gare,** livello sopra arrivato prima dal 2017, con l'incertezza: 40.000 o 55.000 $ 64% (55-72); 45.000 o 60.000 $ 32% (24-40); 40.000 o 60.000 $ 49% (39-60).
- **Tocchi:** scarto medio tra detto e successo tra 1,3 e 2,2 punti, da 1 a 90 giorni.
- **Direzione a 90 giorni:** il simulatore è ottimista. In media diceva 68%, è successo nel 61% dei casi.
- **Fasce al 70%:** il prezzo è rimasto dentro il 71, 74 e 74% delle volte a 7, 30 e 90 giorni.

## 8. Deciso o aggiunto dopo i risultati

- **Tocchi: la media tra V4 e il simulatore.**
  - Il 28/12 i due vedevano volatilità diverse, 72% contro 51% l'anno: V4 ricordava ancora i salti di metà dicembre.
  - In passato, sui livelli vicini e a 7 giorni, quando V4 ne vedeva molta di più diceva 39% ed è successo il 34%. Quando ne vedeva molta di meno diceva 30% ed è successo il 40%. Il simulatore era più vicino in entrambi i casi (31 e 42%).
  - La media batte V4 in tutti e tre i trienni (p 0,0003, senza correzione per averla scelta dopo) e pareggia col simulatore (p 0,22). Il file di ogni giorno riporta i tre numeri: deciderà la verifica dal vivo.
- **Fasce: quelle di V3.** Quelle del simulatore sono troppo strette: a 90 giorni la fascia al 70% conteneva il prezzo il 53% delle volte.
- **Il modello orario dal vivo è una versione ridotta:** 33 indicatori invece di tutti, solo dalle candele Bitstamp, solo a 1 e 4 ore. Dal 2018 al 2025 azzecca il 54,9 e il 54,1%, come quello completo.
- **Cose pratiche:** la gara tra i due multipli di 5.000 $ più vicini, il prezzo di pareggio, i livelli attorno al prezzo, almeno 10 minuti tra emissione e inizio della finestra.
- **Fasce per le prossime ore,** aggiunte il 29/12: `python scripts/v7/fasce_ore.py` le calcola dal prezzo del momento. Da 1 a 24 ore la fascia al 70% ha contenuto il prezzo tra il 68 e il 71% delle volte, quella al 90% tra l'89 e il 90%, su circa 69.500 ore dal 2018 al 2025. Anno per anno la prima va dal 64 al 75%.
- **Controlli:** tutti i file `controllo_*.csv` in [`risultati/`](risultati/).

## 9. Previsioni dal vivo, versione v7.0

- **Comando:** `python scripts/v7/previsione.py`. Ogni giorno emette una previsione dal prezzo di quel momento, registra gli esiti delle finestre finite, controlla il modello orario e riscrive `ULTIMA.md`.
- **Non parte mai in ritardo:** la finestra comincia dalla prima ora intera successiva all'emissione. È il difetto che aveva fatto sospendere V2, V3 e V4 il 25/12.
- **Niente si ristima.** Parametri, forme dei giorni e alberi sono congelati in [`specifica_v7.0.json`](prospettico/specifica_v7.0.json), con le impronte SHA-256. Se un file cambia, il comando si ferma.
- **Un file al giorno, mai riscritto.** Un giorno saltato resta saltato.
- **Nessun giudizio** prima di 30 finestre non sovrapposte.
- **Attività pianificata:** il testo da usare è in [`attivita_pianificata.md`](attivita_pianificata.md).
- **`touch-v1.0` resta com'è.** La v7.0 la affianca.

## 10. Dati e limiti

- **Fonti:** Explore21 (Bitstamp giornaliero, CC BY 4.0), Bitstamp e Binance orari, Yahoo Finance per gli altri mercati, Kenneth R. French Data Library per la borsa dal 1926, DVOL di Deribit dall'archivio privato.
- **Fonti sospese.** La revisione del 25/12 esclude Yahoo e gli exchange dai modelli perché i diritti non sono verificati. Il proprietario ha chiesto di usarle: servono solo a calcolare percentuali, nessuna serie viene ripubblicata e nessuno script sospeso è stato riattivato.
- **Prezzi messi da parte.** Quelli dall'08/12/2025 non sono entrati in nessuna prova. Le candele degli ultimi 231 giorni servono solo a descrivere la situazione di oggi.
- **Che cosa non è:** una conferma. Gli anni di prova sono gli stessi di V1-V6. La conferma può venire solo dalle previsioni dal vivo.
- È ricerca, non un consiglio di investimento.

## 11. Riprodurre

```sh
python scripts/v7/esegui_v7.py --dati CARTELLA_DATI --out CARTELLA [--dvol dvol_btc_1h.csv]
python scripts/v7/grafici_v7.py
python -m pytest -q tests/test_v7.py tests/test_v7_dal_vivo.py
```

- **`CARTELLA_DATI`** contiene i prezzi giornalieri verificati di [V2](../backtest-v2/README.md).
- **Verifiche:** la ripetizione completa con il codice finale dà gli stessi 21 file di risultati. Quattro errori inseriti apposta (uso della candela non finita, finestra che parte prima dell'emissione, esito sulla finestra sbagliata, bivio di un albero sbagliato) sono stati tutti scoperti dai test.
