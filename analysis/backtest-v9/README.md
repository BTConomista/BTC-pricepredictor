# Backtest V9: tutti i metodi provati finora, con 164 regole su quanto budget usare

Eseguito il 29/12/2026. Regole fissate prima in [`protocollo.md`](protocollo.md) ed elenco dei budget in [`regole_budget.csv`](regole_budget.csv). Risultati **storici esplorativi** fino al 07/12/2025. Quello che è stato deciso o aggiunto **dopo** è nella sezione 14.

## In breve

- **Decidere quanto puntare, da solo, non porta in positivo.** Dal 2023, su 100 metodi, sono in guadagno 36 puntando sempre tutto e 32 in media con le 159 regole di budget. Dal 2024, 33 e 31.
- **Una regola sola ne porta tanti in guadagno, il ciclo dell'halving:** 67 su 100 dal 2023 e 63 dal 2024. Ma porta in guadagno anche 91 e 85 segnali tirati a sorte su 100: è una previsione sul mercato, non un modo di gestire i soldi, e si appoggia su tre cicli.
- **I segnali tirati a sorte, con gli stessi budget, vanno meglio dei metodi veri:** 42 su 100 dal 2023 puntando tutto e 38 con le regole.
- **Puntare di più quando la previsione è più sicura non cambia niente:** in 16 modi di farlo sono in guadagno sempre tra 42 e 45 modelli su 100. Le previsioni sicure al 70% o più hanno avuto ragione 58 volte su 100. Dire sempre «su», negli stessi giorni, 61.
- **Seguire gli ultimi risultati nemmeno:** usando un metodo solo dopo 90 giorni buoni, 34 su 100. La martingala arriva a 45, ma con i segnali a sorte a 52.
- **Notizie e sentiment non bastano:** come metodi 34 su 100; dentro i modelli fanno sbagliare un po' di più.
- **Quello che il budget sa fare è limitare i danni.** Scegliendo la regola sui risultati passati del metodo, la caduta peggiore tipica scende dal 47% al 21%.
- **Conta di più da che parte si sta.** Chi compra e basta è in guadagno 77 volte su 100 dal 2023, chi vende e basta 4.
- **Nessuna regola convince fino in fondo.** L'halving è l'unica che supera il controllo della fortuna fissato prima: in otto anni un aiuto così esce per caso 1 volta su 100. Con un controllo più severo, che lascia al mercato i suoi crolli lunghi un anno, 25 volte. Dal 2023 non si distingue dal caso con nessuno dei due.
- **E questo giro sta andando male:** è rientrata il 21/10/2026 a 82.946 $, e da allora Bitcoin ha perso il 41%. Le altre tre volte, nell'anno dopo il rientro, non era mai sceso più del 16%.
- **Nessun metodo, con nessun budget, supera nemmeno il primo.** E neppure la media di tutte le regole insieme.
- **Che cosa è andato in positivo per davvero:** tenere Bitcoin, anche solo in parte. Dal 2023 +444% con tutto il capitale e +153% con metà, dimezzando le cadute. Metà tenuta e metà nel modello a ore di V8: +220%.
- **17 metodi conosciuti su 73 sono in guadagno in ogni periodo,** anche da quando Trump è in carica. Per caso ce ne sarebbero 9; averne 17 o più capita 7 volte su 100 (sezione 8).
- **Attenzione alla data.** I conti si fermano al 7/12/2025, con Bitcoin a 90.405 $. Il 29/12/2026 è a 48.987 $. Contato fino a oggi, chi tiene avrebbe +195% dal 2023 invece di +444%, +16% dal 2024 invece di +114%, e −52% da quando Trump è in carica invece di −11%.

## 1. Che cosa si è provato

- **9.729.408 metodi**: i 5,6 milioni di V8, le combinazioni di indicatori di V5 e V6, i modelli che danno una probabilità da V3 a V8, le scommesse a due livelli (prima 45.000 o prima 55.000), più 60 mila regole nuove su notizie e sentiment e 566 mila incroci tra notizie e metodi di V8.
- **164 regole di budget per ognuno**: fisso (100, 50, 25, 10%), in base alla probabilità di avere ragione, agli ultimi risultati, al rischio, a come va la giocata, al mercato, ai modelli, alle notizie; due regole insieme; tutte insieme; e 5 budget tirati a sorte, come controllo.
- In tutto **1,6 miliardi di tentativi**. Il budget va da 0 a 100% del capitale, si decide ogni giorno a mezzanotte UTC guardando solo il passato, e ogni cambio costa lo 0,10%.
- **Periodi:** dal 2023 e dal 2024, come chiesto. Donald Trump è stato eletto il 5/11/2024 ed è in carica dal 20/01/2025: si guarda anche da lì in poi.
- **Il confronto più importante:** 24.000 segnali **tirati a sorte**, con le stesse 164 regole. Quello che succede anche a loro non è merito del metodo.

## 2. Quanto spesso si va in positivo

![Quanti metodi vanno in positivo con ogni tipo di budget](positivi.png)

Su 100 metodi, quanti sono in guadagno dopo i costi. Primo numero: metodi veri. Secondo: segnali tirati a sorte. È la media tra le famiglie di metodi: ognuna pesa uguale, che abbia cento metodi o un milione.

| Metodi in positivo su 100, veri / tirati a sorte | Dal 2023 | Dal 2024 | Dall'elezione di Trump | Da Trump in carica |
|---|---|---|---|---|
| Tutto il budget, sempre | 36 / 42 | 33 / 39 | 29 / 36 | 27 / 36 |
| Un quarto del budget, sempre | 38 / 46 | 37 / 45 | 34 / 43 | 31 / 42 |
| Media delle 159 regole | 32 / 38 | 31 / 36 | 27 / 33 | 24 / 30 |
| Budget tirati a sorte | 36 / 42 | 33 / 39 | 30 / 37 | 29 / 37 |
| La regola migliore finora, scelta prima, tra tutte | 55 / 81 | 55 / 79 | 51 / 71 | 42 / 60 |
| Lo stesso, solo tra le 97 che guardano il metodo | 33 / 38 | 34 / 36 | 31 / 32 | 22 / 24 |
| Almeno una regola in positivo, col senno di poi | 89 / 96 | 91 / 97 | 92 / 98 | 93 / 99 |
| Tutto il budget, costi dimezzati (0,05%) | 40 / 43 | 38 / 41 | 34 / 38 | 32 / 38 |
| Tutto il budget, senza costi | 48 / 44 | 46 / 43 | 44 / 41 | 42 / 41 |
| Tutto il budget, meglio dei titoli di Stato | 28 / 39 | 25 / 34 | 20 / 30 | 19 / 29 |
| Tutto il budget, meglio di chi tiene | 1 / 1 | 2 / 5 | 12 / 22 | 56 / 57 |

- **Con tutto il budget, sempre:** dal 2023 ne guadagnano 36 su 100. Tra i segnali tirati a sorte 42. Il metodo tipico perde il 24%, e il 18% dal 2024.
- **Contando i metodi uno per uno** sono 48 su 100 dal 2023 e 46 dal 2024. Il numero lo fanno i gruppi più grandi: coppie e terne di V8 (55 metodi su 100, in guadagno 35 volte su 100) e combinazioni di indicatori di V5 (33 metodi su 100, in guadagno 76 volte su 100; dicono quasi sempre «su»).
- **Le regole di budget non ne portano di più in guadagno.** La media delle 159 regole è 32 su 100.
- **Scegliendo ogni volta la regola che fino ad allora aveva reso di più** si sale a 55, ma i segnali a sorte salgono a 81: a vincere è quasi sempre la regola dell'halving, che è una previsione sul mercato. Tra le sole regole che guardano il metodo si resta a 33.
- **Sceglierla per un'intera famiglia di metodi,** invece che metodo per metodo, non cambia: lasciando fuori l'halving, dal 2023 si passa da 36 a 37 su 100 e dal 2024 si resta a 33 ([`regola_per_famiglia.csv`](risultati/regola_per_famiglia.csv)).
- **Quello che il budget sa fare è perdere meno.** Con la regola scelta sul passato, tra quelle che guardano il metodo, 64 metodi su 100 vanno meglio che a budget pieno, e la caduta peggiore tipica scende dal 47% al 21%.
- **Col senno di poi** 89 metodi su 100 hanno almeno una regola che li porta in guadagno. Ne hanno una anche 96 segnali a sorte su 100. Con 159 prove se ne trova quasi sempre una, ma non si sa prima quale.
- **I metodi veri vanno peggio dei segnali a sorte perché operano di più:** muovono l'intero capitale 148 volte l'anno contro 37. Senza costi ne guadagnano 48 contro 44. Tra chi opera altrettanto la differenza è piccola: 48 contro 43 con meno di 25 giri del capitale l'anno, 38 contro 41 tra 25 e 100.

### Per tipo di metodo

![Quanti metodi vanno in positivo, per tipo](famiglie.png)

Quanti in guadagno dal 2023 su 100, media tra le famiglie di ogni gruppo:

| Metodi | Quanti | Tutto il budget | Regola scelta prima, tra tutte | Tra quelle che guardano il metodo | Col senno di poi |
|---|---|---|---|---|---|
| regole semplici di V8 | 344.718 | 32% | 50% | 30% | 88% |
| coppie e terne di V8 | 5.202.582 | 34% | 56% | 34% | 96% |
| modelli di probabilità | 168.330 | 45% | 72% | 42% | 97% |
| combinazioni di indicatori di V5 | 3.155.313 | 78% | 84% | 65% | 99% |
| notizie e sentiment | 61.846 | 34% | 64% | 32% | 95% |
| notizie insieme ai metodi di V8 | 561.988 | 33% | 44% | 33% | 97% |
| modelli a ore di V8 | 2.596 | 33% | 39% | 33% | 52% |
| scommesse a due livelli | 24.212 | 47% | 78% | 42% | 95% |
| un modello giudica i metodi | 44.081 | 29% | 45% | 28% | 94% |
| budget diviso tra metodi | 348 | 35% | 55% | 34% | 87% |
| segnali tirati a sorte | 24.180 | 42% | 77% | 36% | 97% |

- **Le combinazioni di V5 sono in guadagno 78 volte su 100 perché dicono quasi sempre «su».** Il guadagno viene dalla salita di Bitcoin: solo 5 su 100 fanno meglio di chi tiene.
- **Sopra i segnali a sorte (42) ci sono anche** scommesse a due livelli (47) e modelli di probabilità (45). Ma restano sotto la metà.
- **Tutti gli altri tipi stanno sotto,** tra 29 e 35 su 100, perché operano di più e pagano più costi.
- **Con la regola di budget scelta sul passato, tra quelle che guardano il metodo, nessun tipo va in guadagno più spesso di prima.** Con tutte le regole salgono tutti, e i segnali a sorte più degli altri: è l'effetto della regola dell'halving.

### Ogni tipo di metodo con ogni tipo di budget

![Quanti metodi vanno in positivo, per tipo di metodo e di budget](matrice.png)

- **Nessun tipo di budget trasforma un tipo di metodo da perdente a vincente.** Il salto più grande rispetto a «tutto il budget, sempre» è di 5 metodi su 100: tutte le regole insieme, su «scommesse a due livelli» (da 47 a 52).
- **Ai segnali tirati a caso succede lo stesso:** tutte le regole insieme li portano da 42 a 49.
- **La colonna «probabilità» è bassa** perché quelle regole fermano del tutto molti metodi, che così non guadagnano e non perdono.
- Ogni famiglia di metodi con ognuna delle 164 regole è in [`famiglie_e_regole.csv`](risultati/famiglie_e_regole.csv).

## 3. Da che parte si sta conta più del budget

| In positivo su 100, veri / tirati a sorte | Dal 2023 | Dal 2024 | Dall'elezione di Trump | Da Trump in carica |
|---|---|---|---|---|
| solo compra | 77 / 97 | 64 / 83 | 43 / 56 | 29 / 33 |
| compra e vende allo scoperto | 21 / 28 | 22 / 31 | 25 / 34 | 27 / 36 |
| solo vende allo scoperto | 4 / 0 | 7 / 3 | 17 / 17 | 31 / 39 |

- **Chi compra e basta** è in guadagno 77 volte su 100 dal 2023. **Chi vende e basta,** 4.
- **Non è bravura:** i segnali a sorte che comprano e basta ci riescono 97 volte su 100. Dal 2023 Bitcoin è salito del 444%.
- **Da Trump in carica il vantaggio sparisce:** Bitcoin è sceso dell'11% e chi compra e basta guadagna 29 volte su 100, chi vende e basta 31.
- Cambiare lato sposta decine di metodi su 100. Cambiare budget, pochi.

## 4. Quali regole di budget aiutano

![Abilità aggiunta prima e dopo il 2023](abilita.png)

- **Due regole su 159 superano la soglia fissata prima, ma in realtà sono una sola: il ciclo dell'halving.** L'altra, «ogni mese la regola che finora ha reso di più su questo metodo», sceglie proprio lui: nel 2025 era in testa per 50 metodi su 100, e nessun'altra regola arrivava a 4. Rifatta senza l'halving, la probabilità che sia fortuna passa da meno dell'1% al 97%.
- **Contando anche la scelta dei mesi, la supera ancora.** Un aiuto così grande, in otto anni, esce per caso 1 volta su 100, contando tutte le 164 regole e 56 coppie di mesi (vendere tra il 12 e il 24, ricomprare tra il 24 e il 36).
- **Con un controllo più severo non passa.** Quello fissato prima gira a sorte il segno di ogni settimana, e così cancella i crolli lunghi. Bitcoin in otto anni ne ha avuti due, di un anno l'uno e a quattro anni di distanza: a una regola che sta fuori un anno ogni quattro basta beccare quelli. Lasciando il mercato com'è, e spostando nel tempo il calendario delle 44 regole su mercato, notizie e modelli, una così bella esce per caso 25 volte su 100.
- **Dal 2023 non si distingue dal caso con nessuno dei due** (99 e 98 volte su 100): ha fatto una sola operazione. E i crolli del 2018 e del 2022 si conoscevano già, quando la regola è stata scritta.
- **Le altre 157 non superano nemmeno il primo.** 112 su 159 migliorano i metodi sia prima sia dopo il 2023, ma di poco: quanto basta a dire che fanno operare di meno, non che scelgano i momenti giusti. La più vicina, «modelli di apprendimento automatico, tutto a 5 punti dal solito», esce per caso 6 volte su 100.
- Tabelle: [`controllo_in_piu.csv`](risultati/controllo_in_piu.csv), [`regole_spostate.csv`](risultati/regole_spostate.csv) (il controllo più severo, regola per regola) e [`in_testa.csv`](risultati/in_testa.csv).

### Le regole che portano più metodi in guadagno

Dal 2023, media tra le famiglie di metodi. «Salvati»: su 100 metodi in perdita a budget pieno, quanti finiscono in guadagno. «Rovinati»: su 100 in guadagno, quanti finiscono in perdita o fermi.

| Budget | Dal 2023, veri / a sorte | Dal 2024 | Salvati | Rovinati | Capitale usato |
|---|---|---|---|---|---|
| tutto, sempre | 36 / 42 | 33 / 39 |  |  | 39% |
| con il ciclo dell'halving (compra nei mesi 0-18 e 30-48) | 67 / 91 | 63 / 85 | 52 | 3 | 20% |
| ogni mese la regola che finora ha reso di più su questo metodo | 56 / 83 | 54 / 79 | 39 | 11 | 17% |
| con la tendenza dei 50 giorni | 48 / 63 | 40 / 51 | 24 | 8 | 20% |
| più acquisti lontano dal massimo storico (tutto a −50%) | 47 / 61 | 41 / 48 | 21 | 2 | 19% |
| giornali di economia: con il tono | 47 / 61 | 46 / 59 | 21 | 3 | 19% |
| martingala: raddoppia dopo ogni perdita, da un trentaduesimo | 45 / 52 | 46 / 54 | 20 | 11 | 5% |
| solo con VIX sopra 20 | 42 / 45 | 37 / 40 | 15 | 12 | 7% |

- **La prima è di gran lunga il ciclo dell'halving:** da 36 a 67 su 100. Ma con i segnali a sorte arriva a 91: dal 2023 lascia quasi solo comprare, e Bitcoin è salito. Più sotto si vede perché è fragile.
- **Tutte quelle in cima aiutano i segnali a sorte almeno quanto i metodi veri.** Non riconoscono i segnali buoni: fanno stare dalla parte giusta del mercato, o fanno puntare pochissimo.

### Per tipo di budget

L'abilità è il guadagno in più rispetto a tenere sempre la stessa quantità media di Bitcoin, in errori standard.

| Tipo di budget | In positivo, veri / a sorte | Fermi | Salvati | Rovinati | Abilità in più, veri / a sorte | Capitale usato |
|---|---|---|---|---|---|---|
| Fisso | 37 / 45 | 0% | 3% | 0% | +0,02 / +0,02 | 20% |
| Probabilità di avere ragione | 23 / 30 | 38% | 3% | 42% | +0,57 / −0,24 | 8% |
| Ultimi risultati | 32 / 38 | 8% | 7% | 24% | +0,28 / −0,06 | 18% |
| Rischio | 32 / 35 | 8% | 2% | 15% | +0,14 / −0,05 | 23% |
| Dentro la giocata | 34 / 40 | 3% | 6% | 15% | +0,05 / −0,06 | 23% |
| Solo nei climi favorevoli | 33 / 36 | 16% | 9% | 25% | +0,53 / −0,37 | 12% |
| Mercato | 38 / 44 | 1% | 10% | 13% | +0,19 / +0,01 | 22% |
| Secondo altri modelli | 35 / 40 | 0% | 5% | 12% | +0,01 / −0,16 | 19% |
| Notizie e sentiment | 36 / 41 | 1% | 8% | 15% | +0,16 / −0,02 | 19% |
| Tirato a sorte | 36 / 42 | 0% | 6% | 11% | +0,08 / −0,07 | 20% |
| Due regole insieme | 29 / 34 | 23% | 6% | 31% | +0,36 / −0,35 | 10% |
| Con meno cambi | 32 / 39 | 12% | 3% | 15% | +0,15 / −0,16 | 17% |
| Tutte insieme | 38 / 49 | 2% | 10% | 10% | +0,21 / −0,08 | 16% |

**Perché alcune sembrano aiutare:** fanno operare di meno. Qui sotto l'abilità in più di ogni tipo di budget, con i metodi divisi per quante volte l'anno comprano o vendono l'intero capitale:

| Giri del capitale in un anno | In positivo a budget pieno | Fisso | Probabilità di avere ragione | Ultimi risultati | Rischio | Solo nei climi favorevoli | Mercato | Notizie e sentiment |
|---|---|---|---|---|---|---|---|---|
| fino a 25 | 48% | +0,01 | −0,27 | −0,05 | −0,09 | −0,33 | +0,03 | +0,01 |
| da 25 a 100 | 38% | +0,02 | −0,06 | +0,02 | −0,03 | −0,08 | +0,08 | +0,06 |
| da 100 a 250 | 32% | +0,02 | +0,53 | +0,25 | +0,14 | +0,53 | +0,19 | +0,14 |
| oltre 250 | 13% | +0,03 | +3,40 | +1,51 | +0,92 | +3,21 | +0,73 | +0,68 |

- **Tra chi opera poco le regole non aggiungono niente, o tolgono.** L'aiuto è tutto tra chi muove il capitale più di 100 volte l'anno.
- **Vale anche per regole che sembrano furbe.** «Solo con VIX sopra 20» porta i metodi in guadagno da 36 a 42 su 100, e taglia le operazioni da 148 a 34 giri del capitale l'anno. Prima dei costi sono 49 su 100 contro 48.

### La regola dell'halving

- **Che cosa fa:** compra nei primi 18 mesi dopo l'halving e dal trentesimo in poi, sta fuori nei 12 mesi in mezzo.
- **In otto anni ha comprato 2 volte e venduto 3.** Fuori dal 9/01/2018 all'8/01/2019 (Bitcoin −73%), dall'11/11/2021 all'11/11/2022 (−74%) e dal 20/10/2025 (−17% fino al 7 dicembre).
- **Dal 2023 ha fatto una sola operazione,** la vendita del 20/10/2025. Applicata a chi tiene: +553% invece di +444% dal 2023, +157% invece di +114% dal 2024.
- **Dal 2024 dipende tutto da quella vendita.** Vendendo al mese 19 invece che al 18, dal 2024 farebbe +116%; al mese 20, +114%, come chi tiene. Tutte le date provate sono in [`halving_altri_mesi.csv`](risultati/halving_altri_mesi.csv).
- **È una previsione sul mercato, non una regola di budget.** Per questo fa salire anche i segnali tirati a sorte. Si appoggia su tre cicli.
- **Questo giro sta andando male.** È uscita il 20/10/2025 a 108.684 $ ed è rientrata il 21/10/2026 a 82.946 $. Da allora Bitcoin ha perso il 41%, e nel momento peggiore il 50%. Le altre tre volte (2015, 2019, 2022), nell'anno dopo il rientro, non era mai sceso più del 16%. Tabella: [`halving_rientri.csv`](risultati/halving_rientri.csv).

## 5. Puntare di più quando la previsione è più sicura

- **Una previsione più sicura non ha ragione più spesso di chi dice sempre «su».** Dal 2023, tutti i modelli insieme (le combinazioni di V5 a parte):
  - quasi indeciso, 50-52,5%: ragione il 50,9% delle volte, dicendo sempre «su» il 54,0%;
  - sicuro al 60-65%: 56,7% contro 58,0%;
  - sicuro al 70% o più: 58,0% contro 61,3%.
- **La stessa probabilità si può leggere in tanti modi.** Se un modello dice 55% di salita a 7 giorni, con Bitcoin che oscilla del 45% l'anno:
  - «tutto sul lato più probabile» compra con il 100%;
  - «in proporzione» (niente al 50%, tutto al 60%) con il 50%;
  - «Kelly» vorrebbe il 200%, ma senza leva si ferma al 100%; «un decimo di Kelly» mette il 20%;
  - «solo oltre il 60%» non compra.

**Il risultato non cambia quasi mai.** Qui 1.932 modelli, da V3 a V8 più quelli con le notizie, seguiti o al contrario, in 16 modi di trasformare la stessa probabilità in budget. Quanti in guadagno su 100:

| Come si usa la probabilità | Dal 2023 | Dal 2024 | Otto anni |
|---|---|---|---|
| tutto sul lato più probabile | 45 | 43 | 38 |
| solo oltre il 55% | 44 | 43 | 38 |
| solo oltre il 60% | 44 | 43 | 37 |
| in proporzione: niente al 50%, tutto al 60% | 45 | 44 | 39 |
| Kelly | 45 | 43 | 38 |
| un decimo di Kelly | 45 | 44 | 42 |
| corretta con i risultati passati, in proporzione | 45 | 44 | 40 |
| solo il 20% dei giorni più convinti dell'ultimo anno | 43 | 42 | 39 |

- **Tra il modo migliore e il peggiore dei 16 ci sono 3 metodi su 100** dal 2023 (da 42 a 45). Se la probabilità non dice quando il modello ha ragione, puntare di più nei giorni sicuri non aiuta.
- **Le combinazioni di indicatori di V5 vanno in positivo 89 volte su 100** puntando sul lato più probabile, ma perché dicono quasi sempre «su». Se contano solo gli scostamenti dal solito, scendono a 57.

### Ogni modello, uno per uno

L'elenco dei 2.322 modelli, ognuno con il budget pieno e con la sua regola, è in [`modelli_uno_per_uno.csv`](risultati/modelli_uno_per_uno.csv). Qui comprano e vendono, tutto sul lato che danno più probabile. L'ultima colonna usa la regola che fino ad allora aveva reso di più a quel modello, tra quelle che guardano solo i suoi risultati.

| Modelli | Quanti | In positivo dal 2023 · 2024 | Guadagno tipico dal 2023 · 2024 | Con una regola di budget |
|---|---|---|---|---|
| 15 algoritmi di V8 | 810 | 55% · 58% | +14% · +18% | +7% · +6% |
| gli stessi, con le notizie | 270 | 51% · 55% | +3% · +11% | +6% · +5% |
| già addestrati da altri (Chronos, TimesFM) | 16 | 25% · 31% | −29% · −24% | −26% · −6% |
| regole di V3 | 54 | 59% · 63% | +26% · +25% | +12% · +10% |
| modelli di V3 | 180 | 74% · 74% | +70% · +38% | +26% · +16% |
| logistiche di V4 | 30 | 67% · 73% | +156% · +100% | +10% · +22% |
| un indicatore alla volta (V5) | 390 | 92% · 94% | +444% · +114% | +90% · +46% |
| le migliori combinazioni di V6 | 62 | 100% · 94% | +441% · +118% | +65% · +56% |
| tutti gli indicatori insieme (V6) | 510 | 97% · 98% | +444% · +114% | +31% · +58% |

- **659 modelli su 2.322 dal 2023 hanno detto sempre «su»:** il loro +444% è quello di chi tiene Bitcoin e basta. Tra quelli con tutti gli indicatori insieme sono 442 su 510.
- **Le notizie dentro gli stessi algoritmi non aiutano.** Stesso algoritmo, stessi giorni, con e senza notizie: dal 2023 fa meglio con le notizie 49 volte su 100 se ha tutti i dati e 53 se ha solo il prezzo, come una moneta. Su otto anni va in positivo il 40% invece del 51%, e il 44% invece del 54%.
- **La regola di budget migliora 41 modelli su 100 dal 2023 e 38 dal 2024,** senza contare quelli che dicono sempre «su».
- **Se la regola si sceglie tra tutte e 159, migliora 94 volte su 100.** Ma 95 volte su 100 la regola scelta è quella dell'halving: è una previsione sul mercato, non un modo di gestire il budget (sezione 4).
- **Dal 2023 e dal 2024 nessuno si distingue dalla fortuna.** Contando tutti e 2.322, ognuno nelle versioni «compra e vende» e «solo compra», un risultato bravo come quello del migliore esce per caso 93 volte su 100 dal 2023 e 94 dal 2024.
- **Quello che ci va più vicino, su otto anni:** Bayes ingenuo, un giorno avanti, con le posizioni aperte e i flussi di Binance e due anni di memoria. +13.320%. Tra questi modelli uno così esce per caso 6 volte su 100; contando tutti i metodi di V8, 75. Tre motivi per non fidarsi: quasi tutto è arrivato nel 2018-22; dal 2023 fa +240%, meno del +444% di chi tiene Bitcoin; lo stesso algoritmo con tutto il passato in memoria ha perso il 59%.

**E se l'ordine parte in ritardo?** Per chi decide una volta al giorno non cambia quasi niente. Comprando 1, 2 o 4 ore dopo il segnale restano in guadagno 59 modelli su 100 dal 2023, come comprando subito, e 62 o 63 su 100 dal 2024. Il guadagno tipico dal 2023 scende da +31% a +29%. Tabella: [`ritardo.csv`](risultati/ritardo.csv). Per il modello a ore è diverso: entrando un'ora dopo il vantaggio sparisce (V8).

### Un giudice che decide quando fidarsi

Un secondo modello guarda ogni metodo alle 00:00 (come è andato di recente, com'è il mercato, notizie e sentiment) e stima la probabilità che il suo segnale sia giusto nei cinque giorni dopo. Su quella decide il budget. Impara da 2.200 metodi insieme e si riaddestra ogni sei mesi, sul solo passato.

- **Fa perdere meno.** Tutti i 2.200 metodi in parti uguali, dal 2023, perdono il 33%. Dando budget solo al 20% dei giorni in cui il giudice è più convinto (la versione migliore, con le notizie) perdono l'1%.
- **Ma solo perché fa operare di meno:** 50 giri del capitale l'anno invece di 133. Prima dei costi non sceglie meglio del caso: in otto anni la fortuna farebbe altrettanto più di 44 volte su 100, in ognuna delle 20 versioni.
- **Azzecca il 50,9% delle volte** nella versione migliore. Senza guardare niente si sta al 50,0%.

## 6. Seguire gli ultimi risultati

| Budget | Dal 2023, veri / a sorte | Dal 2024 | Salvati | Rovinati | Capitale usato |
|---|---|---|---|---|---|
| tutto, sempre | 36 / 42 | 33 / 39 |  |  | 39% |
| solo se è in guadagno negli ultimi 30 giorni | 36 / 43 | 32 / 34 | 11 | 20 | 17% |
| solo se è in guadagno negli ultimi 90 giorni | 34 / 41 | 35 / 40 | 9 | 21 | 17% |
| solo se è in guadagno in un anno | 32 / 40 | 33 / 41 | 6 | 23 | 16% |
| solo se è in perdita negli ultimi 90 giorni | 35 / 39 | 30 / 36 | 10 | 21 | 22% |
| fermo dopo 3 giocate perse di fila, finché non ne azzecca una | 34 / 41 | 32 / 39 | 3 | 11 | 33% |
| solo dopo una giocata persa | 35 / 44 | 34 / 41 | 13 | 23 | 20% |
| martingala: raddoppia dopo ogni perdita, da un trentaduesimo | 45 / 52 | 46 / 54 | 20 | 11 | 5% |
| antimartingala: raddoppia dopo ogni vincita, da un ottavo | 33 / 41 | 31 / 38 | 6 | 20 | 11% |
| meno budget man mano che il metodo scende dal massimo, zero a −20% | 13 / 11 | 12 / 10 | 1 | 67 | 3% |

- **Seguire chi è in forma non porta più metodi in guadagno.** Usandoli solo dopo 90 giorni buoni: 34 su 100, contro 36 a budget pieno. Ne salva 9 ogni 100 in perdita, ma ne rovina 21 ogni 100 in guadagno.
- **Nemmeno il contrario:** solo dopo 90 giorni cattivi, 35.
- **La martingala sembra la migliore,** 45. Ma con i segnali a sorte fa ancora meglio, 52. Parte da un trentaduesimo del capitale e in media ne usa il 5%: paga pochi costi, e il metodo tipico perde comunque il 9%.
- **Ridurre man mano che si perde** ferma quasi tutti: 66 su 100 dal 2023 non ripartono più, 13 sono in guadagno.

## 7. Notizie e sentiment

- **Che cosa c'è dentro:** 367 mila titoli dal 2011 con il tono dato da un modello linguistico, Twitter, Reddit e Bitcointalk, i post di Donald Trump, l'incertezza su dazi e guerre, i giornali di economia, Fear & Greed di cripto e azioni, i piccoli investitori (AAII), le opzioni di Chicago.
- **Aggiunte agli stessi 15 algoritmi, le notizie li peggiorano.** Su otto anni l'errore (Brier) sale di 0,021 se prima si usava solo il prezzo e di 0,007 se si usava già tutto il resto. Succede anche dal 2023 e dal 2024. Migliorano solo 24 e 31 modelli su 100.
- **Da sole non prevedono:** errore più alto di 0,03 rispetto a dire sempre la frequenza solita dei rialzi.

**Come metodi** (comprare o vendere quando cambia il tono, l'umore, la paura): in guadagno 34 su 100 dal 2023 e 32 dal 2024. Insieme ai metodi di V8, 33 e 33. I segnali tirati a sorte: 42 e 39.

**Come regole di budget,** su tutti i metodi:

| Budget | Dal 2023, veri / a sorte | Dal 2024 | Salvati | Rovinati | Capitale usato |
|---|---|---|---|---|---|
| tutto, sempre | 36 / 42 | 33 / 39 |  |  | 39% |
| giornali di economia: con il tono | 47 / 61 | 46 / 59 | 21 | 3 | 19% |
| titoli delle notizie: contro il tono | 40 / 47 | 36 / 42 | 10 | 4 | 19% |
| titoli delle notizie: con il tono | 29 / 33 | 30 / 33 | 2 | 24 | 19% |
| Fear & Greed: contro la folla | 38 / 43 | 35 / 40 | 5 | 3 | 19% |
| Fear & Greed: con la folla | 34 / 40 | 33 / 39 | 2 | 9 | 19% |
| solo quando si parla molto di Bitcoin | 37 / 42 | 37 / 41 | 12 | 19 | 15% |
| più budget con politica, guerre e dazi incerti | 39 / 43 | 38 / 43 | 8 | 7 | 20% |
| meno budget con politica, guerre e dazi incerti | 31 / 36 | 26 / 35 | 8 | 32 | 19% |
| fermo per 3 giorni quando Trump scrive di dazi | 37 / 41 | 33 / 36 | 6 | 9 | 26% |
| contro i piccoli investitori (AAII) | 31 / 33 | 31 / 36 | 2 | 20 | 19% |

- **Il tono dei giornali di economia** è quello che ne porta di più in guadagno, 47. Ma con i segnali a sorte arriva a 61: dal 2023 il tono migliorava quando Bitcoin saliva, quindi è un'altra previsione sul mercato. E la serie è stata rivista in seguito (sezione 15).
- **Le altre spostano pochi metodi su 100,** e quasi altrettanto con i segnali a sorte.

**Su chi tiene Bitcoin, dal 2023:** più budget quando il tono dei giornali di economia è buono, +325% usando in media il 47% del capitale; fermarsi tre giorni quando Trump scrive di dazi, +306%; più budget quando politica, guerre e dazi sono incerti, +273% con il 52%. Chi teneva tutto: +444%. Nessuna supera il controllo della fortuna.

**Quella che si distingue di più è fermarsi tre giorni quando Trump scrive di dazi.** Con il controllo più severo (sezione 4) un aiuto così esce per caso 1 volta su 100 dal 2024, ma 7 dal 2023 e 12 in otto anni. Ed è piccolo: dal 2024 i metodi in guadagno restano 33 su 100, e chi tiene farebbe +44% invece di +114%.

## 8. I metodi più conosciuti, uno per uno

![Metodi conosciuti con budget fisso e con la regola scelta sul passato](famosi.png)

- **73 metodi scelti prima di guardare:** i 46 famosi di V8, 13 modi semplici di usare notizie e sentiment, 14 combinazioni classiche. Comprano e basta.
- **Dal 2023 l'86% è in positivo già con tutto il budget.** Bitcoin è salito del 444%: bastava stare spesso dentro. Solo 2 su 73 hanno battuto chi tiene.
- **Scegliere la regola di budget sul passato li peggiora.** Il guadagno tipico scende da +86% a +65% con tutte le regole, a +26% con quelle che guardano solo il metodo. Dal 2024: da +32% a +28% e +16%.
- **Col senno di poi una regola che li porta in guadagno c'è per tutti e 73.** Ma non si poteva sapere prima quale.
- Alcuni, dal 2023 e dal 2024, budget fisso e poi regola scelta prima (tra tutte):

| Metodo | Dal 2023, tutto il budget | Dal 2023, regola scelta prima | Dal 2024, tutto il budget | Dal 2024, regola scelta prima |
|---|---|---|---|---|
| Prezzo sotto la Power Law | +484% | +53% | +130% | +169% |
| Struttura del mercato a 4 ore (Smart Money) | +450% | +104% | +177% | +196% |
| Prezzo sopra la media a 50 giorni | +339% | +341% | +84% | +85% |
| Gradient boosting su tutti i dati, a 7 giorni | +320% | +353% | +101% | +117% |
| Giornali di economia: il tono migliora da 30 giorni | +234% | +274% | +50% | +67% |
| Prezzo sopra la media a 200 giorni | +192% | +124% | +50% | +60% |
| Notizie: il tono migliora da 30 giorni | +183% | +170% | +73% | +94% |
| MACD giornaliero | +136% | +158% | +36% | +48% |
| Chronos-2 (Amazon), a 1 giorno | +134% | +178% | +18% | +40% |
| RSI 14 giornaliero: compra sotto 30, vendi sopra 70 | +110% | +62% | +30% | −3% |
| Incrocio d'oro (50 sopra 200 giorni) | +86% | +11% | +37% | +58% |
| Compra la paura (Fear & Greed basso) | +31% | +13% | +31% | +13% |
| M2 globale in crescita 12 settimane prima | −10% | +8% | −15% | +2% |
| **Comprare e tenere** | **+444%** | +553% | **+114%** | +157% |

- **Quello che regge meglio** è il gradient boosting su tutti i dati, a 7 giorni, usato solo quando la curva dei suoi guadagni è sopra la media di 90 giorni: +732% nel 2018-22, +321% dal 2023, +117% dal 2024. Dal 2023 però la regola non aggiunge niente (+320% anche senza) e resta sotto chi tiene. Contando i 73 metodi e le 159 regole di questa tabella, la fortuna farebbe altrettanto 5 volte su 100. Sugli altri modelli dello stesso tipo la regola aiuta quasi sempre nel 2018-22 e toglie guadagno dal 2023.

### In guadagno in ogni periodo

**17 metodi su 73 sono in guadagno in tutti e cinque i periodi,** anche da quando Trump è in carica, con Bitcoin sceso dell'11%. Ecco i dieci che ci riescono con più regole di budget diverse:

| Metodo (compra e basta, tutto il budget) | 2018-22 | Dal 2023 | Dal 2024 | Dall'elezione di Trump | Da Trump in carica | Con quante delle 164 regole |
|---|---|---|---|---|---|---|
| Le 25 situazioni passate più simili, a 7 giorni | +157% | +133% | +73% | +44% | +23% | 139 |
| Cinque condizioni insieme: prezzo e Nasdaq sopra la media a 200 giorni, MACD, dollaro debole, M2 in crescita | +89% | +38% | +21% | +11% | +11% | 134 |
| Rete neurale su tutti i dati, a 1 giorno | +252% | +273% | +164% | +37% | +10% | 116 |
| Compra quando la folla è corta (conti long/short bassi) | +127% | +117% | +48% | +19% | +5% | 109 |
| Ichimoku giornaliero: prezzo sopra la nuvola | +488% | +192% | +60% | +23% | +5% | 107 |
| Dollaro sotto la media a 200 giorni | +31% | +372% | +107% | +32% | +32% | 102 |
| Struttura del mercato a 4 ore (Smart Money) | +34% | +450% | +177% | +39% | +16% | 98 |
| Stessa fase dei cicli dell'halving, 90 giorni | +527% | +376% | +148% | +30% | +3% | 97 |
| Rimbalzo di Fibonacci giornaliero | +26% | +34% | +14% | +14% | +14% | 96 |
| Prezzo sotto la Power Law | +44% | +484% | +130% | +8% | +8% | 95 |
| **Comprare e tenere** | +20% | +444% | +114% | +12% | −11% | |

- **Quanti ce ne sarebbero per caso?** Spostando i loro segnali nel tempo, in media 9. Averne 17 o più capita 7 volte su 100: un indizio, non una prova.
- **Con una regola di budget se ne trovano di più:** 32 con «con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)», 31 con «con la tendenza dei 50 giorni». Ma con i segnali spostati ne restano 27 e 21. Contando tutte le 164 regole nessuna supera il controllo: la più vicina, «con il consenso dei segnali tecnici» (19 contro 7), esce per caso 17 volte su 100.
- **Il meno dipendente dalla scelta del budget:** «Le 25 situazioni passate più simili, a 7 giorni», in guadagno ovunque con 139 regole su 164. Spostando i segnali, con 27. Contando i 73 metodi, uno così esce per caso 69 volte su 100.
- **I periodi si sovrappongono:** quello che succede da Trump in carica conta quattro volte. Tabelle: [`tutti_i_periodi.csv`](risultati/tutti_i_periodi.csv) e [`tutti_i_periodi_metodi.csv`](risultati/tutti_i_periodi_metodi.csv).

## 9. Il migliore, e quanto è probabile che sia fortuna

![Il migliore di ogni tipo e la probabilità che sia fortuna](fortuna.png)

| Periodo | Metodo | Regola di budget | Guadagno | Prima | Contando tutto, per caso |
|---|---|---|---|---|---|
| Dal 2023, chi ha reso di più | posizioni delle banche sui future della sterlina: compra se sono più basse di un anno prima, vende se sono più alte | fermo dopo 2 giocate perse di fila, finché non ne azzecca una | +1.520% | −83% nel 2018-22 | 100% |
| Dal 2023, il più abile | tre indicatori insieme, a 90 giorni: giorni dal massimo storico, gestori sui future Bitcoin, dollaro/yen in 30 giorni | fermo fino a fine mese dopo +10% | +277% | +2% nel 2018-22 | 100% |
| Dal 2024, chi ha reso di più | tassi europei a 5 anni: compra se sono sotto la loro media di 200 giorni, vende se sono sopra | fermo nei giorni di Fed, inflazione e lavoro | +823% | +36% nel 2018-23 | 100% |
| Dal 2024, il più abile | maggioranza di tre indicatori: segue le bande di Bollinger settimanali, va contro il canale di Keltner a 2 ore e contro le medie di 21 e 55 candele a 12 ore | solo dopo una giocata persa | +124% | −49% nel 2018-23 | 98% |
| Otto anni, chi ha reso di più | posizioni dei grandi gestori sui future dei tassi della Fed: compra se sono nella metà alta dell'ultimo anno, vende altrimenti | solo se ha vinto più di metà delle ultime giocate | +137.620% | +34.445% nel 2018-22 | 98% |
| Otto anni, il più abile | gas naturale: compra se è sceso negli ultimi 30 giorni, vende se è salito | con il ciclo dell'halving (compra nei mesi 0-18 e 30-48) | +79.672% | +11.111% nel 2018-22 | 75% |

«Il più abile» è chi ha battuto di più, tenendo conto di quanto oscilla, una quota fissa con la stessa quantità media di Bitcoin. I nomi esatti e i primi di ogni famiglia sono in [`migliori.csv`](risultati/migliori.csv).

- **Nessun metodo, con nessun budget, supera il controllo della fortuna.** Né contando tutti i tentativi, né contando solo quelli della sua famiglia e poi tutte le famiglie.
- **Dal 2023 e dal 2024 un migliore così esce per caso almeno 98 volte su 100.** Con 1,6 miliardi di tentativi qualcuno guadagna moltissimo per forza.
- **Chi ha reso di più dal 2023 aveva perso l'83% nei cinque anni prima.** Nessuno lo avrebbe scelto. Tra i primi tre di ogni famiglia dal 2023, 25 su 100 prima erano in perdita.
- **Quello che va più vicino, su otto anni:** «gas naturale: compra se è sceso negli ultimi 30 giorni, vende se è salito», con la regola «con il ciclo dell'halving (compra nei mesi 0-18 e 30-48)». +11.111% nel 2018-22, +612% dal 2023, +187% dal 2024. Contando tutti i tentativi, uno così esce per caso 75 volte su 100.

## 10. Uso reale: seguire ogni mese chi è in testa

![Uso reale](uso_reale.png)

Ogni quattro settimane si prende chi ha reso di più fino a quel momento e lo si segue per le quattro settimane dopo. Primo numero: guadagno dal 2023. Secondo: dal 2024. Chi teneva ha fatto +444% · +114%.

**Scegliendo insieme il metodo e la sua regola di budget:**

| Guardando | Il primo | I primi 10 | I primi 50 |
|---|---|---|---|
| 3 mesi | −86% · −53% | −68% · −38% | −70% · −42% |
| 6 mesi | −76% · −57% | −50% · −33% | −52% · −36% |
| 12 mesi | −64% · −46% | −22% · −29% | −40% · −31% |
| 24 mesi | +31% · +45% | −24% · −11% | −26% · −14% |
| tutto il passato | +192% · +153% | +239% · +114% | +155% · +76% |

**Scegliendo solo il metodo, a budget pieno:**

| Guardando | Il primo | I primi 10 | I primi 50 |
|---|---|---|---|
| 3 mesi | −85% · −64% | −79% · −67% | −68% · −52% |
| 6 mesi | −72% · −68% | −70% · −51% | −57% · −41% |
| 12 mesi | −68% · −63% | −29% · −20% | −51% · −37% |
| 24 mesi | −28% · −43% | −32% · −15% | −20% · −9% |
| tutto il passato | +101% · +157% | +160% · +102% | +83% · +71% |

- **Guardare solo gli ultimi 3 o 6 mesi fa sempre perdere.** Chi è in testa da poco è quasi sempre lì per caso.
- **Guardare tutto il passato è l'unico modo che va sempre in positivo,** tra +83% e +239% dal 2023. Nessuno batte chi tiene.
- **Aggiungere la scelta del budget** fa meglio 11 volte su 15 dal 2023.
- **In tutto 60 modi di scegliere:** 15 in guadagno dal 2023 e 17 dal 2024; nessuno e 3 battono chi tiene. Contandoli tutti, un risultato bravo come il migliore esce per caso 75 volte su 100. Tutti i 60, anche quelli scelti per abilità invece che per guadagno, in [`uso_reale.csv`](risultati/uso_reale.csv).

### Dividere il budget tra tanti metodi

Ogni quattro settimane si rifanno i pesi: uguali, in base al rischio, ai guadagni passati, al rapporto tra guadagno e rischio. Gli ordini opposti si compensano, quindi si paga solo quello che cambia in totale.

| Pesi (guadagno tipico, comprando e vendendo) | Dal 2023 | Dal 2024 | Otto anni |
|---|---|---|---|
| gradiente esponenziale: più peso, poco alla volta, a chi rende | +34% | +38% | +84% |
| in parti uguali | +9% | +3% | +68% |
| in base ai guadagni passati | −4% | −3% | +56% |
| i primi 50 | −16% | −9% | +20% |
| massimo rapporto tra guadagno e rischio | −27% | −14% | −22% |
| solo il primo in classifica | −50% | −29% | −28% |

- **116 modi provati, in [`portafogli.csv`](risultati/portafogli.csv).** Dal 2023 ne sono in guadagno 39 su 100 comprando e vendendo e 59 comprando e basta.
- **Dividere tra tanti fa perdere meno che seguire il primo in classifica,** ma nessuno batte chi tiene dal 2023.
- **Il migliore comprando e vendendo, dal 2023:** il gradiente esponenziale sui modelli di probabilità, +98% dal 2023, +59% dal 2024 e +4% da Trump in carica. Un risultato così esce per caso 40 volte su 100 dal 2023.
- **Il più curioso:** ogni quattro settimane passare al metodo di V8 che ha reso di più in tutto il passato, comprando e basta. +1.619% in otto anni, +123% dal 2023, +164% dal 2024, +48% da Trump in carica. Contando tutti i 116 modi, nelle tre versioni, uno così esce per caso 18 volte su 100 su otto anni e 97 dal 2024.

### Scegliendo solo tra i metodi conosciuti

Stessa prova, ma con i soli 73 metodi della sezione 8, che comprano e basta. Guadagno dal 2023; chi teneva ha fatto +444%.

| Guardando | Il primo, tutto il budget | Il primo, con la sua regola | I primi 10, tutto il budget | I primi 10, con la loro regola |
|---|---|---|---|---|
| 3 mesi | +173% | +49% | +71% | +53% |
| 6 mesi | +174% | +28% | +59% | +50% |
| 12 mesi | +108% | +21% | +67% | +36% |
| 24 mesi | +120% | +173% | +95% | +70% |
| tutto il passato | +290% | +224% | +175% | +209% |

- **Qui si va quasi sempre in positivo:** 38 modi di scegliere su 40 dal 2023, 33 su 40 dal 2024. È perché questi metodi stanno dalla parte di chi compra.
- **Scegliere anche la regola di budget peggiora 8 volte su 10.** Più cose si scelgono guardando il passato, più si sceglie fortuna.
- **Nessuno dei 40 ha battuto chi tiene dal 2023,** uno solo dal 2024 (+126% contro +114%). Contando tutti i modi provati, per caso se ne trova uno così bravo più di 8 volte su 10.
- **Il più equilibrato:** i primi 10 guardando tutto il passato, ognuno con la sua regola: +209%, con una caduta peggiore del 12% invece del 30%.

## 11. Che cosa ha funzionato per davvero dal 2023

### Tenere Bitcoin con una quota fissa

![Lo stesso metodo con 164 budget](modello_a_ore.png)

- **È il modo più semplice di andare in positivo,** e nessuna regola di budget lo batte in modo convincente:

| Budget | Dal 2023 | Dal 2024 | Dall'elezione di Trump | Da Trump in carica | Caduta peggiore dal 2023 |
|---|---|---|---|---|---|
| 100% | +444% | +114% | +12% | −11% | −30% |
| 50% | +153% | +55% | +9% | −4% | −16% |
| 50%, il resto in titoli di Stato USA a 3 mesi | +171% | +62% | +11% | −2% | −16% |
| 25% | +62% | +26% | +5% | −1% | −8% |
| 25%, il resto in titoli di Stato | +80% | +35% | +9% | +1% | −8% |

- **Le regole che hanno reso di più a chi tiene,** in otto anni: il ciclo dell'halving (vedi sopra) e stare dentro solo sopra la media dei 50 giorni, +2.106% invece di +551% con una caduta del 57% invece dell'80%. Dal 2023 la seconda ha fatto meno di chi tiene, +339%. Con 164 regole provate, di così belle ne escono per caso 5 e 53 volte su 100 con il controllo fissato prima, 41 e 79 con quello più severo (sezione 4).
- **Da Trump in carica** solo 19 regole su 164 hanno chiuso sopra lo zero. Bitcoin è sceso dell'11%.
- **La caduta** qui è misurata a fine settimana. Ora per ora quella di chi tiene, dal 2023, è del 35%.

### Anno per anno

| Anno | Tenere Bitcoin | Modello a ore di V8 | Metà e metà, il fermo in titoli di Stato | Tenere solo sopra la media a 50 giorni | Metodo conosciuto tipico (dei 73) | Quanti dei 73 battono chi tiene |
|---|---|---|---|---|---|---|
| 2018 | −71% | +27% | −35% | −39% | −31% | 72 |
| 2019 | +82% | +52% | +74% | +81% | +17% | 7 |
| 2020 | +350% | +150% | +262% | +373% | +135% | 5 |
| 2021 | +43% | +72% | +63% | +95% | +1% | 13 |
| 2022 | −65% | −26% | −47% | −51% | −29% | 71 |
| 2023 | +154% | +18% | +80% | +139% | +43% | 1 |
| 2024 | +133% | +38% | +87% | +78% | +39% | 0 |
| 2025, fino al 7/12 | −8% | −7% | −5% | +3% | −3% | 42 |

- **I metodi conosciuti battono chi tiene solo quando Bitcoin scende:** 72 su 73 nel 2018, 71 nel 2022, 1 nel 2023 e 0 nel 2024. Funzionano come un'assicurazione: si perde meno negli anni brutti e si rinuncia a gran parte del guadagno in quelli buoni.
- Nel 2022 il modello a ore ha perso il 26%, chi teneva il 65%.
- Una settimana conta nell'anno in cui comincia. Tutti i metodi conosciuti, e tutte le regole su chi tiene e sul modello a ore, sono in [`anno_per_anno.csv`](risultati/anno_per_anno.csv).

### Partendo in una settimana qualunque

![Quante volte si è in guadagno partendo in una settimana qualunque](partenze.png)

Finora si parte sempre dal 2023 o dal 2024. Qui si comincia in ogni settimana dal 2018 in poi. In guadagno, su 100 partenze:

| Che cosa | Dopo 6 mesi | 1 anno | 2 anni | 3 anni | Una volta su dieci, dopo 1 anno, peggio di | La peggiore dopo 3 anni |
|---|---|---|---|---|---|---|
| Tenere Bitcoin | 62 | 72 | 76 | 99 | −48% | −9% |
| Metà Bitcoin, metà titoli di Stato | 66 | 75 | 84 | 100 | −23% | +14% |
| Un quarto Bitcoin, il resto titoli di Stato | 70 | 79 | 89 | 100 | −10% | +15% |
| Metà Bitcoin, metà modello a ore | 69 | 75 | 85 | 100 | −30% | +11% |
| Modello a ore, il fermo in titoli di Stato | 79 | 84 | 90 | 100 | −5% | +18% |
| I 73 metodi conosciuti (tutti insieme) | 51 | 59 | 68 | 75 | −31% | −91% |

- **Il tempo conta più del budget.** Per chi tiene, passare da 1 a 3 anni porta da 72 a 99 volte su 100. Dimezzare la quota, a 1 anno, da 72 a 75.
- **Dimezzare la quota però dimezza le perdite brutte:** una volta su dieci, dopo un anno, si perdeva più del 48% tenendo tutto e più del 23% tenendo metà.
- **I metodi conosciuti vanno in guadagno meno spesso di chi tiene,** a ogni distanza.
- **Quanto fidarsi:** le partenze si accavallano, e in otto anni di tre anni separati ce ne stanno solo due. Il modello a ore è stato scelto in V8 guardando questi stessi anni: le sue righe sono più belle del vero. Contando fino a oggi, chi ha cominciato tre anni fa (29/12/2023, 42.676 $) è a +15%, chi ha cominciato due anni fa (29/12/2024, 94.911 $) a −48%. Tabella: [`partenze.csv`](risultati/partenze.csv).

### Il modello a ore di V8

- **Con tutto il budget:** +50% dal 2023, +28% dal 2024, caduta peggiore dell'11%, usando in media il 18% del capitale. Con il resto in titoli di Stato, +69% e +38%.
- **Nessuna delle 164 regole lo migliora in modo distinguibile dalla fortuna.** La più vicina è la martingala (raddoppiare dopo ogni perdita, partendo da un trentaduesimo): 7,5% di probabilità che sia un caso, ma guadagna solo il 26% in otto anni.
- **Quella che sembrava più utile:** usarlo solo quando è in guadagno negli ultimi 90 giorni. In otto anni +812% invece di +838%, con una caduta peggiore del 10% invece del 26%. Il vantaggio però è tutto nel 2018-22: dal 2023 fa +37% contro +50%, con cadute quasi uguali. E tra 164 regole una così bella si trova per caso 87 volte su 100.
- **Con la leva** resta sotto chi tiene. A 3 volte la posizione, con interessi del 10% l'anno sulla parte presa in prestito: +171% dal 2023 e +79% dal 2024, con una caduta del 35%, la stessa di chi tiene (+444% e +114%).

### Due salvadanai: una parte tiene, il resto segue il modello a ore

Ogni quattro settimane si rimettono nelle proporzioni di partenza. Il denaro fermo è in titoli di Stato USA.

| Tiene Bitcoin / segue il modello | Otto anni | Dal 2023 | Dal 2024 | Da Trump in carica | Caduta peggiore in otto anni |
|---|---|---|---|---|---|
| 0 / 100 | +963% | +68% | +37% | −4% | −28% |
| 25 / 75 | +1.073% | +135% | +58% | −5% | −43% |
| 50 / 50 | +1.025% | +220% | +78% | −6% | −57% |
| 100 / 0 | +551% | +444% | +114% | −11% | −82% |

- **In otto anni metà e metà ha fatto +1.025% contro il +551% di chi tiene,** con una caduta del 57% invece dell'82%.
- **Il merito è quasi tutto del 2018-22.** Dal 2023 metà e metà fa +220%, e una quota fissa con la stessa quantità media di Bitcoin (58%) avrebbe fatto +209%. Dal 2024 +78% contro +71%. Da Trump in carica fa peggio: −6% contro −3%.

### Tutte le regole insieme, invece di sceglierne una

Chi tiene Bitcoin usa ogni giorno il budget **medio** di tutte le 44 regole su mercato, notizie e modelli. Confronto: la stessa quota media, sempre uguale.

| Budget | Otto anni | 2018-22 | Dal 2023 | Dal 2024 | Caduta peggiore |
|---|---|---|---|---|---|
| **Media delle 44 regole** | +458% | +95% | +187% | +60% | −51% |
| Quota fissa uguale (54%) | +331% | +59% | +176% | +60% | −55% |
| **La stessa media, tre volte più decisa** | +959% | +190% | +265% | +70% | −52% |
| Quota fissa uguale (62%) | +391% | +59% | +228% | +70% | −61% |

- **Va vicino alla soglia, ma non la supera.** In otto anni, contando anche le 164 regole prese una per una, un aiuto così grande esce per caso 6 volte su 100. La soglia era 5.
- **Ma dentro ci sono due pezzi che sapevano già come sono andati questi anni:** i mesi dell'halving e le regole sui modelli (una segue il modello a ore, che V8 ha scelto guardando gli stessi prezzi). Senza quei due, +381% contro +332%, e la probabilità che sia un caso sale a 64 su 100.
- **Dal 2024 il vantaggio è zero.** Quasi tutto è arrivato nel 2018-22. Sul modello a ore la stessa idea aggiunge poco: +275% contro +254%.
- **Scegliere quali regole mettere nella media inganna.** Le 12 che si leggono ogni giorno (sezione 13) avrebbero fatto +214% dal 2023 contro +174%. Ma sono state scelte a risultati già visti: tra 2.000 dozzine pescate a sorte ne va così bene solo il 4%. Tutto in [`media_delle_regole.csv`](risultati/media_delle_regole.csv).

### Accumulo, 100 euro al mese

- **Subito, tutti i mesi:** +93% sui soldi versati dal 2023, +20% dal 2024, −9% da dicembre 2024, −10% da febbraio 2025.
- **Aspettare il ribasso costa.** Comprare solo dopo un calo del 20% dal massimo: +45% dal 2023 e +5% dal 2024. I soldi restano fermi mentre il prezzo sale.
- **56 regole provate per decidere quando versare:** nessuna si distingue dalla fortuna.
- **Partendo in uno qualunque dei 60 mesi tra il 2018 e il 2022,** dopo tre anni il versamento fisso era in guadagno 56 volte.

## 12. Un esempio con 10.000 euro

| 10.000 € diventano, al 7/12/2025 | Partendo il 2/1/2023 | Partendo l'1/1/2024 |
|---|---|---|
| Tutto in Bitcoin | 54.400 € | 21.400 € |
| Metà in Bitcoin, metà nel modello a ore, il fermo in titoli di Stato | 32.000 € | 17.800 € |
| Metà in Bitcoin, metà in titoli di Stato USA | 27.100 € | 16.200 € |
| Metà in Bitcoin, metà ferma | 25.300 € | 15.500 € |
| Solo il modello a ore, il fermo in titoli di Stato | 16.900 € | 13.800 € |
| Solo titoli di Stato USA a 3 mesi | 11.500 € | 10.900 € |
| Il metodo tipico tra tutti quelli provati, con tutto il budget | 7.600 € | 8.200 € |

## 13. Che cosa dicono adesso

Letto il 29/12/2026 alle 06:09 UTC, con Bitcoin a 48.987 $. La pagina completa è in [`OGGI.md`](OGGI.md).

- **Dicono di stare dentro, del tutto o quasi:** ciclo dell'halving 100%, contro la tendenza dei 200 giorni 100%, Fear & Greed sotto 25 100%, VIX basso 97%, Fear & Greed contro la folla 88%, tono dei giornali di economia 84%.
- **In mezzo:** oscillazioni al 40% l'anno 44%, oscillazioni al 20% l'anno 22%, Fear & Greed con la folla 12%. Il modello a ore di V8: 7%.
- **Dicono di stare fuori:** tendenza dei 50 giorni, tendenza dei 200 giorni, comprare solo con VIX sopra 20.
- **In media: 54% del capitale in Bitcoin.** Dal 2024 seguire la media di tutte le regole ha reso quanto tenere sempre la stessa quota (sezione 11).
- **Sei metodi conosciuti, tra quelli in guadagno in ogni periodo (sezione 8), si leggono dalle sole candele:** dentro struttura del mercato a 4 ore (Smart Money), prezzo sotto la Power Law, stessa fase dei cicli dell'halving; fuori Ichimoku, momento a 30 giorni, le 25 situazioni passate più simili.

**Le due regole che hanno reso di più in otto anni sono in disaccordo:** l'halving dice dentro, la tendenza dei 50 giorni dice fuori. Che cosa è successo le altre volte che l'halving diceva dentro e il prezzo era sotto le medie di 50 e 200 giorni:

| Dopo | Prezzo più su | In un giorno qualunque | Guadagno tipico | Contando ogni episodio una volta, dal suo primo giorno |
|---|---|---|---|---|
| 7 giorni | 56 su 100 | 52 su 100 | +1% | 7 su 10 |
| 30 giorni | 76 su 100 | 53 su 100 | +7% | 4 su 10 |
| 90 giorni | 89 su 100 | 56 su 100 | +36% | 8 su 9 |
| 180 giorni | 91 su 100 | 61 su 100 | +53% | 7 su 9 |

- **È più probabile «più su», soprattutto a 90 giorni.** Quanto fidarsi: poco. Sono 10 episodi in due cicli, e i mesi dell'halving sono stati scelti conoscendo già quei cicli.
- **E oggi non somiglia a quei giorni:** la regola è rientrata il 21/10/2026 a 82.946 $, e da allora Bitcoin ha perso il 41%. Le altre tre volte non era mai sceso più del 16%.
- **Tutto il vantaggio viene dall'halving.** Il prezzo sotto le due medie, da solo, non dice niente: dopo 90 giorni più su 52 volte su 100, contro 56 di un giorno qualunque. Tabella: [`halving_e_tendenza.csv`](risultati/halving_e_tendenza.csv).

**Da oggi si segue dal vivo.** Ogni giorno i budget di queste regole, e dei sei metodi, si scrivono in [`dal_vivo.csv`](dal_vivo.csv), al prezzo di quel momento, e non si cambiano più. Che cosa si segue e come si giudica è in [`protocollo_dal_vivo.md`](protocollo_dal_vivo.md), pubblicato prima della prima lettura.

- **Per una prova servono anni.** Se il vantaggio visto in otto anni fosse vero e continuasse uguale, per dimostrarlo servirebbero circa 14 anni all'halving, 25 alla tendenza dei 50 giorni, 8 al modello a ore.
- **L'halving dirà «dentro» fino a circa ottobre 2029.** Fino ad allora, dal vivo, è uguale a tenere.

## 14. Deciso o aggiunto dopo il protocollo

- **Regola scelta sul passato anche tra le sole 97 che guardano il metodo.** Tra tutte vinceva quasi sempre quella dell'halving, che è una previsione sul mercato.
- **Una regola sola per tutta la famiglia,** scelta sul 2018-22 invece che metodo per metodo.
- **Metodi salvati e rovinati** da ogni regola, confronto con i titoli di Stato, scelta fatta prima dell'elezione e prima dell'insediamento, tabella per lato (chi compra e basta, chi vende), numero di operazioni.
- **Per il giudice, anche i conti prima dei costi:** servono a capire se sceglie meglio o fa solo operare di meno.
- **Probabilità di fortuna dei singoli modelli e portafogli, e ordini in ritardo di 1, 2 e 4 ore:** aggiunti per ultimi, a risultati già visti.
- **Rendimento del denaro fermo:** titoli di Stato USA a 3 mesi, con l'ultimo tasso già pubblicato a inizio settimana. Il protocollo diceva zero; i conti con zero restano quelli principali.
- **Un secondo controllo della fortuna** per il modello a ore e per chi tiene Bitcoin: gli stessi budget spostati nel tempo da 1 a 413 settimane. Quello fissato prima, con i segni del mercato girati a sorte, è troppo severo con un metodo solo che paga costi, e troppo tenero con le regole di calendario, perché cancella i crolli lunghi. Si pubblicano tutti e due.
- **Metodi conosciuti uno per uno e seguiti ogni mese, modelli uno per uno, accumulo mensile, leva, due salvadanai, altre date per l'halving:** pensati dopo i primi risultati. Elenchi e regole sono stati pubblicati prima di guardare i loro numeri (commit `977c6e1`, `18ce480`, `2bd69ab`, `015ef2f` e `ae16be6`).
- **Anno per anno,** **partendo in una settimana qualunque** e **in guadagno in ogni periodo:** gli stessi risultati, guardati in altro modo, a numeri già visti.
- **La media di tutte le regole** e **che cosa è successo dopo i giorni con halving e tendenza come oggi:** pensate per ultime, a risultati già visti. La media usa tutte le regole su mercato, notizie e modelli, senza sceglierle; il «tre volte più decisa» è l'unico valore provato.
- **Tre controlli in più sulle regole che passano la soglia:** la scelta mensile rifatta senza l'halving; l'halving contando 56 coppie di mesi; le 44 regole su mercato, notizie e modelli spostate nel tempo, sul mercato vero. Decisi dopo aver visto che passavano.
- **Che cosa è successo dopo ogni rientro dell'halving,** compreso quello di ottobre 2026: guardato per ultimo.
- **Un errore corretto a metà strada:** alcuni metodi rimasti sempre a budget zero venivano contati «in guadagno» di un milionesimo. Tutti i conti sono stati rifatti da capo.

## 15. Dati e limiti

- **Prezzi:** BTC/USD di Bitstamp a un'ora, da Explore21 (CC BY 4.0). Per oggi, candele di Bitstamp.
- **Notizie e sentiment:** titoli da tre archivi (Yahoo Finance, CoinDesk e CryptoCompare, Google News), Augmento per Twitter, Reddit e Bitcointalk, i post su Truth Social, l'indice di incertezza sui dazi di Caldara e altri, il tono dei giornali della Fed di San Francisco, CNN, AAII, Cboe. Testi e serie grezze non sono nel repository.
- **Non trovati o non accessibili:** GDELT, le notizie di CoinDesk con chiave, i messaggi completi di Reddit, l'esposizione dei gestori attivi (NAAIM).
- **Tre fonti sono state calcolate o riviste in seguito:** i giudizi di un'intelligenza artificiale sui titoli, l'indice sui dazi, il tono dei giornali di economia. Le regole di budget che le usano possono sembrare migliori di quanto sarebbero state dal vivo. Vale anche per «più budget quando il tono dei giornali di economia è buono».
- **Non sono contati** tasse, interessi e finanziamento di chi vende allo scoperto, scivolamento del prezzo, rischio che la borsa fallisca. I cambi per tenere costante una quota mentre il prezzo si muove valgono circa lo 0,2% l'anno e mancano anche loro.
- **Dentro la giornata i guadagni si sommano invece di comporsi.** Per questo il modello a ore segna +838% in otto anni invece del +806% di V8.
- **I guadagni dei metodi di V8 qui sono un po' diversi da allora.** Nella ricerca tra milioni di metodi V8 sommava i giorni dentro la settimana; V9 li compone giorno per giorno, perché il budget cambia ogni giorno. Rifatti alla maniera di V8, i 21 metodi combinati che allora avevano reso di più danno numeri identici. Componendo giorno per giorno il loro capitale finale, in otto anni, è più basso di circa il 10%.
- **Pezzi ricostruiti da V5 e V6:** delle 102.310 combinazioni di V5 si prova il verso «segui», non il contrario; le gare a due livelli di V6 sono rifatte con un solo valore del parametro di prudenza; le medie delle migliori combinazioni di V6 mancano negli ultimi giorni, quando l'esito non era ancora noto.
- **Pochi anni.** Dal 2024 sono 101 settimane, dall'elezione 56, da Trump in carica 46. In otto anni ci sono due cicli completi.
- **Sono anni già studiati da V1 a V8.** Niente di quello che c'è qui è una conferma indipendente. I prezzi dall'8/12/2025 in poi non sono entrati in nessuna prova.

## 16. Riprodurre

Servono le cartelle di lavoro di V8 (`scripts/v8/esegui_v8.py`) e di V6, e l'archivio privato (`BTC_PRIVATE_DIR`). Circa quattro ore con quattro processori.

```bash
python scripts/v9/notizie.py --grezzi CARTELLA                    # notizie e sentiment, giorno per giorno
python scripts/v9/giorni.py --v8 V8 --lavoro L                    # i metodi di V8, giorno per giorno
python scripts/v9/prepara.py notizie --v8 V8 --lavoro L           # poi: caso, contesto
python scripts/v9/pronostici.py ml --v8 V8 --v6 V6 --lavoro L     # poi: ml_notizie, insiemi, combinazioni, regole3, modelli3, logistiche4, oracoli, ore
python scripts/v9/scommesse.py --v6 V6 --lavoro L
python scripts/v9/tutti_i_budget.py semplici --v8 V8 --lavoro L   # una fonte alla volta
python scripts/v9/portafogli.py --v8 V8 --lavoro L                # poi tutti_i_budget.py portafogli
python scripts/v9/giudice.py --v8 V8 --lavoro L                   # poi tutti_i_budget.py giudice
python scripts/v9/caso_esatto.py --v8 V8 --lavoro L               # poi con --senza-halving, --mesi e --spostati
python scripts/v9/uso_reale.py --v8 V8 --lavoro L
python scripts/v9/rapporto.py --v8 V8 --lavoro L                  # le tabelle
python scripts/v9/confronti.py --v8 V8 --lavoro L
python scripts/v9/famosi.py --v8 V8 --lavoro L
python scripts/v9/uno_per_uno.py --v8 V8 --lavoro L
python scripts/v9/a_mano.py                                       # i numeri principali rifatti da zero, senza il motore
python scripts/v9/altre_idee.py --v8 V8 --lavoro L
python scripts/v9/grafici_v9.py
python scripts/v9/oggi_budget.py --salva                          # la lettura di oggi
python scripts/v9/lettura.py --v8 V8 --lavoro L                   # controllo della lettura dal vivo su date passate
python -m pytest tests/test_v9.py
```

### Le altre tabelle

Quelle non citate sopra. Tutte sono medie e percentuali, senza dati grezzi.

- **Quanti vanno in positivo:** [`riepilogo.csv`](risultati/riepilogo.csv) (tutti insieme), [`famiglie.csv`](risultati/famiglie.csv), [`lati.csv`](risultati/lati.csv), [`modi.csv`](risultati/modi.csv) (per tipo di metodo, per lato, per come si usa il segnale), [`cambi_e_regole.csv`](risultati/cambi_e_regole.csv) (per numero di operazioni), [`distribuzione.csv`](risultati/distribuzione.csv) (quanti metodi per fascia di guadagno).
- **La regola scelta prima:** [`scelte_sul_passato.csv`](risultati/scelte_sul_passato.csv) (quali regole si scelgono guardando il passato).
- **I metodi conosciuti:** [`famosi.csv`](risultati/famosi.csv), [`famosi_uso_reale.csv`](risultati/famosi_uso_reale.csv), [`famosi_uso_reale_scelti.csv`](risultati/famosi_uso_reale_scelti.csv).
- **Chi è stato seguito ogni quattro settimane:** [`uso_reale_scelti.csv`](risultati/uso_reale_scelti.csv).
- **Tutte le 164 regole su due metodi:** [`tenere_bitcoin.csv`](risultati/tenere_bitcoin.csv), [`modello_a_ore.csv`](risultati/modello_a_ore.csv); poi [`due_salvadanai.csv`](risultati/due_salvadanai.csv), [`leva.csv`](risultati/leva.csv), [`accumulo.csv`](risultati/accumulo.csv).
- **Halving:** [`halving.csv`](risultati/halving.csv) (quando ha comprato e venduto).
- **Modelli:** [`sicurezza.csv`](risultati/sicurezza.csv) (quanto spesso ha ragione una previsione sicura), [`confronto_notizie.csv`](risultati/confronto_notizie.csv), [`confronto_notizie_per_modello.csv`](risultati/confronto_notizie_per_modello.csv) (gli stessi algoritmi con e senza notizie), [`giudice.csv`](risultati/giudice.csv), [`confronto_giudice.csv`](risultati/confronto_giudice.csv).
- **I numeri totali:** [`totale.csv`](risultati/totale.csv).
