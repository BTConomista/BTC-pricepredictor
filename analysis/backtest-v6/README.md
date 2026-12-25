# Backtest V6: quale livello arriva prima, con tutti i dati, tutta l'analisi tecnica e tutte le combinazioni

> **Nota della revisione 25/12/2026:** la gara descritta qui è una proxy binaria legacy, non la probabilità di quale barriera venga davvero raggiunta prima. Due tocchi nella stessa candela o nessun tocco entro 90 giorni non definiscono un vincitore. I risultati restano esplorativi, nessun modello promosso. [Audit e limiti](../forecast-maintenance/README.md).

Eseguito il 25/12/2026. Regole fissate prima in [`protocollo.md`](protocollo.md) (commit `5c80df8`, precedente a ogni risultato). Risultati **storici esplorativi** fino al 07/12/2025, su anni già studiati da V1 a V5. Le sezioni 8, 9 e 10 contengono aggiunte fatte **dopo** aver visto i risultati.

## In breve

- **3,2 miliardi di prove su circa 1.350 indicatori: nessuna promossa.** Più combinazioni si provano, più cresce anche la fortuna da battere.
- **45.000 o 55.000 $, quale prima?** Dai 49.187 $ del 24/12/2026: 55.000 $, ma solo 51 a 49. Con la curva dei tassi USA 55 a 45, però quel dato è stato scelto col senno di poi. Secondo il metodo usato va dal 44% al 56%.
- **Un vantaggio piccolo dei modelli non è affidabile.** Quando dicevano 55-60%, è successo tra il 38% e il 51% delle volte.
- **Chi vince prima non vince dopo.** Gli indicatori migliori fino a una certa data, dopo hanno fatto peggio della media in 26 confronti su 27.
- **Sentiment, politica, aspettative, economia:** sui livelli vicini tolgono al massimo l'1% dell'errore. Su quelli lontani (40.000 e 60.000 $) arrivano al 2,7%, ma nessuno supera la correzione.
- **Analisi tecnica:** 114 segnali tra candele, figure, armonici, divergenze, incroci e Fibonacci. Nessuno regge.
- **Due indizi, non due prove:** la curva dei tassi USA tra 5 e 30 anni, e quanto il prezzo è sotto la sua tendenza di lungo periodo (Power Law).
- **Previsioni quotidiane:** non cambia niente.

## 1. Quanto aiuta ogni gruppo di dati

![Gruppi](blocchi.png)

- **45.000 o 55.000 $:** nessun gruppo toglie più dell'1,3% dell'errore. Tutti insieme: 0,3% dal 2014, niente dal 2021.
- **Livelli più lontani:** qualcosa si vede. Errore tolto, in %, con previsioni dal 2014, dal 2017 e dal 2021:

| Gruppo | 40k o 55k | 45k o 60k | 40k o 60k |
|---|---|---|---|
| Ciclo e modelli di prezzo | 1,9 · 2,3 · 1,6 | 2,4 · 3,4 · 1,9 | 2,8 · 3,7 · 2,1 |
| Aspettative (tassi, inflazione, VIX) | 1,6 · 1,9 · 2,3 | 1,0 · 1,0 · 1,4 | 2,0 · 2,3 · 2,7 |
| Politica e notizie | 1,7 · 1,4 · 0,8 | 1,4 · 0,5 · 0,5 | 2,2 · 1,7 · 0,8 |
| Sentiment e attenzione | 1,1 · 0,7 · 1,6 | 0,6 · −0,2 · 0,4 | 1,4 · 0,5 · 1,3 |
| Borse, oro, dollaro, tassi | 0,8 · 0,9 · 1,5 | 0,3 · 0,3 · 0,9 | 1,2 · 1,4 · 2,2 |
| Economia e liquidità | 0,7 · 0,7 · −0,2 | 1,0 · 0,9 · 1,7 | 1,0 · 1,0 · 0,1 |
| Posizioni long/short | 0,7 · 0,5 · 1,0 | 0,3 · 0,0 · 0,5 | 0,7 · 0,6 · 0,9 |
| Analisi tecnica | 0,4 · 0,4 · 0,1 | 0,7 · 0,7 · 0,8 | 0,5 · 0,5 · 0,4 |
| Tutti insieme | 1,0 · 1,0 · 1,1 | 0,6 · 0,4 · 0,6 | 1,2 · 1,3 · 1,6 |

- **Nessuno supera la correzione:** per queste quattro domande il p corretto più basso è 0,17, la soglia era 0,01. Il p corretto è la quota di mercati finti in cui la fortuna, contando tutte le prove, fa almeno altrettanto.
- **Politica e aspettative hanno cambiato segno.** Dal 2014, nei giorni in cui la politica era più favorevole del solito 55.000 $ è arrivato prima nel 58% dei casi, negli altri nel 42%. Per le aspettative 57% contro 43%. Nel 2023-25 è successo il contrario: 5-8 punti in meno per la politica, circa 20 per le aspettative.
- **Il sentiment fa l'opposto:** niente prima del 2021, poi 54% contro 35%. È un gruppo su dodici: può essere un caso.
- **Nasdaq, S&P 500, oro, VIX e M2, da soli:** niente. In media fanno come i mercati finti (z tra −0,8 e +0,3; il migliore di tutti gli indicatori arriva a 4,0).
- **Controllo (macchie solari, luna, temperatura del Texas):** non toglie errore, come deve essere.

## 2. Quanto fidarsi di un piccolo vantaggio

![Fiducia](fiducia.png)

Quante volte 55.000 $ è arrivato davvero prima di 45.000, secondo quello che diceva il modello (classi con almeno 150 giorni):

| Il modello dice | Tutti i dati insieme, dal 2014 · 2017 · 2021 | Le 25 combinazioni migliori fino a quel giorno |
|---|---|---|
| 45-50% | | 55 · 47 · 52 |
| 50-55% | 53 · 48 · 46 | 48 · 45 · 45 |
| 55-60% | 49 · 49 · 38 | 47 · 51 · 43 |
| 60-65% | 38 (solo dal 2014) | 53 · 50 |

- **In soldi.** Chi compra e vende al primo dei due livelli guadagna l'11,8% o perde l'8,5%. Va in pari se vince il 41,9% delle volte, non il 50%.
- **In passato** il livello sopra è arrivato prima il 50% delle volte dal 2014, il 49% dal 2017, il 45% dal 2021. Il guadagno medio lordo per operazione è stato dell'1,7%, 1,4% e 0,7%.
- **Da dove viene:** dalla salita di lungo periodo di Bitcoin, non da un segnale. Dal 2021 le operazioni che non si sovrappongono sono circa 57, quindi il margine d'errore su quel 45% è di ±13 punti: il pareggio ci sta dentro.

## 3. Le combinazioni contro la fortuna

| | Uno | Due | Tre | Quattro |
|---|---|---|---|---|
| Prove | 57.144 | 32 milioni | 2,1 miliardi | 895 milioni |
| Domande in cui la migliore batte il 95% dei mercati finti | 20 su 51 | 12 su 51 | 12 su 51 | 0 su 5 |
| p corretto più basso | 0,19 | 0,03 | 0,03 | 0,98 |

Le domande sono 51: 12 gare tra due livelli, 15 direzioni e 24 tocchi, contando ogni periodo a parte.

- **Nel complesso qualcosa c'è, ma è poco.** Con un indicatore solo 20 domande su 51 superano la fortuna, per caso ne aspetteremmo 2 o 3. Le domande però si somigliano: in un mercato finto su 100 ne capitano altrettante.
- **Aggiungere indicatori non aiuta.** La migliore coppia o terna toglie più errore del migliore da solo, ma nei mercati finti succede lo stesso: le domande che superano la fortuna scendono da 20 a 12.
- **Le uniche 20 combinazioni sotto 0,05** riguardano tutte la stessa domanda, scendere del 10% entro 90 giorni dal 2017, e contengono tutte la curva dei tassi 5-30 anni. La migliore la unisce ai future sul grano. Alla probabilità ufficiale di V4 aggiungono poco: toglierebbero meno del 4% del suo errore.
- **Scegliere solo sul passato.** Le 25 combinazioni migliori fino a quel giorno, su 45.000 o 55.000 $, indovinano il 48% dal 2014, il 51% dal 2017 e il 48% dal 2021. Dire sempre lo stesso livello: 50%, 51% e 55%.
- **Alberi decisionali** (gradient boosting, tutti gli indicatori): in tre domande su cinque peggiorano l'errore, nelle altre due ne tolgono circa l'1,5%.
- **Tutto insieme, un gruppo alla volta.** Il gruppo «ciclo e modelli di prezzo» scende sotto la soglia una volta: −10% entro 90 giorni dal 2017, p corretto 0,0096. Non è promosso: contiene dati on-chain senza la versione dell'epoca, e fa comunque peggio della probabilità ufficiale. Da qui nasce la sezione 8.

- **Aggiunta dopo i risultati: la curva dei tassi in ogni combinazione a quattro.** Era rimasta fuori, perché somiglia a indicatori che venivano prima nell'elenco. Unita a ogni terna degli altri fa 218 milioni di prove in più. In tutte e cinque le domande la migliore batte almeno il 98% dei mercati finti, ma contando tutte le prove il p corretto più basso è 0,40.

## 4. Primo indizio: la curva dei tassi USA tra 5 e 30 anni

Di quanto è cambiata in tre mesi la differenza tra il tasso a 30 anni e quello a 5. È il migliore dei 1.178 indicatori provati da soli, in media sulle 51 domande.

- **Dal 2013,** quando la differenza era aumentata più del solito 55.000 $ è arrivato prima nel 64% dei casi (1.628 giorni), quando era diminuita nel 34% (1.447 giorni).
- **Anno per anno** funziona in 8 anni su 9, contando quelli con almeno 15 giorni in tutti e due i gruppi. Fallisce nel 2018.
- **Perché non basta:** su 45.000 o 55.000 $ è il migliore di 1.090 indicatori, e uno così fortunato si trova in 7 mercati finti su 100. Contando tutte le prove, il p corretto è 1 su questa domanda e 0,19 in quella dove va meglio. La sezione 9 misura quanto pesa averlo scelto col senno di poi.
- **Il 24/12/2026** è a +0,09 punti, nel terzo alto. Da lì 55.000 $ è arrivato prima il 64% delle volte dal 2014, il 61% dal 2017 e il 58% dal 2021.

## 5. Analisi tecnica

- **Che cosa è stato provato:** 454 indicatori tra funzioni di TA-Lib, candele, figure, armonici, divergenze, supporti e resistenze, Fibonacci, volume profile, VWAP, trendline e confluenze, a 4 ore, giornalieri e settimanali. Qui sotto i 114 segnali con almeno 10 casi, uno alla volta.
- **I segnali:** 2.776 letture, il 5,5% sotto p 0,05. Per caso ne aspetteremmo il 5%. Il p corretto più basso è 0,53.
- **Quante volte in più del solito hanno indovinato,** in media, sulle 27 domande di direzione e di livello:

| Famiglia | Segnali | Punti in più |
|---|---|---|
| Incroci e rotture | 12 | +2,1 |
| Figure (doppi massimi, triangoli, testa e spalle, cunei) | 31 | +1,9 |
| Divergenze | 24 | +0,3 |
| Candele | 34 | +0,2 |
| Rimbalzo su Fibonacci | 1 | −2,4 |
| Armonici (Gartley, Bat, Crab e simili) | 12 | −2,9 |

- **I migliori con almeno 100 casi:** giorno di volume estremo (+9,8 punti, 110 casi), doppio massimo o minimo a 4 ore confermato (+7,7, 138 casi), rottura del canale di Donchian a 55 giorni (+6,0, 188 casi). Nessuno supera la correzione.
- **Tutta l'analisi tecnica insieme** toglie lo 0,4-0,6% dell'errore su 45.000 o 55.000 $: come gli altri gruppi, non abbastanza.
- **Restano fuori** onde di Elliott e Wyckoff, troppo soggettive per diventare regole.

## 6. Regole «A e B e C»

- **243 milioni di regole**, ognuna nella forma «questo indicatore è alto, quello è basso, quel segnale è acceso».
- **Le 25 migliori fino al 2020 seguite dopo:** rispetto al solito +1,8 punti con una condizione, +4,2 con due, zero con tre. Sotto p 0,05 ce ne sono 4 su 59, per caso ne aspetteremmo 3.
- **Su 45.000 o 55.000 $ dal 2021:** −1,4, −5,2 e −1,5 punti.
- **La migliore:** azioni utilities forti nell'ultimo anno e speculatori corti sui future SOFR. In quei 454 giorni il prezzo era più alto dopo un mese solo il 14% delle volte, contro il 53%. Il p corretto è 0,14: tra 243 milioni se ne trova una così anche per caso.

## 7. Il metodo è tarato?

La stessa procedura su 40 mercati inventati senza direzione, trattati come veri, per due domande dal 2017. Quante volte grida al risultato:

| Soglia | Attesi | Combinazioni | Scelte sul passato | Modelli su tutto | Regole | Segnali tecnici |
|---|---|---|---|---|---|---|
| 5%, 45k o 55k | 5% | 7,5% | 7,5% | 5% | 7,5% | 35% |
| 5%, a 30 giorni | 5% | 5% | 10% | 10% | 12,5% | 12,5% |
| 1%, 45k o 55k | 1% | 2,5% | 5% | 2,5% | 0% | 15% |
| 1%, a 30 giorni | 1% | 0% | 0% | 0% | 7,5% | 10% |

- **Combinazioni, scelte e modelli** sono vicini al giusto: 5, 7 e 6 volte su 80 sotto il 5%, ne aspettavamo 4.
- **Le regole** gridano un po' troppo: 8 volte su 80.
- **I segnali tecnici** gridano molto più del dovuto: 19 volte su 80. I mercati inventati sono fatti di pezzi di circa 30 giorni di storia vera, quindi gli stessi segnali tornano con gli stessi esiti in tutti i mercati. Se quegli esiti siano un effetto vero o fortuna, da qui non si vede.
- **La controprova**, aggiunta dopo ([`dopo_taratura.csv`](risultati/dopo_taratura.csv)): con i segnali di un altro mercato succede 13 volte su 160, rimescolando i giorni uno alla volta 7 su 80.
- **Tutte e cinque le ricerche insieme,** con la soglia dell'1%: almeno una grida nel 19% dei casi, invece del 5% previsto dal protocollo. Senza i segnali tecnici, nel 6%.
- **Che cosa cambia: niente.** Regole e segnali sono le due ricerche in cui sembrare un risultato è più facile, e sul mercato vero i loro p corretti più bassi sono 0,14 e 0,53. Se un giorno un segnale tecnico superasse la soglia, andrebbe ricontrollato su mercati con i giorni rimescolati uno alla volta.

## 8. Aggiunta dopo i risultati: la distanza dalla Power Law

![Power Law](power_law.png)

La Power Law è la retta che lega il prezzo ai giorni passati dalla nascita di Bitcoin, in scala logaritmica, stimata ogni giorno sul solo passato. V2 l'aveva provata come previsione del prezzo, senza successo. Qui conta solo quanto il prezzo ne è lontano.

- **Quando il prezzo era almeno il 45% sotto** (425 giorni dal 2017), la probabilità ufficiale di scendere del 10% era troppo alta:
  - entro 7 giorni 19% detto, 8% successo;
  - entro 30 giorni 46% detto, 22% successo;
  - entro 90 giorni 65% detto, 37% successo.
- **Verso l'alto** il contrario: +10% entro 30 giorni 55% detto, 71% successo.
- **45.000 o 55.000 $:** in quei giorni 55.000 è arrivato prima il 66% delle volte dal 2013, contro il 51%. Succede in 7 anni su 8. L'eccezione è il 2014, 23%: il prezzo era già sotto e ha continuato a scendere.
- **La prova più severa:** in ogni mercato finto la Power Law si ricalcola sul suo prezzo. La correzione toglie il 5,2% dell'errore alla probabilità di scendere del 10% entro 30 giorni, più che in tutti i 207 mercati finti, e funziona in ogni periodo dal 2017. Contando tutte le prove il p corretto è 0,06; per le altre discese entro 30 e 90 giorni 0,08-0,09, entro 7 giorni 0,34 o più. Per le salite e per la domanda «quale prima», niente di affidabile.
- **Perché resta un indizio:**
  - l'idea è stata cercata dopo aver visto i risultati;
  - gli episodi sono pochi: i 64 giorni più estremi del grafico a sinistra sono uno solo, da novembre 2022 a gennaio 2023;
  - il 24/12/2026 il prezzo è il 69% sotto, più in basso di ogni giorno dal 2016. È fuori da ciò che la correzione ha visto.

**Quattro conti semplici.** Due senza indicatori: solo le due distanze, oppure anche la tendenza degli ultimi 4 anni. E gli stessi due corretti con la Power Law. Su 45.000 o 55.000 $ la loro media sbaglia meno degli altri conti semplici:

| Errore medio (Brier; una moneta fa 0,2500) | Dal 2014 | Dal 2017 | Dal 2021 |
|---|---|---|---|
| Frequenza di tutta la storia | 0,2568 | 0,2552 | 0,2567 |
| Solo le distanze | 0,2535 | 0,2520 | 0,2481 |
| Tendenza di 4 anni | 0,2461 | 0,2502 | 0,2486 |
| **Media dei quattro** | **0,2447** | **0,2476** | **0,2444** |

- **Quanto indovina:** il livello giusto nel 56% dei giorni dal 2014, 56% dal 2017, 61% dal 2021. Dire sempre lo stesso livello: 50%, 51% e 55%.
- **Contro la fortuna:** al massimo 1 dei 207 mercati finti indovina altrettanti giorni, e da 4 a 9 hanno un errore altrettanto basso. Ma il metodo è stato costruito dopo aver visto questi anni, e questo conto non lo toglie: è un indizio anche questo.
- **Quando diceva più di 50%** 55.000 è arrivato prima il 62% delle volte, altrimenti il 46%.

## 9. Aggiunta dopo i risultati: gli altri dati migliorano questo conto?

Ho corretto la media dei quattro con gli altri indicatori, scelti in due modi: solo con quello che si sapeva quel giorno, oppure col senno di poi, come abbiamo fatto noi con la curva dei tassi. Livelli indovinati, in % dei giorni, dal 2014, dal 2017 e dal 2021:

| Che cosa si aggiunge | 45k o 55k | 40k o 60k |
|---|---|---|
| (dire sempre lo stesso livello) | 50 · 51 · 55 | 57 · 57 · 53 |
| Niente: la media dei quattro | 56 · 56 · 61 | 58 · 59 · 53 |
| Il miglior indicatore fino a quel giorno | 51 · 47 · 48 | 56 · 54 · 56 |
| I 25 migliori fino a quel giorno | 54 · 53 · 56 | 60 · 61 · 59 |
| I 100 migliori fino a quel giorno | 56 · 56 · 57 | 60 · 62 · 59 |
| La curva dei tassi, scelta col senno di poi | 60 · 60 · 63 | 62 · 64 · 63 |
| La stessa scelta nei mercati finti | 54 · 55 · 57 | 57 · 58 · 57 |

- **Sui livelli vicini no.** Scegliendo solo con il passato, i dati non aggiungono niente.
- **Sui livelli lontani un po' sì.** I 25 o i 100 migliori tolgono un altro 2-3% dell'errore. Nei mercati finti succede altrettanto da 1 a 8 volte su 100.
- **Il 60% della curva dei tassi non è un risultato da usare.** Anche dove non c'è niente da trovare, scegliere il migliore a cose fatte porta al 54-57%. A fine 2016 la curva era 145ª su 1.090, a fine 2020 41ª, a fine 2022 5ª: guardando solo il passato nessuno l'avrebbe scelta prima.
- **Chi vince prima non vince dopo.** Per 9 domande e 3 date (fine 2016, 2020 e 2022) i 10 indicatori migliori fino ad allora hanno poi fatto peggio della media di tutti 26 volte su 27. La correlazione tra prima e dopo è circa zero (tra −0,20 e +0,10).

## 10. Che cosa dicono al 24/12/2026

Chiusura a 49.187 $. Pesi stimati solo fino al 07/12/2025, dati all'ultimo valore uscito. Probabilità che arrivi prima il livello **sopra**:

| Metodo | 45k o 55k | 40k o 55k | 45k o 60k | 40k o 60k |
|---|---|---|---|---|
| Solo le distanze | 44% | 65% | 31% | 51% |
| Tendenza di 4 anni | 48% | 70% | 36% | 58% |
| Le stesse due, con la Power Law | 56% | 78-79% | 47-48% | 69-70% |
| **Media dei quattro** | **51%** | **73%** | **40%** | **62%** |
| Media dei quattro e i 25 migliori indicatori | 50% | 71% | 36% | 58% |
| Media dei quattro e la curva dei tassi | 55% | 79% | 45% | 68% |
| Tutti gli indicatori insieme | 52% | 68% | 42-43% | 59% |
| Le 25 combinazioni migliori | 49-53% | 66-67% | 36-40% | 56-60% |
| Frequenza di tutta la storia | 52% | 68% | 43% | 59% |

- **Tutto dipende dai due indizi.** Senza, i due conti semplici mettono davanti 45.000 (52-56%). Con la Power Law passa davanti 55.000, e anche la curva dei tassi spinge da quella parte.
- **Tutti gli indicatori insieme** spostano la frequenza storica di meno di un punto: oggi, per questa domanda, i dati in più non dicono quasi niente.
- **Quanto valgono queste letture.** Che cosa è successo nei giorni passati in cui la media dei quattro stava entro 2 punti da oggi:

| Livello sopra prima | Detto oggi | Successo dal 2014 | 2014-16 | 2017-20 | 2021-22 | 2023-25 |
|---|---|---|---|---|---|---|
| 55.000 prima di 45.000 | 51% | 53% (1.193 giorni) | 54% | 57% | 72% (79 giorni) | 45% |
| 55.000 prima di 40.000 | 73% | 71% (1.141 giorni) | 52% | 76% | 74% (58 giorni) | 77% |
| 60.000 prima di 45.000 | 40% | 55% (761 giorni) | 54% | 55% | 100% (43 giorni) | 47% |
| 60.000 prima di 40.000 | 62% | 62% (889 giorni) | 35% | 69% | 85% (46 giorni) | 68% |

- **Le due letture con 40.000 $ in passato sono tornate, tranne nel 2014-16.** Quella tra 45.000 e 60.000 no: diceva 45.000, è arrivato prima più spesso 60.000. Quella tra 45.000 e 55.000 vale una moneta.
- **La Power Law di oggi** abbasserebbe la probabilità ufficiale di scendere del 10% di 14, 25 e 20 punti entro 7, 30 e 90 giorni. È un'estrapolazione, quindi il numero ufficiale resta quello di V4.

![Giorni simili](simili_2026-12-24.png)

- **I 15 giorni passati più simili a oggi**, guardando tutti i gruppi di dati e distanti almeno un mese tra loro: 55.000 $ prima 10 volte su 15, 40.000 prima di 55.000 solo 2, 60.000 prima di 45.000 6. Dopo 30 giorni prezzo più alto 10 volte, in mediana +3,8%. Dopo 90 giorni 11 volte, +11,8%.
- **Quanto fidarsi:** in passato questo metodo non ha indovinato più della frequenza storica. Dal 2021, su 45.000 o 55.000 $, 41% contro 55%.

## 11. Che cosa cambia nelle previsioni quotidiane

- **Niente.** Nessuna ricerca ha superato i criteri fissati prima, quindi nessuna specifica nuova. Restano v2, v3.0, v3.1 e v4.0.
- La curva 5-30 anni e la correzione con la Power Law si possono confermare solo su prezzi che non hanno mai visto.

## 12. Limiti

- Gli stessi anni sono stati studiati cinque volte. I grandi ribassi osservati sono tre: ogni indizio che parla di ribassi poggia su pochi episodi.
- Più prove alzano l'asticella: con 3 miliardi di tentativi un effetto piccolo ma vero può restare nascosto. Dati e periodi nuovi aiutano più di altre combinazioni.
- Il 10% degli indicatori viene da serie corrette dopo, di cui non c'è la versione dell'epoca: sono entrati nella ricerca ma non potevano essere promossi.
- Le combinazioni a quattro sono state cercate in cinque domande su 51, con indicatori poco simili tra loro.
- Funding, open interest e conti long/short di Binance ci sono solo dal 2019-2021. Lo storico delle liquidazioni non è disponibile gratis e non c'è.
- La media dei quattro, la Power Law e la curva dei tassi come correzione sono idee nate dopo i risultati.
- **Correzione al codice dopo la pubblicazione del protocollo:** il comando `alberi`, solo descrittivo, si fermava per un errore di dimensioni (40 mercati contro 208). Una riga; le altre ricerche non cambiano.
- Ricerca, non un consiglio di investimento.

## 13. File

- [`risultati/`](risultati/): tutti i numeri di questa pagina. `dopo_*.csv` sono le aggiunte. Delle combinazioni a due, tre e quattro ci sono solo le migliori di ogni domanda; dei singoli, una riga per indicatore.
- Codice: [`scripts/v6/`](../../scripts/v6/). Per rieseguire, con `D`, `C` e `R` cartelle fuori dal repository, `O` gli export on-chain di V5 aggiornati, e `OMP_NUM_THREADS=1` per i comandi segnati con `*`:
  - `python scripts/v2/esperimenti.py` scarica i prezzi;
  - `python scripts/v6/esegui_v6.py prepara --dati D --out C`, poi `celle --out C`, `giudica --out C`, `alberi --out C *`, `taratura --dati D --out C *`;
  - `python scripts/v6/leggi_v6.py --out C`, `python scripts/v6/quaterne_v6.py --out C`;
  - `python scripts/v6/oggi_v6.py --dati D --onchain O --out R *`, `python scripts/v6/aggiunte_v6.py --out C --oggi R --giorno 2026-12-24 *`;
  - `python scripts/v6/pubblica_v6.py --out C --oggi R --giorno 2026-12-24`, `python scripts/v6/grafici_v6.py`.
- Impronte dei dati usati: [`fonti.json`](fonti.json). Yahoo, FRED ed exchange sono usati su richiesta del proprietario del repository; le loro condizioni non concedono la ripubblicazione dei dati.
- Prezzo: Explore21 (https://charts.explore21.com), CC BY 4.0.
- Sentiment: Alternative.me, Crypto Fear & Greed Index, https://alternative.me/crypto/fear-and-greed-index/
- Geopolitica: Dario Caldara e Matteo Iacoviello, Geopolitical Risk Index, CC BY, https://www.matteoiacoviello.com/gpr.htm
- Attenzione: Wikimedia, CC0. Posizioni: CFTC. Tassi: U.S. Treasury. Liquidità: Federal Reserve.
