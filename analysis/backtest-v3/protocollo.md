# Backtest V3: direzione, cicli e fasce al 70%

Scritto e pubblicato **prima** di eseguire gli esperimenti. Domanda: esiste un orizzonte, un periodo o una combinazione in cui si capisce dove andrà il prezzo almeno **7 volte su 10**?

## Che cosa vuol dire 70%

- Da solo non basta. Dal 2012, dire sempre «tra un anno sarà più alto» ha avuto ragione nel 76% dei casi; a 1 giorno nel 53%. Questi tassi di base sono stati misurati prima di scrivere il protocollo, le regole no.
- Il numero da guardare è il **vantaggio**: percentuale azzeccata meno quella di chi fa lo stesso numero di chiamate su e giù, ma in giorni a caso dello stesso periodo.
- **Informativa:** vantaggio positivo dopo la correzione per tutti i tentativi (p < 0,05), positivo in ogni sottoperiodo con almeno 10 previsioni indipendenti, almeno 30 previsioni indipendenti in tutto.
- **Obiettivo 70% raggiunto:** informativa, almeno 70% azzeccate fuori campione, almeno 60% in ogni sottoperiodo con almeno 10 previsioni indipendenti.
- Indipendenti = a distanza di almeno h giorni. In nove anni a 180 giorni ce ne sono al massimo 18 e a 365 giorni 8: **a quegli orizzonti nessuna regola può essere confermata**, qualunque sia il risultato. Si riportano comunque.

## Dati

- **Prezzo:** la stessa esportazione di V2 (BTC/USD giornaliero, Explore21, CC BY 4.0), fino al 07/12/2025. Le righe successive non entrano. Nessun dato orario: manca una fonte con diritti verificati. Il timeframe minimo è 1 giorno.
- **Ufficiali USA, pubblico dominio:** curva del Tesoro nominale e reale, dollaro e yen (H.10), liquidità netta della Fed (H.4.1), posizioni CFTC sui futures BTC. Usati solo dopo l'ora di uscita. Impronte e limiti in [`fonti.json`](fonti.json).
- **Date degli halving:** usate solo dopo che sono avvenute.
- **Che cosa si sapeva già:** V1 e V2 hanno studiato lo stesso periodo senza trovare direzione prevedibile. Il ciclo di quattro anni è un'ipotesi nata guardando questi stessi dati. Per emettere le previsioni di V2 sono state lette chiusure del 2026, tra cui quella del 22/12/2026 (47.965 $): sappiamo quindi che il prezzo è sceso dopo la fine del campione. Nessuna regola è scelta su quei dati.

## A. Regole: tutte le combinazioni di 1, 2 e 3 condizioni

- **Condizioni:** circa 140, elencate in `scripts/v3/condizioni.py`: momento, medie mobili e incroci, RSI, MACD, Bollinger, rotture, supporti e resistenze a 20 e 90 giorni, ribasso dal massimo storico, volatilità, candele, giorno, fine mese, trimestre, semestre dall'halving, Mayer, Pi Cycle, Power Law, dollaro, tassi, curva, liquidità, COT. Soglie tonde, fissate prima.
- **Orizzonti:** 1, 3, 7, 14, 30, 60, 90, 180, 365 giorni.
- **Procedura:** a inizio trimestre, dal 2017, si contano tutte le combinazioni sugli esiti già noti. Si ammettono quelle con almeno il 70% nel passato, almeno 5 punti sopra il tasso di base e almeno max(40, 3h) giorni. Le 25 più solide votano nel trimestre dopo. Si parla solo quando almeno una è attiva e il voto non è pari.
- **Finestre:** tutto il passato dal 2012, oppure solo gli ultimi 4 anni.
- **Solo dal 2022:** ogni risultato è riportato anche per il 2022-25. In più, due divisioni secche senza aggiornamenti: cerca 2012-21 e prova 2022-25; cerca 2022-23 e prova 2024-25.
- **Confronto:** 300 mercati finti, passati per la stessa identica ricerca. Hanno gli stessi giorni, la stessa volatilità e la stessa deriva media di BTC, ma il segno di ogni scarto è tirato a sorte: la direzione è imprevedibile per costruzione. Il p corretto usa il massimo su tutte le 54 celle.

## B. Modelli su tutte le variabili insieme

- Regressione logistica, boosting, foresta casuale, 100 giorni passati più simili, e la media dei quattro. Parametri fissati prima, nessuna ottimizzazione.
- Ingressi: solo prezzo, oppure prezzo e macro. Finestre: tutto dal 2013, oppure ultimi 4 anni. Riaddestrati ogni trimestre.
- Soglie di sicurezza: parla sempre, solo sopra il 60%, solo sopra il 70%.
- Bootstrap stazionario, 10.000 repliche, blocco max(14, 2h). p corretto: massimo su tutte le celle dello stesso orizzonte, poi moltiplicato per 7 (gli orizzonti fino a 90 giorni). A 180 e 365 giorni solo descrizione.

## C. Cicli

- **Epoca:** da un halving al successivo. **Massimo:** chiusura più alta dell'epoca. **Minimo:** chiusura più bassa tra il massimo e l'halving dopo. L'epoca iniziata nel 2024 non è conclusa: il suo massimo è provvisorio e il suo minimo non si valuta.
- **Tempi:** si prevede ogni massimo e minimo con la media dei soli cicli precedenti. Quanto è rara questa regolarità? Confronto con 10.000 mercati finti. L'ipotesi è nata sugli stessi dati, quindi il p è ottimista.
- **Direzione a 30, 90, 180, 365 e 730 giorni:** com'è andata nella stessa fase dei cicli passati; e il calendario massimo-minimo atteso. Confronto con 2.000 mercati finti, p moltiplicato per 10. Controllo: la durata di 4 anni è migliore di altre, da 500 a 2.000 giorni?
- **Segnali noti di massimo e minimo:** Mayer, Pi Cycle, media a 200 settimane, ribasso oltre il 70%, RSI settimanale, Power Law, giorni dall'halving. Giusti se entro un anno il prezzo si dimezza (massimo) o raddoppia (minimo). Contati per ciclo. Solo descrizione: i cicli sono tre o quattro, e quasi tutte le soglie sono nate guardando i primi due.

## D. Fasce al 70%

- Affermazioni costruite per essere vere 7 volte su 10: chiude dentro la fascia, chiude sopra o sotto un livello, non tocca mai un livello. Orizzonti 1, 7, 14, 30, 60, 90 giorni.
- Quantili passati fissi, o scalati sulla volatilità EWMA. Riuscite se la frequenza reale sta tra 65% e 75% in tutto il periodo e tra 60% e 80% in ogni sottoperiodo.
- Non dicono la direzione. Dicono quanto spazio dare al prezzo.

## Dopo

- Tutto viene riportato, anche i fallimenti. Aggiunte successive ai risultati saranno etichettate come tali.
- Ciò che vale la pena seguire diventa una specifica congelata ed entra nel passo giornaliero. La conferma può venire solo da lì.
- Una percentuale azzeccata alta non è un guadagno: chi vince spesso poco e perde di rado molto può chiudere in perdita. Commissioni e dimensione delle perdite non sono valutate qui.
