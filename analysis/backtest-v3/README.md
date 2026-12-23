# Backtest V3: si arriva al 70%?

Eseguito il 23/12/2026. Regole fissate prima in [`protocollo.md`](protocollo.md) (commit `faa89a5`, precedente a ogni risultato). Risultati **storici esplorativi** dal 01/01/2017 al 07/12/2025, su un periodo già studiato in V1 e V2. La conferma può venire solo dalle previsioni in [`prospettico/`](prospettico/), partite il 23/12/2026.

## In breve

- **Direzione ogni giorno, da 1 giorno a 2 mesi: no.** Né la ricerca su circa 467.000 combinazioni né i modelli arrivano al 70%. A 1 giorno i modelli toccano il 54%, contro il 52% di chi dice sempre «su».
- **Direzione solo in certi giorni, a 2-4 settimane: forse.** Quando il prezzo è molto forte (oltre 2 deviazioni standard sopra la media a 50 giorni) dopo 14 giorni era più alto nel 72% dei casi, contro il 56%. Vale in tutti i periodi; dal 2022 è il 71,5%, ma il 64% contando solo episodi separati. E il segnale è stato scelto dopo aver visto i risultati e si accende 1 giorno su 7.
- **Direzione a 3 mesi: sì, appena.** La fase del ciclo di quattro anni azzecca il 70,0% (sempre «su»: 60,1%) e supera tutti i criteri fissati prima. Il margine è minimo e i cicli sono pochi: è un candidato, non una prova.
- **Direzione a 6 mesi e 1 anno: 78% e 86%** con la stessa regola, contro 65% e 74%. Le previsioni indipendenti sono 18 e 8: per protocollo non si può confermare niente.
- **Da 1 anno in su** il 70% è gratis: dal 2012 dire sempre «su» ha avuto ragione nel 76% dei casi a 1 anno, nell'83% a 2 e nel 99% a 3. Non serve un modello, e non dice niente sul futuro se la crescita rallenta.
- **Massimi e minimi di ciclo:** la distanza tra un ciclo e l'altro è molto regolare, circa 1.440 giorni. Prevedendoli con i soli cicli precedenti, l'errore va da 7 a 50 giorni. I casi sono tre.
- **Fasce di prezzo al 70%: sì**, da 1 giorno a 2 mesi. Dicono dove il prezzo resterà, non da che parte andrà.

## 1. Regole tecniche e macro

![Promesse](promesse.png)

- **Provate:** 141 condizioni, tutte le combinazioni di 1, 2 e 3 (circa 467.000), per 9 orizzonti, 2 finestre e 2 direzioni.
- **Nel passato** le migliori coppie azzeccavano dal 73% all'89%. **Nel trimestre dopo**, il 56% a 1 giorno, il 57% a 7 giorni, il 49% a 30 giorni, il 55% a 90 giorni.
- **Contro 300 mercati finti:** su 50 celle con dati, una è informativa e nessuna raggiunge l'obiettivo del 70%.
- **Quella che passa non convince.** Coppie a 60 giorni: 67,4% contro 57,7%, p corretto 0,010. Ma nel 2023-25 ha sbagliato tutte le chiamate. Il protocollo la promuove solo perché lì le previsioni indipendenti sono 3 e il controllo ne chiede almeno 10: è un difetto della regola che avevo scritto. Non viene seguita.
- **Qualcosa però c'è:** 22 celle su 50 hanno p singolo sotto 0,05; per caso ne aspetteremmo 2 o 3, anche se le celle si somigliano. La più interessante sul breve è quella delle condizioni singole a 14 giorni: 62,5% contro 55,6%, positiva in ogni periodo, 60,3% dal 2022, p corretto 0,063. Da qui nasce la sezione 3.
- **Cercate nel 2012-21 e provate nel 2022-25:** a 1 giorno nessuna delle 8 regole promosse resta al 70%; a 7 giorni il 7% di 430; a 30 giorni il 32% di 849; a 90 giorni il 45% di 1.304. Tra le dieci più solide per orizzonte, tutte le 10 che resistono tra 7 e 30 giorni usano il semestre dall'halving, spesso il quarto: la discesa dopo il massimo. A 60-90 giorni sono 6 su 13.
- **Cercate nel 2022-23 e provate nel 2024-25:** a 7 giorni il 15% di 103, a 30 giorni il 12% di 130, a 90 giorni 5 su 15. Usare solo il periodo dal 2022 non migliora: due anni contengono troppe coincidenze.

## 2. Modelli su tutte le variabili

- **540 celle:** logistica, boosting, foresta casuale, giorni simili e media dei quattro.
- **Quattro celle informative, tutte a 1 giorno**, nessuna al 70%:
  - foresta casuale, sempre in campo: 54,2-54,4% contro 51,9% (p corretto da 0,018 a 0,034);
  - boosting, solo quando si dice sicuro oltre il 60%: 58,0% su 821 giorni (p corretto 0,036).
- **Le probabilità sono gonfiate.** Quando un modello dice «almeno 70%», di solito (mediana delle celle) azzecca il 57% a 1 giorno, il 50% a 7, il 53% a 30 e il 63% a 90.
- **Macro:** aggiungere dollaro, tassi, liquidità e COT non migliora in modo sistematico.
- **Il 54% non paga i costi** (prova aggiunta dopo i risultati). Con lo 0,10% a ogni entrata o uscita, dal 2022 tre celle su quattro perdono; con lo 0,30% perdono tutte e quattro. La quarta, foresta con macro e tutto il passato, resta a +0,07% al giorno con lo 0,10%.
- **Buona parte è un effetto banale:** dire ogni giorno «il contrario di ieri» azzecca già il 53,0%, senza modello.

## 3. Il segnale di forza (aggiunto dopo i risultati)

![Forza](forza.png)

- **Segnale:** chiusura oltre 2 deviazioni standard sopra la media a 50 giorni. Si è acceso 682 giorni su circa 5.080 dal 2012 (13%); dal 2022 il 10%.
- **Quante volte il prezzo era più alto dopo:**
  - 7 giorni: 70,5% contro 55,4%; dal 2022 64,2% contro 51,9%;
  - 14 giorni: 72,4% contro 56,4%; dal 2022 71,5% contro 53,6%;
  - 30 giorni: 73,0% contro 57,4%; dal 2022 76,6% contro 54,0%.
- **Rendimento medio a 14 giorni:** +14,6% contro +4,0%; dal 2022 +5,2% contro +1,2%. Quando sbaglia perde in media il 9,6%, nel caso peggiore il 54%.
- **Prova severa:** tutte le 141 condizioni a 7 orizzonti giudicate insieme contro 400 mercati finti.
  - Dal 2012 il segnale a 7 giorni passa (p corretto 0,042 su 966 celle); a 14 giorni 0,13.
  - Solo dal 2017: 74,9% a 14 giorni, p corretto 0,20. Solo dal 2022 nessuna condizione passa.
- **Perché resta un «forse»:**
  - contando solo episodi separati, dal 2022 si scende al 64% a 14 giorni (22 episodi) e al 56% a 30 giorni (16);
  - l'ho scelto guardando gli stessi dati, quindi anche il p di 0,042 è ottimista;
  - non dice niente sugli altri 6 giorni su 7.
- **Condizioni simili** (RSI14 > 70, RSI7 > 80) danno numeri vicini: è lo stesso fenomeno, la forza che continua.
- **Il contrario di quanto si dice spesso:** «ipercomprato» non ha voluto dire discesa.
- **Pi Cycle acceso e prezzo sopra la Power Law** passano la stessa prova come segnali di discesa. Il primo si è acceso l'ultima volta nel 2021 e il secondo usa una retta nata guardando questi anni: non sono seguiti.

## 4. La fase del ciclo

![Fase del ciclo](fase_ciclo.png)

- **Regola:** si contano i giorni dall'ultimo halving e si guarda come è andato il prezzo, dallo stesso giorno in poi, nei cicli già conclusi. Se in somma è salito dice «su», altrimenti «giù». Nessun parametro stimato.

| Orizzonte | Azzeccate | Sempre «su» | Previsioni indipendenti | p corretto |
|---|---|---|---|---|
| 1 mese | 55,1% | 55,8% | 108 | 0,89 |
| 3 mesi | **70,0%** | 60,1% | 36 | 0,010 |
| 6 mesi | **78,4%** | 64,8% | 18 | 0,005 |
| 1 anno | **85,5%** | 73,8% | 8 | 0,010 |

- **Solo dal 2022:** 71,4% a 3 mesi (sempre «su» 59,1%), 85,9% a 6 mesi (73,0%), 92,5% a 1 anno (82,9%).
- **A 3 mesi passa il protocollo:** 2.223 giuste su 3.174, 63,7% nel 2017-19, 80,3% nel 2020-22, 65,6% nel 2023-25.
- **Quanto fidarsi, poco:**
  - bastavano 2 giorni sbagliati in più per scendere sotto il 70%;
  - nel 2023-25 il vantaggio è di 2 punti a 3 mesi e zero a 6 mesi e 1 anno, dove ha detto quasi sempre «su»;
  - il merito sta quasi tutto nell'aver detto «giù» nei due mercati orso del 2018 e del 2022;
  - partendo da giorni diversi, il risultato a 3 mesi su previsioni non sovrapposte va dal 56% all'80%;
  - l'idea del ciclo è nata guardando questi stessi anni, quindi i p sono ottimisti.
- **Altre durate, a 1 anno:** il vantaggio c'è solo per periodi tra 1.200 e 1.500 giorni, massimo a 1.350-1.400. Con quattro anni fissi al posto degli halving: 67,1%, 76,9% e 76,6%. È il ritmo di circa quattro anni che conta, non per forza l'halving.

### Prove aggiunte dopo i risultati

- **Mercati finti più severi**, con blocchi di giorni veri che conservano i trend di mesi: p tra 0,001 e 0,010 dai 3 mesi in su. A 1 mese resta nullo.
- **Filtri** (parlare solo se i cicli passati sono unanimi, o se la SMA200 è d'accordo): a 3 mesi 67,7%, 72,7% e 70,9%. Nel 2023-25 fanno peggio del caso. Non migliorano in modo affidabile, quindi non sono usati.

## 5. Massimi e minimi

![Ciclo](ciclo.png)

- **Con la definizione scritta prima** (massimo e minimo dentro ogni epoca tra due halving) **la previsione fallisce:** errore medio di 554 giorni sul massimo e 196 sul minimo, non migliore del caso (p 0,69 e 0,64). Il motivo: nel 2020-24 il prezzo più alto dell'epoca è quello di marzo 2024, già parte del ciclo dopo.
- **Con una definizione diversa, scelta dopo** (il massimo prima di un crollo oltre il 75%, e il suo minimo), il ritmo si vede:

| Evento | Atteso, dai soli cicli prima | Reale | Errore |
|---|---|---|---|
| Minimo 2018 | 26/01/2019 | 15/12/2018 | −42 giorni |
| Massimo 2021 | 28/12/2021 | 08/11/2021 | −50 giorni |
| Minimo 2022 | 28/11/2022 | 21/11/2022 | −7 giorni |
| Massimo 2025, provvisorio | 26/10/2025 | 06/10/2025 | −20 giorni |

- **Quanto è raro:** una regolarità così, nei mercati finti con almeno tre crolli, capita in meno dell'1% dei casi con soglie di crollo del 60%, 70% e 75%. Con soglia dell'80% sparisce (p 0,10-0,16), perché il crollo del 2022 si è fermato al 77%.
- **Il livello si prevede peggio della data:** il minimo del 2022 era atteso a 10.712 $, è stato 15.766 $ (−32%).
- **Segnali famosi**, contati per ciclo:
  - Pi Cycle come massimo: 63% dei giorni seguiti da un dimezzamento entro un anno, contro il 24% di base, ma nel 2024-25 non si è mai acceso;
  - RSI settimanale oltre 70 come massimo: 21%, peggio del caso;
  - Mayer sotto 0,8 come minimo: 37%, peggio del 60% di base;
  - sotto la media a 200 settimane: 65%, quasi uguale alla base.
- **Prossime date**, se il ritmo continua: minimo intorno al 23-25/10/2026, massimo intorno al 16/09/2029, minimo intorno al 04/10/2030. Con tre casi alle spalle l'incertezza vera è di mesi, non di giorni.
- **La prima data è già passata.** Non è stata controllata: i prezzi dopo il 07/12/2025 sono fuori da questo studio.

## 6. Fasce al 70%

![Fasce](fasce_70.png)

- **Scalate sulla volatilità recente (EWMA):** 27 affermazioni su 30 rispettano i limiti fissati prima, e tutte e 25 fino a 60 giorni. Frequenza reale tra 67% e 73%.
- **Quantili storici fissi:** solo 10 su 30. Erano strette nel 2017-19 (59% a 7 giorni) e troppo larghe nel 2023-25 (83%).
- **Ampiezza tipica della fascia di chiusura:** da −2,4% a +2,8% a 1 giorno, da −6,7% a +9,8% a 7 giorni, da −14,5% a +29,6% a 30 giorni.
- **A 90 giorni** tre affermazioni su cinque non passano.

## 7. Che cosa parte da oggi

- **Specifica v3.0 congelata:** [`prospettico/specifica_v3.0.json`](prospettico/specifica_v3.0.json). Ogni giorno emette la direzione dalla fase del ciclo a 90, 180 e 365 giorni e le fasce al 70% a 1, 7, 14, 30, 60 e 90 giorni.
- **Specifica v3.1 congelata:** [`prospettico/v3.1/`](prospettico/v3.1/specifica_v3.1.json). Ogni giorno registra se il segnale di forza è acceso; se lo è, dice «su» a 7, 14 e 30 giorni. Il 22/12/2026 era spento.
- **Prima emissione:** chiusura del 22/12/2026. Riassunto sempre aggiornato: [`STATO.md`](../backtest-v2/prospettico/STATO.md).
- **Quando si saprà qualcosa:** le fasce brevi in poche settimane. Il segnale di forza dà circa 5-6 episodi l'anno. La direzione a 3 mesi 4 prove l'anno: servono anni.

## Limiti

- **Nove anni, due mercati orso.** Per la direzione oltre i 3 mesi il campione è questo e non si allarga con più tentativi.
- **Non usati:** dati orari, on-chain, derivati, azioni, oro e altre crypto. Mancano diritti d'uso o versioni storiche verificate.
- **Il campione dopo l'08/12/2025 non è stato aperto.** La sola informazione nota è che il prezzo è sceso.
- **Azzeccare non è guadagnare.** Una regola giusta 7 volte su 10 può perdere se le altre 3 costano di più. Ricerca, non un consiglio di investimento.

## Rifare i conti

- `python scripts/v3/esegui.py` elenca i comandi. I prezzi non sono nel repository: vedi [`fonti.json`](fonti.json) e il registro di V2.
- Tabelle complete in [`risultati/`](risultati/). I file `dopo_*` contengono le prove aggiunte dopo i risultati.
- Data: Explore21 (https://charts.explore21.com), CC BY 4.0, https://charts.explore21.com/bitcoin-price. Serie ufficiali: Tesoro USA, Federal Reserve, CFTC.
