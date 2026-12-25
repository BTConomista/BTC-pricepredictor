# Controllo operativo di copertura

Il runner congelato touch-v1.0 non viene modificato. Se il file delle osservazioni manca il primo giorno di una finestra, il suo scorer può non produrre alcun esito. Il rapporto settimanale legge solo gli esiti esistenti: da solo non prova che tutti quelli maturati siano presenti.

Eseguire dopo ogni scoring e prima della verifica settimanale, con tutti i file immutabili verificati su GitHub e le conferme di pubblicazione prima dell'inizio delle rispettive finestre:

```sh
python scripts/live_touch_coverage.py --out analysis/live-touch --report analysis/live-touch/coverage/AAAA-MM-GG.json
```

Il controllo confronta il giorno d'inizio, l'emissione, le sette scadenze, identificativo, hash canonico della previsione, corrispondenza delle soglie e provenienza/tempi dell'esito. Conta giorni di emissione mancanti separatamente, per orizzonte finestre maturate, registrate, mancanti, pendenti e soglie con astensione. Una finestra matura senza esito verificato è mancante, non pendente o zero. File invalidi/duplicati non entrano nel conteggio. Le soglie in una finestra non sono osservazioni indipendenti. Il controllo ritorna 2 se rileva mancanze o invalidità; non riscrive né ricostruisce previsioni/esiti. La verifica della pubblicazione remota prima della finestra va effettuata dall'operatore; il file da solo non dimostra l'ora effettiva di push.

Prima verifica utile: domenica 27 dicembre dopo le 00:00 UTC, soltanto l'orizzonte 1g della prima previsione con inizio 26/12 è maturo. Sei orizzonti della stessa emissione ancora pendenti; eventuali ulteriori emissioni vanno contate separatamente. Una finestra matura non dimostra accuratezza. FREQ4/RACE4 restano ricerca separata; nel runner touch-v1.0 FREQ coincide con il benchmark.

Verifiche 25/12: cinque test sintetici offline superati (mancante, presente, duplicato/invalido, finestra futura, emissione tardiva). Dry run dell'effettivo primo snapshot già verificato, senza consultare prezzi o esiti futuri: zero maturate, zero mancanti, sette pendenti, nessun record invalido. Non è stato generato un esito reale.
