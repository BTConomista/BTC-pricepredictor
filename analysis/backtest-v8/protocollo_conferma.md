# Protocollo della prova di conferma del Backtest V8

Scritto il 29/12/2026, **prima** di guardare i prezzi su cui si farà. I metodi qui sotto sono stati scelti dopo aver visto i risultati fino al 07/12/2025: su quegli anni non si possono più giudicare in modo onesto. Servono prezzi nuovi.

## I metodi, fermi

1. **Principale: il modello a ore v8.0.** Alberi congelati in [`prospettico/alberi_v8.0.csv`](prospettico/alberi_v8.0.csv), stimati fino al 07/12/2025. Dice a ogni ora quanta parte del capitale tenere in Bitcoin, da 0 a 1.
2. **Secondario: comprare alle 21 UTC e vendere alle 23,** ogni giorno.
3. **Secondario: lo stesso, solo se nelle 8 ore prima** (dalle 13 alle 21 UTC) Bitcoin è sceso.

I segnali lenti su tassi e inflazione cambiano idea poche volte l'anno: un anno non basta a giudicarli, quindi restano fuori.

## Le due prove

- **A. Sui prezzi messi da parte,** dall'8/12/2025 all'ultima settimana finita. Si fa **una volta sola** e solo con il via libera di chi ha chiesto la ricerca. Non si può garantire che siano prezzi mai visti (gli ultimi mesi servono ogni giorno alle previsioni dal vivo), ma non sono serviti a scegliere questi metodi.
- **B. Dal vivo,** dal 30/12/2026, con `python scripts/v8/modello_ore.py`. Si giudica dopo 26, 52 e 104 settimane.

## Come si giudica

- **Abilità:** guadagno settimanale in più rispetto a tenere sempre la stessa quantità media di Bitcoin, prima dei costi. p a una coda, cambiando a caso il segno delle settimane 99.999 volte.
- **Il segnale è confermato** se p è sotto 0,05. Il modello a ore si giudica da solo; i due secondari si correggono tra loro con Holm.
- **È utilizzabile** se in più l'abilità resta positiva dopo lo 0,05% di costi per ogni acquisto e vendita. Si riportano anche 0,02% e 0,10%, e chi compra e tiene.
- **Quanto può dire un anno.** Se il modello è bravo come nel 2018-25, in 55 settimane passa circa 6 volte su 10; se è bravo come dal 2024, circa 5 su 10. Se non vale niente, 5 su 100. Passare conta molto, non passare dice poco.
- Il risultato si pubblica comunque. Dopo la prova A i metodi non si ritoccano: una versione nuova avrebbe bisogno di altri prezzi nuovi.
