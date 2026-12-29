# Revisione V7–V9: prima correzione operativa (29 dicembre 2026)

Base: `4403098ab2946799cd8d5f1241f0c0df6a967db0`. Lavoro dell'altra AI concluso, confermato dal proprietario. Revisione dei sorgenti e dei risultati pubblicati; non riapertura di dati messi da parte, archivi privati o pickle, non esecuzione dei vecchi runner. I rapporti, i due forecast V7, la specifica V8, le 23 righe V9 e tutti gli altri risultati rimangono immutati; il [manifest](v7-v9-quarantine.json) conserva i blob originari e indica l'ammissibilità allo scoring. La routine separata touch-v1.0 FREQ continua quando sono disponibili gli input autorizzati. Non è stato promosso nessun metodo.

## Problemi accertati

| Versione | Evidenza | Conseguenza |
|---|---|---|
| V7 | `previsione.candele` ammette l'ora in corso; `emetti` usa il prezzo parziale e inizia un'ora futura. La latenza non è riprodotta dal simulatore. | Il riferimento e la finestra non sono confrontabili con una prova storica a candele chiuse. Le dichiarazioni dei due record precedono le finestre, ma mancano catture/receipt indipendenti e diritti verificati sui dati. |
| V7 | `simulatore.gara` assegna un ordine per una candela che tocca entrambe le barriere, mentre `previsione.arrivo` restituisce ordine non osservabile; `esito` omette la perdita in quel caso. | Tre classi simulate non sono quattro esiti osservabili. Non si può interpretare la percentuale come probabilità prospettica calibrata. Ripartire da RACE4, con ambigua, nessuno e censura espliciti. |
| V8 | `modello_ore.main` calcola posizioni per ore passate usando una finestra scaricata oggi e `registra` riscrive il CSV aggregato; `carica` controlla hash degli alberi ma non del codice. | Ricostruzione retrospettiva, non prova del momento di emissione; nessuna promozione. |
| V8 | `conferma.main` modifica `leggi.__defaults__` per aprire il periodo dopo il cutoff; il flag CLI non documenta autorizzazione effettiva. | Accesso bloccato; il consenso alla manutenzione non è consenso ad aprire l'holdout. |
| V8/V9 | `esterni.tabella` inferisce available_at se assente, 120 giorni di validità generica e conflitti risolti con ultima riga; fonti vendor/private e pickle. | Il ritardo stimato e una data di riferimento non provano ciò che era conosciuto. Prima di ogni nuovo test servono diritti, vintage, manifest e limiti per serie. |
| V9 | `segnali` accettava un timestamp futuro perché verificava solo età maggiore di 30 giorni. `registra`/ `media` calcolavano la media su sole regole disponibili, mentre protocollo ne fissa dodici con mantenimento del budget in assenza. | Una variazione apparente della strategia dipende dalla fonte mancante. La lettura non è probabilità di prezzo. |
| V9 | 1.595.622.912 tentativi; primo controllo di calendario significativo, secondo più severo p=.41 per halving e circa .98/.99 dal 2023; 413 date sovrapposte in nove episodi per il risultato condizionale 90g. | Nessun vantaggio robusto, 89% non è una probabilità validata. |
| V8/V9 | 1-p non è una probabilità a posteriori che la regola funzioni; annualità ripetute senza controllo cumulativo, quote medie a posteriori; selezione adattiva non interamente ricalcolata nei null. | Le dichiarazioni di confidenza originali vanno lette come esplorative. Rendere predefinito il criterio, confrontare esposizione/costi e rigenerare l'intero processo per ogni mondo nullo. |

## Cosa cambia ora

- 37 entrate CLI dipendenti da dati reali vengono interrotte *prima* di importare dipendenze o leggere fonti, anche quando chiamate con flag; 39 funzioni di accesso/riscrittura esplicitamente individuate si interrompono all'ingresso. Non rimuoviamo codice o grafici; le funzioni pure non sono promosse e possono essere studiate separatamente con dati sintetici. Il blocco è una misura operativa, non un sandbox universale.
- Corretto il confronto di data futura nel codice V9 (rimane comunque sospeso per i dati reali). Aggiunto `scripts/v9/live_budget_guard.py`, implementazione candidata autonoma: sequenza di istanti UTC riferimento ≤ disponibilità ≤ cattura ≤ emissione, età massima e valore finito; insieme fisso di 21 serie e due benchmark; media su tutte le 12 regole, mantenimento solo se il chiamante dispone di un precedente record completo con receipt verificata, altrimenti astensione/errore, mai zero inventato. L'attuale registro originale non soddisfa ancora questi prerequisiti; non viene usato come seed. Il modulo non scarica o pubblica nulla; non è il runner operativo.
- Test sintetico: 11 quote a 50% e una a 100%. Se manca quest'ultima, la vecchia media riduceva al 50%; mantenendo la quota precedente verificata, 6,5/12 = 54,17%. Non è una previsione di mercato.
- Originali V7–V9 mantenuti e annotati, non ricalcolati. Nessun aggiornamento del modello FREQ, nessuno storico di mercato raw pubblicato.

## Criteri per riattivare

1. Fonti e versioni autorizzate con diritto d'uso e hash, cutoff fisicamente separato; nessun vendor/privato/pickle non verificato. Non basta il flag `--apri`.
2. Nuova specifica separata e bloccata prima delle osservazioni; riferimento/ritardo reali, finestre interamente future, fonte e codice congelati, receipt per record immutabile. Correggere corsa tra barriere a quattro classi e distinguere previsione di tocco, direzione e budget.
3. Due baseline in comune, matched sample, costi e supporto disgiunto; nessun dato mancante convertito in segnale neutro. Ricalcolo integrale delle selezioni e covarianze nei null, controlli per più confronti e verifiche ripetute. Non usare dati messi da parte per selezionare.
4. Nuovo test prospettico e sufficienti esiti veramente indipendenti, prima di promozione. Fino ad allora i risultati restano esplorativi.

## Verifica

I test offline verificano il candidato V9 e, tramite AST e l'esecuzione delle sole entrate esplicitamente bloccate prima degli import, la quarantena CLI. Non sono stati eseguiti i test originali V7–V9 che importano percorsi dati non approvati. Nessuna conferma di performance. Questa è la prima fase di correzione, non un audit statistico completo né un backtest ripetuto.
