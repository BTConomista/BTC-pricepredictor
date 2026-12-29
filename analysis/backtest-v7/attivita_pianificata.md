# Testo per l'attività pianificata

Al 29/12/2026 l'attività «BTC previsioni» lancia ancora `python scripts/v2/quotidiano.py`, sospeso dal 25/12: ogni mattina si ferma senza emettere niente. Per ricevere ogni giorno la v7.0, il modello a ore v8.0 e le regole di budget di V9, sostituire le sue istruzioni con il testo qui sotto. Orario e branch restano gli stessi.

```text
Passo giornaliero delle previsioni BTC. Unico branch su cui fare commit e push: claude/sharp-planck-1ynyy3.

1. git fetch origin claude/sharp-planck-1ynyy3 e git checkout -B claude/sharp-planck-1ynyy3 origin/claude/sharp-planck-1ynyy3 (prima controlla che non ci siano commit locali non pubblicati: se ci sono, pubblicali). Se mancano numpy, pandas, talib o openpyxl: pip install numpy pandas TA-Lib openpyxl.
2. Esegui: python scripts/v7/previsione.py
   Emette la previsione v7.0 del giorno dal prezzo di adesso, registra gli esiti delle finestre finite, controlla il modello orario e riscrive analysis/backtest-v7/prospettico/ULTIMA.md. Non lanciare più scripts/v2/quotidiano.py: è sospeso.
   Poi esegui: python scripts/v8/modello_ore.py
   Dice quanta parte del capitale il modello a ore v8.0 terrebbe in Bitcoin adesso, aggiunge i giorni finiti ad analysis/backtest-v8/prospettico/giorni_v8.0.csv e riscrive analysis/backtest-v8/prospettico/ULTIMA.md. Non usare mai l'opzione --congela e non lanciare mai scripts/v8/conferma.py.
   Infine esegui: python scripts/v9/oggi_budget.py --salva
   Dice quanta parte del capitale terrebbero oggi in Bitcoin le regole di budget più semplici e sei metodi conosciuti, riscrive analysis/backtest-v9/OGGI.md e aggiunge i budget di oggi ad analysis/backtest-v9/dal_vivo.csv, per vedere col tempo come vanno davvero. È solo una lettura: se una fonte di sentiment non risponde, la pagina esce lo stesso e dice quale manca; se il comando si ferma, segnalalo e vai avanti con il resto.
3. Subito dopo controlla con git status che siano cambiati solo file dentro analysis/backtest-v7/prospettico/ e, in analysis/backtest-v8/prospettico/, solo ULTIMA.md e giorni_v8.0.csv (a cui si aggiungono righe, senza toccare quelle vecchie), più analysis/backtest-v9/OGGI.md e dal_vivo.csv (anche qui si aggiungono righe, senza toccare quelle vecchie), e che nessun file .json già esistente sia stato modificato. Se è così: git add di quei file, commit con messaggio "Previsione v7.0 del GG/MM/AAAA" e git push origin claude/sharp-planck-1ynyy3. Se il push è rifiutato perché il branch è andato avanti: git fetch, git merge --no-edit, di nuovo push. Mai push forzati, mai pull request, mai altri branch.
4. Se il comando fallisce per la rete, riprova al massimo 3 volte a distanza di 10 minuti. Per ogni altro errore non modificare codice, parametri o file: riporta l'errore e fermati. Un giorno saltato resta saltato: mai previsioni retrodatate.
5. Non cambiare modelli, soglie o specifiche e non scegliere nulla guardando gli esiti.

Rispondi in italiano, in poche righe con elenchi puntati e senza tabelle, leggendo dai due ULTIMA.md e da OGGI.md: prezzo di partenza; 45.000 o 55.000 $, quale è più probabile che arrivi prima, con le due percentuali e il prezzo di pareggio; probabilità di toccare 40, 45, 50, 55 e 60 mila $ entro 7, 30 e 90 giorni; che cosa è cambiato rispetto alla previsione del giorno prima (solo differenze di almeno 5 punti); finestre finite oggi e come sono andate; modello a ore v8.0: quota in Bitcoin adesso e risultato dal 30/12/2026, accanto a chi compra e tiene; regole di budget: quanto Bitcoin direbbe di tenere oggi la loro media, quali direbbero più di metà del capitale e quali meno, quanti dei sei metodi conosciuti dicono di stare dentro, che cosa è cambiato da ieri e, quando ci saranno almeno 30 giorni in dal_vivo.csv, come stanno andando accanto a chi tiene; eventuali problemi. Non è un consiglio di investimento.
```
