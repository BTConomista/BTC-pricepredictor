# V9 dal vivo: che cosa si segue e come si giudica

Scritto il 29/12/2026, prima di registrare la prima lettura. Da questo commit in poi non si cambia.

## Perché

Due regole di budget hanno superato la soglia fissata in [`protocollo.md`](protocollo.md): il ciclo dell'halving e «ogni mese la regola che finora ha reso di più su questo metodo». Il protocollo dice che cosa fare in questo caso: congelare e seguire dal vivo.

Per chi tiene Bitcoin le due sono la stessa cosa: dal 2023 la seconda ha scelto ogni mese proprio l'halving. Dal vivo è quindi una riga sola.

## Che cosa si segue

Ventuno serie, sempre le stesse:

- le 12 regole di budget della pagina [`OGGI.md`](OGGI.md), applicate a chi tiene Bitcoin, e la loro media;
- il modello a ore di V8, e metà Bitcoin con metà modello;
- sei metodi conosciuti che si leggono dalle sole candele.

Accanto, per confronto, il 100% e il 50% sempre uguali. Le regole sono quelle di `scripts/v9/oggi_budget.py` e `scripts/v9/lettura.py` a questo commit. Nessuna si aggiunge o si toglie dopo.

## Come si registra

- Una lettura al giorno in `dal_vivo.csv`, al prezzo di quel momento. Le righe già scritte non si cambiano.
- Se una fonte manca, resta il budget dell'ultima lettura. Ogni cambio costa lo 0,10%.

## Come si giudica

- **Quando:** il 29/12/2027, e poi ogni anno lo stesso giorno. Prima di allora i numeri si guardano e basta.
- **Che cosa:** il guadagno netto in più rispetto a tenere sempre la stessa quota, uguale a quella media della serie.
- **Soglia:** la serie regge se quel guadagno in più è positivo e la probabilità che sia fortuna, contando tutte e 21, è sotto il 5%. La fortuna si misura girando a sorte i segni delle settimane, 10.000 volte, uguali per tutte.
- Si pubblica in ogni caso, anche se non regge niente.

## Che cosa aspettarsi

- **Un anno quasi di sicuro non basterà.** Se il vantaggio visto in otto anni fosse vero e continuasse uguale, per superare la soglia servirebbero circa 14 anni all'halving, 25 alla tendenza dei 50 giorni, 8 al modello a ore.
- **L'halving, da oggi a circa ottobre 2029, dirà sempre «tutto in Bitcoin»** (il prossimo è atteso per aprile 2028, più 18 mesi). Fino ad allora è identico a tenere, e dal vivo non si potrà distinguere.
- È ricerca, non un consiglio di investimento.
