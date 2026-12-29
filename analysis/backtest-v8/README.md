# Backtest V8: 5,6 milioni di metodi da gennaio 2024, e quanti sono coincidenze

Eseguito il 29/12/2026. Regole fissate prima in [`protocollo.md`](protocollo.md) (commit `9bfe8ef`) ed elenco dei metodi pubblicato prima di aprire i risultati (commit `e7cfb6e`). Risultati **storici esplorativi** fino al 07/12/2025. Quello che è stato deciso o aggiunto **dopo** aver visto i risultati è nella sezione 9.

## In breve

- **Da gennaio 2024 nessun metodo si distingue dalla fortuna.** Il migliore di 5.567.518 ha fatto +595%, contro il +114% di chi compra e tiene. Ma se fossero tutti inutili, il migliore farebbe almeno così bene 84 volte su 100.
- **Battere chi tiene non basta.** Ci è riuscito il 2,6% delle regole semplici e il 5,1% dei segnali **tirati a sorte**. Comprare e vendere con le fasi della luna ha fatto +270%.
- **23 mesi sono pochi.** Un metodo che azzecca davvero il 60% dei giorni guadagnerebbe +591%, eppure si farebbe riconoscere 1 volta su 100.
- **Allungando a otto anni, qualcosa di vero c'è.** Restano tre cose:
  - **un modello a ore, l'unico davvero interessante.** Dal 2018 +806%, tolti costi dello 0,10%, contro +551% di chi tiene, con cadute fino al 29% invece dell'82%. Che sia fortuna: tra 2 e 5 probabilità su 100. **Dal 2024 però rende meno di chi tiene,** +27% contro +114%, restando investito in media per il 15%;
  - **la sera tra le 21 e le 23 UTC Bitcoin sale più del solito.** È vero quasi di sicuro, ma vale circa lo 0,1% a sera: con costi normali non resta niente;
  - **tassi e inflazione in calo.** Guadagni enormi sulla carta, ma vero solo al 65% circa.
- **Il modello a ore è congelato e si segue dal vivo** dal 30/12/2026: [`prospettico/ULTIMA.md`](prospettico/ULTIMA.md).

## 1. Che cosa si è provato

- **81.958 regole:** analisi tecnica su candele da 1 ora a 1 settimana, Smart Money, orari e calendario, funding, open interest, liquidazioni, ETF, altri mercati, tassi, inflazione, M2, on-chain, sentiment, notizie, apprendimento automatico, reti neurali, Chronos e TimesFM.
- **Con le versioni e le combinazioni** (compra e vende, solo compra, solo vende; coppie e maggioranze di tre; seguire o fare il contrario) diventano **5.567.518 metodi**.
- **Costi:** 0,10% per ogni acquisto e per ogni vendita. Si riportano anche 0,05%, 0,02% e zero.
- **Punteggio:** quanto il metodo guadagna in più rispetto a tenere sempre la stessa quantità media di Bitcoin, dopo i costi, diviso per la sua incertezza. Così un mercato che sale non passa per bravura.
- **Il caso:** lo stesso conto su mercati in cui il segno di ogni settimana è tirato a sorte, uguale per tutti i metodi. Dice quanto fa il migliore quando nessuno vale niente.

## 2. Da gennaio 2024: niente che batta la fortuna

![Trovati e per caso](caso.png)

- **Il migliore ha punteggio 3,6. Per fortuna, il migliore di 5,6 milioni arriva di solito a 3,9.**
- **I metodi buoni sono meno di quelli attesi per caso:** 34 gruppi sopra 3, contro 134. La probabilità che uno di questi sia vero, con la formula fissata prima, è zero.
- **Nessuno supera le due soglie fissate prima,** né quella di «non è una coincidenza» né quella di «interessante».
- **I migliori, uno per tipo.** I primi tre comprano e vendono allo scoperto:

| Metodo | Da gennaio 2024 | Dal 2018 al 2023 | Probabilità che la fortuna faccia almeno così bene |
|---|---|---|---|
| Vendi quando l'inflazione USA sale da 90 giorni, compra quando scende | +595% | −71% | 84% |
| Vendi quando i tassi europei a 5 anni sono sopra la media di 200 giorni | +729% | +73% | 97% |
| Vendi quando il dollaro contro le valute dei Paesi avanzati (indice Fed) sale da 90 giorni | +613% | +975% | 99% |
| Bollinger 50/3 a 4 ore, solo al ribasso | +105% | −65% | 100% |
| **Comprare e tenere** | **+114%** | **+204%** | |

- **Chi ha battuto chi tiene dal 2024, prima perdeva:** il 40% era in perdita nel 2018-23. Hanno battuto chi tiene in tutti e due i periodi 2 metodi su 1.000; tra i segnali tirati a sorte, 9 su 1.000.
- **Con costi più bassi non cambia:** 94% allo 0,05%, 72% allo 0,02%, 42% senza costi.

## 3. I metodi famosi

![Metodi famosi](famosi.png)

- **Quattro su 46 hanno battuto chi compra e tiene:** struttura del mercato a 4 ore (Smart Money) +178%, rete neurale +164%, stessa fase degli halving +148%, prezzo sotto la Power Law +130%. **Nessuno dei quattro supera la correzione per il numero di prove.**
- **I più usati restano sotto:** media a 200 giorni +50%, golden cross +37%, MACD +36%, RSI +30%, Fear & Greed +31%, funding negativo +5%, M2 con 12 settimane di ritardo −15%.
- **Il gap del CME** ha fatto +37% dal 2024, ma −54% nel 2018-23.
- **I modelli già addestrati** su altre serie: Chronos-2 +18%, TimesFM −2%.

## 4. Il migliore di ieri funziona domani?

![Altri anni](altri_anni.png)

- **Quasi mai.** I 50 migliori del 2024, nel 2025, hanno guadagnato il 27% delle volte: peggio del caso (37%).
- **Tra periodi lunghi resta qualcosa.** I 50 migliori del 2018-23 hanno guadagnato nel 2024-25 il 63% delle volte, contro il 40% del caso. È il motivo per cui si è guardato anche agli otto anni.
- **Probabilità di overfitting:** 35% per le regole semplici, 62% con le combinazioni. Più si combina, più si pesca fortuna.
- **Seguire ogni mese il metodo migliore** degli ultimi 3, 6, 12 o 24 mesi: −33%, −15%, +37% e +9% nel 2024-25. Chi teneva: +114%.
- **Un gruppo di 50 metodi, scelto ogni anno solo sul passato:** +36% nel 2021-25 contro +173%, con una caduta massima del 9%. I costi si mangiano 5,2 degli 8,5 punti l'anno di abilità.

## 5. Quanto deve essere forte un metodo per vedersi in 23 mesi

Prova con metodi finti che indovinano davvero una certa quota di giorni:

- **55%:** guadagnerebbe +128%, non sarebbe mai riconosciuto;
- **60%:** +591%, riconosciuto 1 volta su 100;
- **65%:** 31 volte su 100;
- **70%:** 94 volte su 100.

Quindi «nessuno batte la fortuna» **non vuol dire «niente funziona»**: vuol dire che due anni non bastano a dirlo, con così tanti tentativi. Per questo si è passati a otto anni.

## 6. Otto anni

![Otto anni](otto_anni.png)

- **2.565.076 metodi** con almeno 312 settimane di dati, dal 2018 al 7 dicembre 2025.
- **Senza costi ce ne sono 70 sopra 4, contro 1 per caso.** Quasi tutti veri, ma quasi tutti fanno molte operazioni: allo 0,10% ne restano 2.
- **Vicino al 100% di probabilità di essere veri, ma mangiati dai costi:** i modelli a un'ora e i piccoli ritorni indietro dopo un'ora molto forte. È lo stesso risultato di V7.
- **Coppie e maggioranze di tre** non battono mai la fortuna, a nessun costo.

## 7. I tre che restano

**Quanto è probabile che non siano coincidenze, e che superino i costi:**

| Metodo | Non è fortuna | Supera lo 0,02% di costi | lo 0,05% | lo 0,10% |
|---|---|---|---|---|
| **Modello a ore** | **95-98%** | 97% | 92% | 73% |
| Comprare alle 21 UTC e vendere alle 23, dopo un calo | 99% | 99% | 85% | 10% |
| Comprare alle 21 UTC e vendere alle 23, ogni sera | 98% | 92% | 24% | 0% |
| Tassi e inflazione in calo | 65% | costi trascurabili | | |

- **Non è fortuna,** prime due righe: è il conto più severo. Se tutti i 2,6 milioni di metodi fossero inutili, il migliore farebbe almeno così bene 2-5 volte su 100 (modello) e 1 volta su 100 (dopo un calo).
- **Ultime due righe:** quanti metodi così buoni si trovano, contro quanti ne uscirebbero per caso. Con il conto più severo non passerebbero.
- **Supera i costi:** guarda solo il 2024-25, il periodo più recente.

### Il modello a ore

![Modello](modello.png)

- **Come funziona:** a ogni ora stima, da 33 indicatori calcolati sulle candele, se tra 6-24 ore il prezzo sarà più alto. Ha imparato da circa 110 mila candele orarie, dal 2013. Compra solo quando è convinto, altrimenti sta fuori. Non vende mai allo scoperto.
- **Non è un numero fortunato:** otto orizzonti e sette soglie danno 56 varianti; con altri numeri casuali 77. Allo 0,05% di costi guadagnano **tutte**, sia nel 2018-23 sia nel 2024-25. Il risultato qui sopra è la **media** delle 56.
- **Funziona anche** eseguendo un'ora dopo (+21% dal 2024 allo 0,10%) e con i prezzi di Binance e Coinbase (+27 e +28%).
- **Anno per anno,** allo 0,10%:

| | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|
| Modello | +26% | +53% | +148% | +72% | −26% | +18% | +37% | −7% |
| Comprare e tenere | −72% | +93% | +348% | +43% | −65% | +154% | +121% | −3% |

- **Dal 2024 rende di più di una quota fissa uguale alla sua,** +27% contro +16%, ma molto meno di chi tiene tutto. Serve a chi vuole rischiare poco: la caduta peggiore è del 13% invece del 35%.
- **Il segnale tiene, il guadagno cala.** Per settimana è forte l'85% di quello del 2018-23. Bitcoin però si muove meno e i costi pesano di più.

### La sera, tra le 21 e le 23 UTC

- **In Italia:** dalle 22 a mezzanotte d'inverno, dalle 23 all'una d'estate.
- **+0,08% a sera nel 2018-23, +0,09% nel 2024-25.** È la migliore delle 24 finestre di due ore in entrambi i periodi, uguale su quattro borse e, senza costi, positiva 7 anni su 8.
- **Dopo una seduta americana in calo** l'effetto è più forte: dal 2024 +69% senza costi, +47% allo 0,02%, +20% allo 0,05%, −15% allo 0,10%, restando comprati il 4% del tempo.
- **Entrare un'ora dopo** lo cancella. Servono commissioni sotto lo 0,07% per operazione, e puntualità.

### Tassi e inflazione

- **Le regole:** grandi gestori che puntano su tassi Fed in calo più del solito (+157% dal 2024), tassi europei a 5 anni più bassi di un anno prima (+236%), inflazione USA sotto la metà degli ultimi due anni (+234%). Nel 2018-23 avrebbero moltiplicato il capitale tra 74 e 326 volte.
- **Perché non fidarsi:** in otto anni hanno fatto solo 42, 71 e 6 operazioni. Quella sull'inflazione, una sola dal 2024. Il controllo più severo, che sposta il mercato avanti e indietro nel tempo, dà alla migliore il 14% di probabilità di essere fortuna, alle altre dal 22 al 60%.
- **Se ne trovano 13 contro 4,6 per caso:** circa due su tre sarebbero vere, ma non si può dire quali.

## 8. Che cosa dicono adesso

Letto il 29/12/2026:

- **Modello a ore:** 7% in Bitcoin, contro il 18% che tiene di solito. Quasi fuori dal mercato.
- **Gestori sui tassi Fed:** compra, dal 12/12/2026.
- **Tassi europei:** vendi, dall'11/03/2026.
- **Inflazione USA:** vendi, dall'11/04/2026.
- **Gas naturale in calo da 30 giorni,** un altro segnale lento con guadagni simili: compra, dal 25/12/2026.
- **Non sono d'accordo tra loro:** da qui non esce una direzione.

## 9. Deciso o aggiunto dopo i risultati

- **Prima di aprirli:** due famiglie in più (sequenze di candele, segnali ora per ora), l'elenco dei famosi e la prova della formula quando non c'è niente di vero. Si era visto un solo numero, il punteggio del migliore (3,6 contro 3,57 della fortuna, su una prima parte dei metodi).
- **Dopo averli visti:**
  - il conto su otto anni e quello con costi più bassi;
  - il gruppo di metodi scelto ogni anno;
  - il confronto con chi compra e tiene, segnali a caso compresi;
  - lo studio della sera, del modello a ore e dei segnali lenti, la media delle 56 varianti e la tabella della sezione 7.
- **Il modello a ore è quindi scelto a posteriori:** gli anni in cui ha funzionato sono quelli su cui è stato trovato, e i suoi ingredienti vengono da V7, che usava gli stessi anni. Solo prezzi nuovi possono confermarlo.
- **Quando non c'è niente di vero,** la formula fissata prima darebbe comunque più del 50% ad almeno un metodo 22 volte su 100.

## 10. Dal vivo e prova di conferma

- **Comando:** `python scripts/v8/modello_ore.py`. Scarica le candele Bitstamp, dice la quota in Bitcoin di adesso e aggiunge al [registro](prospettico/) i giorni finiti, senza mai riscriverli. Parte dal 30/12/2026. Se per qualche giorno il comando non gira, il registro si completa la volta dopo: il modello è fermo, quindi il risultato è lo stesso.
- **Niente si ristima:** gli alberi sono fermi al 07/12/2025, con l'impronta SHA-256 nella [specifica](prospettico/specifica_v8.0.json). Nel backtest il modello si riaddestrava ogni 13 settimane: dal vivo potrebbe quindi invecchiare prima.
- **Le regole per giudicarlo** sono in [`protocollo_conferma.md`](protocollo_conferma.md), scritte prima di guardare i prezzi nuovi. La prova sui prezzi messi da parte, dall'8/12/2025 a oggi, è pronta ma **non è stata eseguita**: si può fare una volta sola.

## 11. Dati e limiti

- **Fonti:** quelle di V6 e V7, più le serie dell'archivio privato. Qui si pubblicano solo percentuali e nomi delle regole, nessuna serie.
- **Alcune serie economiche sono riviste** dopo la pubblicazione. Dove c'erano si sono usate le versioni dell'epoca; le altre sono segnate, e il gruppo di metodi rifatto senza di loro dà risultati simili.
- **Eseguire al prezzo di chiusura** è ottimistico per chi opera a mano. Tasse e interessi sul contante non sono contati.
- **Prezzi messi da parte.** Quelli dall'08/12/2025 non sono entrati in nessuna prova.
- È ricerca, non un consiglio di investimento.

## 12. Riprodurre

```sh
export BTC_PRIVATE_DIR=ARCHIVIO_PRIVATO
O=analysis/backtest-v8/risultati
python scripts/v8/esegui_v8.py prezzi orologio esterni posizioni apprendimento apprendimento_ore serie oracoli gestione finti --lavoro LAVORO
python scripts/v8/giudizio.py --lavoro LAVORO --out $O
python scripts/v8/gruppo.py --lavoro LAVORO --out $O
python scripts/v8/otto_anni.py --lavoro LAVORO --out $O
python scripts/v8/notte.py --out $O
python scripts/v8/superstiti.py prove vicini vivo media spostati probabilita --lavoro LAVORO --out $O
python scripts/v8/oggi.py --out $O
python scripts/v8/grafici_v8.py --lavoro LAVORO
python -m pytest -q tests/test_v8.py
```

- **Chronos e TimesFM** si preparano prima, in un ambiente a parte: le istruzioni sono in cima a `scripts/v8/oracoli.py`.
- **`LAVORO`** è una cartella fuori dal repository: contiene i risultati settimanali di ogni metodo.
