/* Backtest V9, motore del budget. Per M metodi insieme e R regole: ogni giorno alle 00:00 UTC si decide quanta parte del budget affidare al metodo,
   sapendo solo quello che è successo fino a quel momento, poi si aggiorna il conto. Tutto in float, un giorno alla volta, i metodi affiancati. Gli ingressi non devono avere NaN.

   I climi (giorni x NQ) dicono in che classe cade ogni giorno: tendenza e volatilita', paura, tono delle notizie, giorno della settimana.

   Ingressi (giorni x metodi): G guadagno lordo del giorno con tutto il budget, X esposizione media, U cambi dentro la giornata,
   S posizione alle 00:00 dopo la decisione, E posizione a fine giornata. L[m]: da che parte sta il metodo quando S vale zero.
   Uscite (regole x settimane x metodi): A guadagno netto composto della settimana, B somma delle esposizioni giornaliere, K cambi pagati.
   Q (regole x tratti x metodi): somma giornaliera della quota di capitale in gioco, comprata o venduta; tratto[t] dice in che tratto cade il giorno. */
#include <math.h>
#include <stdlib.h>
#include <string.h>

#define NF 8                                 /* finestre delle somme, in giorni; l'ultima e' tutta la storia */
static const int FIN[NF] = {7, 14, 30, 60, 90, 180, 365, 1 << 28};
#define NM 3                                 /* medie della curva del metodo */
static const int MED[NM] = {30, 90, 200};

enum {FISSO, IMPORTO, FREQ_SOGLIA, FREQ_LINEARE, KELLY, FIDUCIA, FIDUCIA_SOGLIA, SOMMA, CURVA, PERSE_DI_FILA, VINTE_DI_FILA, MARTINGALA, ANTIMARTINGALA, DALEMBERT, CONTRODALEMBERT,
      CARTA_DD, COMPRA_DD, STOP_MESE, CPPI, TIPP, STOP_GIOCATA, MEDIA_RIBASSO, PIRAMIDE, GRADUALE, FRESCO, MATURO, CONTESTO, VOL_PROPRIA, PRODOTTO, ULTIME_GIOCATE, KELLY_GIOCATE,
      CLIMA, CLIMA_FIDUCIA, OTTIMA, BANDA, MEDIA, MIGLIORE};
#define NC 8                                 /* al massimo tante classi per clima */
#define NO 4                                 /* quote provate dalla regola OTTIMA: 25, 50, 75, 100% */
#define FOTO 12                              /* conti fotografati ogni mese, per la crescita dell'ultimo anno */

#define PER(m) for (int m = 0; m < M; m++)
#define SIMD _Pragma("GCC ivdep")
#define NIENTE 1e-30f                       /* sotto, il capitale e' perso: chi paga i costi ogni ora arriverebbe a zero e poi a 0 / 0 */
static inline float taglia(float x) { return x < 0.0f ? 0.0f : x > 1.0f ? 1.0f : x; }
static inline float segno(float x) { return x > 1e-6f ? 1.0f : x < -1e-6f ? -1.0f : 0.0f; }

/* Quello che si sa di ogni metodo alle 00:00, una riga per voce: somme sulle finestre, curva, giocate, climi, quote fisse. */
enum {S1, S2 = S1 + NF, FW = S2 + NF, FA = FW + NF, CM = FA + NF, LS = CM + NM, WS, M2, A2, DA, DC, WR, TP, DUR, DD, GV, GP, NV, NP, NUOVA, K1, K2 = K1 + NC, LQ = K2 + NC, VOCI = LQ + NO};

/* Si va una settimana alla volta. Prima il conto di carta di ogni metodo, che non dipende dalle regole; poi, una regola alla volta, i sette giorni di fila: cosi' tutto sta nella memoria piu' veloce. */
int corri(int T, int M, int R, int J, float c, const float *G, const float *X, const float *U, const float *S, const float *E, const float *L,
          const float *su, const float *giu, const int *tipo, const float *pa, const float *pb, const float *pk, const int *fin, const int *j1, const int *j2,
          const unsigned char *anno, const unsigned char *mese, int NQ, const int *clima, const int *tratto, float *A, float *B, float *K, float *Q, float *quote)      /* quote: il budget di ogni regola, giorno e metodo; NULL se non serve */
{
    size_t riga = sizeof(float) * M;
    if (NQ > NC || T % 7) return 3;
    for (int t = 0; t < T; t++) if (tratto[t] != tratto[t - t % 7]) return 3;                                 /* un tratto e' fatto di settimane intere */
#define V(nome, righe) float *nome = aligned_alloc(64, ((righe) * riga + 63) / 64 * 64); if (!nome) return 1; memset(nome, 0, (righe) * riga)
    V(c1, T + 1); V(c2, T + 1); V(cw, T + 1); V(ca, T + 1);                                                  /* somme progressive del conto di carta: guadagni, quadrati, giorni vinti, giorni attivi */
    double *cc = aligned_alloc(64, ((size_t)(T + 1) * M * sizeof(double) + 63) / 64 * 64); if (!cc) return 1; memset(cc, 0, (size_t)(T + 1) * M * sizeof(double));      /* somma della curva: in doppia precisione */
    V(Z, 7 * VOCI);
    V(ep, 1); V(pw, 1); V(pp, 1); V(dd, 1); V(tp, 1); V(dur, 1); V(ls, 1); V(ws, 1); V(m2, 1); V(a2, 1); V(da, 1); V(dc, 1); V(wr, 1); V(chiusa, 1); V(attivo, 1);
    V(gv, 1); V(gp, 1); V(nv, 1); V(np, 1);                                                                 /* giocate: somma e numero di vinte e perse */
    V(k1, NQ * NC); V(k2, NQ * NC); V(lq, NO);                                                             /* guadagni e quadrati per clima; crescita con quote fisse */
    V(foto, (size_t)FOTO * R); V(sera, R); V(scelta, R); V(meglio, 1);                                        /* fotografie dei conti; conti alla vigilia del mese nuovo; regola scelta */
    V(F, (size_t)R * 7); V(W, R); V(Ep, R); V(W0, R); V(Wy, R); V(Wm, R); V(Pk, R); V(fermo, R); V(bb, 1); V(kk, 1); V(qq, 1);
    V(IN, 35);                                                                                              /* la settimana in corso, copiata in memoria allineata: leggere numeri a cavallo di due righe costa cinque volte tanto */
    int mesi = 0, NT = 1;
    for (int t = 0; t < T; t++) if (tratto[t] >= NT) NT = tratto[t] + 1;
    memset(Q, 0, (size_t)R * NT * riga);
    PER(m) { pw[m] = pp[m] = m2[m] = a2[m] = 1.0f; da[m] = dc[m] = 0.5f; wr[m] = 0.5f; }
    for (int i = 0; i < R * M; i++) W[i] = W0[i] = Wy[i] = Wm[i] = Pk[i] = 1.0f;
    for (size_t i = 0; i < (size_t)FOTO * R * M; i++) foto[i] = 1.0f;

    for (int sett = 0; sett < T / 7; sett++) {
        int primo = -1;                                                                                     /* il giorno della settimana in cui comincia un mese */
        const float *arriva[5] = {G, X, U, S, E};
        for (int j = 0; j < 5; j++) memcpy(IN + (size_t)j * 7 * M, arriva[j] + (size_t)sett * 7 * M, 7 * riga);
#define OGGI const float *g = IN + (size_t)d * M, *x = IN + (size_t)(7 + d) * M, *u = IN + (size_t)(14 + d) * M, *s = IN + (size_t)(21 + d) * M, *e = IN + (size_t)(28 + d) * M
        for (int d = 0; d < 7; d++) {
            int t = sett * 7 + d;
            OGGI;
            const float *C1 = c1 + (size_t)t * M, *C2 = c2 + (size_t)t * M, *CW = cw + (size_t)t * M, *CA = ca + (size_t)t * M;
            const double *CC = cc + (size_t)t * M;
            float *z = Z + (size_t)d * VOCI * M;
#define VOCE(q) (z + (size_t)(q) * M)
            if (mese[t] || t == 0) { if (primo >= 0) return 4; primo = d; }

            /* 1. che cosa si sa alle 00:00: le somme delle ultime settimane, e come e' finita l'ultima giocata */
            for (int q = 0; q < NF; q++) {
                int v = t - FIN[q] < 0 ? 0 : t - FIN[q];
                const float *o1 = c1 + (size_t)v * M, *o2 = c2 + (size_t)v * M, *ow = cw + (size_t)v * M, *oa = ca + (size_t)v * M;
                float *y1 = VOCE(S1 + q), *y2 = VOCE(S2 + q), *yw = VOCE(FW + q), *ya = VOCE(FA + q);
                SIMD PER(m) { y1[m] = C1[m] - o1[m]; y2[m] = C2[m] - o2[m]; yw[m] = CW[m] - ow[m]; ya[m] = CA[m] - oa[m]; }
            }
            for (int q = 0; q < NM; q++) {
                int n = t < MED[q] ? t : MED[q];
                const double *o = cc + (size_t)(t - n) * M, w = n ? 1.0 / n : 0.0;
                float *y = VOCE(CM + q);
                SIMD PER(m) y[m] = (float)(C1[m] - (CC[m] - o[m]) * w);                                              /* la curva sopra (+) o sotto (-) la sua media degli ultimi n giorni */
            }
            SIMD PER(m) {
                float gira = segno(s[m]) != segno(ep[m]) ? 1.0f : 0.0f, chiude = attivo[m] * fmaxf(gira, chiusa[m]);       /* attivo e chiusa valgono 0 o 1 */
                float vinta = tp[m] > 0.0f ? chiude : 0.0f, persa = chiude - vinta, resta = 1.0f - chiude, spento = s[m] * s[m] > 1e-12f ? 0.0f : 1.0f;
                gv[m] += vinta * tp[m]; gp[m] -= persa * tp[m]; nv[m] += vinta; np[m] += persa;
                ls[m] = (1.0f - vinta) * (ls[m] + persa);
                ws[m] = (1.0f - persa) * (ws[m] + vinta);
                m2[m] = vinta + persa * fminf(m2[m] * 2.0f, 1024.0f) + resta * m2[m];
                a2[m] = persa + vinta * fminf(a2[m] * 2.0f, 1024.0f) + resta * a2[m];
                da[m] = fminf(1.0f, fmaxf(0.1f, da[m] + 0.1f * (persa - vinta)));
                dc[m] = fminf(1.0f, fmaxf(0.1f, dc[m] + 0.1f * (vinta - persa)));
                wr[m] += chiude * (vinta - wr[m]) * 0.1f;
                tp[m] *= resta;
                dur[m] *= resta * (1.0f - spento);
                chiusa[m] = chiude;                                                                         /* 1 se alle 00:00 comincia una giocata nuova */
                dd[m] = 1.0f - pw[m] / pp[m];
            }
            const float *vive[] = {ls, ws, m2, a2, da, dc, wr, tp, dur, dd, gv, gp, nv, np, chiusa};
            for (int q = 0; q < 15; q++) memcpy(VOCE(LS + q), vive[q], riga);
            for (int q = 0; q < NQ; q++) {
                size_t v = (size_t)(q * NC + clima[(size_t)t * NQ + q]) * M;
                memcpy(VOCE(K1 + q), k1 + v, riga); memcpy(VOCE(K2 + q), k2 + v, riga);
            }
            memcpy(VOCE(LQ), lq, NO * riga);

            /* 2. il conto di carta del metodo, sempre con tutto il budget */
            float *D1 = c1 + (size_t)(t + 1) * M, *D2 = c2 + (size_t)(t + 1) * M, *DW = cw + (size_t)(t + 1) * M, *DA1 = ca + (size_t)(t + 1) * M;
            double *DC1 = cc + (size_t)(t + 1) * M;
            SIMD PER(m) {
                float n = g[m] - c * (fabsf(s[m] - ep[m]) + u[m]), viva = fmaxf(fabsf(x[m]), u[m]) > 1e-6f ? 1.0f : 0.0f;
                D1[m] = C1[m] + n; D2[m] = C2[m] + n * n; DW[m] = CW[m] + (n > 0.0f ? viva : 0.0f); DA1[m] = CA[m] + viva;
                float y = 1.0f + n; pw[m] = fmaxf(pw[m] * (y < 0.05f ? 0.05f : y), NIENTE);
                pp[m] = fmaxf(pp[m], pw[m]);
                tp[m] += n; dur[m] += viva; attivo[m] = viva; chiusa[m] = u[m] > 1e-6f ? 1.0f : 0.0f; ep[m] = e[m];
            }
            SIMD PER(m) DC1[m] = CC[m] + D1[m];
            for (int q = 0; q < NQ; q++) {
                size_t v = (size_t)(q * NC + clima[(size_t)t * NQ + q]) * M;
                float *y1 = k1 + v, *y2 = k2 + v;
                SIMD PER(m) { float n = D1[m] - C1[m]; y1[m] += n; y2[m] += n * n; }
            }
            for (int q = 0; q < NO; q++) { float *y = lq + (size_t)q * M, v = (q + 1.0f) / NO; SIMD PER(m) { float x1 = 1.0f + v * (D1[m] - C1[m]); y[m] += logf(x1 < 0.05f ? 0.05f : x1); } }
        }

        /* 3. le regole, una alla volta. Una regola fatta di altre trova gia' pronti i loro budget di tutta la settimana */
        for (int r = 0; r < R; r++) {
            float *w = W + (size_t)r * M, *p = Ep + (size_t)r * M;
            const float a = pa[r], h = pb[r], n0 = pk[r];
            memset(bb, 0, riga); memset(kk, 0, riga); memset(qq, 0, riga);
            float *a0 = W0 + (size_t)r * M;                                                                 /* quanto cresce il capitale in questa settimana */
            PER(m) a0[m] = 1.0f;
            for (int d = 0; d < 7; d++) {
                int t = sett * 7 + d;
                const float *z = Z + (size_t)d * VOCI * M, *y1 = VOCE(S1 + fin[r]), *y2 = VOCE(S2 + fin[r]), *yw = VOCE(FW + fin[r]), *ya = VOCE(FA + fin[r]), *tpd = VOCE(TP), *durd = VOCE(DUR);
                OGGI;
                float *f = F + ((size_t)r * 7 + d) * M;
#define ALTRA(q) (F + ((size_t)(q) * 7 + d) * M)
                if (d == primo) memcpy(sera + (size_t)r * M, w, riga);
                switch (tipo[r]) {
                case FISSO: SIMD PER(m) f[m] = a; break;
                case IMPORTO: { float *y = Wy + (size_t)r * M; if (anno[t]) memcpy(y, w, riga); SIMD PER(m) f[m] = fminf(1.0f, a * y[m] / w[m]); break; }
                case FREQ_SOGLIA: SIMD PER(m) f[m] = (yw[m] + 0.5f * n0) > a * (ya[m] + n0) + 1e-3f ? 1.0f : h; break;                    /* i pari non contano */
                case FREQ_LINEARE: SIMD PER(m) f[m] = taglia(((yw[m] + 0.5f * n0) / (ya[m] + n0) - 0.5f) / a); break;
                case KELLY: SIMD PER(m) f[m] = taglia(a * y1[m] / (ya[m] + n0) * (ya[m] + 1e-6f) / (y2[m] + 1e-9f)); break;
                case FIDUCIA: SIMD PER(m) f[m] = taglia(y1[m] / (a * sqrtf(y2[m] + 1e-9f))); break;
                case FIDUCIA_SOGLIA: SIMD PER(m) f[m] = y1[m] > a * sqrtf(y2[m] + 1e-9f) ? 1.0f : h; break;
                case SOMMA: SIMD PER(m) f[m] = a * y1[m] > 0.0f ? 1.0f : h; break;
                case CURVA: { const float *y = VOCE(CM + fin[r]); SIMD PER(m) f[m] = a * y[m] > 1e-5f ? 1.0f : h; break; }
                case PERSE_DI_FILA: { const float *y = VOCE(LS); SIMD PER(m) f[m] = y[m] >= a ? h : n0; break; }                            /* n0: quanto si mette finche' le perse di fila sono meno di a */
                case VINTE_DI_FILA: { const float *y = VOCE(WS); SIMD PER(m) f[m] = y[m] >= a ? 1.0f : h; break; }
                case MARTINGALA: { const float *y = VOCE(M2); SIMD PER(m) f[m] = fminf(1.0f, a * y[m]); break; }
                case ANTIMARTINGALA: { const float *y = VOCE(A2); SIMD PER(m) f[m] = fminf(1.0f, a * y[m]); break; }
                case DALEMBERT: memcpy(f, VOCE(DA), riga); break;
                case CONTRODALEMBERT: memcpy(f, VOCE(DC), riga); break;
                case CARTA_DD: { const float *y = VOCE(DD); SIMD PER(m) f[m] = taglia(1.0f - y[m] / a); break; }
                case COMPRA_DD: { const float *y = VOCE(DD); SIMD PER(m) f[m] = taglia(y[m] / a); break; }
                case STOP_MESE: { float *y = Wm + (size_t)r * M; if (mese[t]) memcpy(y, w, riga); SIMD PER(m) { float q = w[m] / y[m] - 1.0f; f[m] = (q < -a) | (q > h) ? 0.0f : 1.0f; } break; }
                case CPPI: { float *y = Wy + (size_t)r * M; if (anno[t]) memcpy(y, w, riga); SIMD PER(m) f[m] = taglia(a * (1.0f - h * y[m] / w[m])); break; }
                case TIPP: { float *y = Pk + (size_t)r * M; SIMD PER(m) { y[m] = fmaxf(y[m], w[m]); f[m] = taglia(a * (1.0f - h * y[m] / w[m])); } break; }
                case STOP_GIOCATA: { float *y = fermo + (size_t)r * M; const float *v = VOCE(NUOVA); SIMD PER(m) { float q = v[m] > 0 ? 0.0f : y[m]; y[m] = (tpd[m] < -a) | (tpd[m] > h) ? 1.0f : q; f[m] = 1.0f - y[m]; } break; }
                case MEDIA_RIBASSO: SIMD PER(m) f[m] = fminf(1.0f, 0.25f + 0.25f * floorf(fmaxf(0.0f, -tpd[m]) / a)); break;
                case PIRAMIDE: SIMD PER(m) f[m] = fminf(1.0f, 0.25f + 0.25f * floorf(fmaxf(0.0f, tpd[m]) / a)); break;
                case GRADUALE: SIMD PER(m) f[m] = fminf(1.0f, (durd[m] + 1.0f) / a); break;
                case FRESCO: SIMD PER(m) f[m] = durd[m] < a ? 1.0f : 0.0f; break;
                case MATURO: SIMD PER(m) f[m] = durd[m] >= a ? 1.0f : 0.0f; break;
                case CONTESTO: { float v1 = su[(size_t)t * J + j1[r]], v2 = giu[(size_t)t * J + j1[r]]; SIMD PER(m) { float v = fabsf(s[m]) > 1e-6f ? s[m] : L[m]; f[m] = v > 1e-6f ? v1 : v < -1e-6f ? v2 : 0.5f * (v1 + v2); } break; }
                case VOL_PROPRIA: { float n = t < FIN[fin[r]] ? (t ? t : 1) : FIN[fin[r]]; SIMD PER(m) f[m] = fminf(1.0f, a / sqrtf(y2[m] * 365.0f / n + 1e-9f)); break; }
                case PRODOTTO: { const float *v = ALTRA(j1[r]), *q = ALTRA(j2[r]); SIMD PER(m) f[m] = v[m] * q[m]; break; }
                case ULTIME_GIOCATE: { const float *y = VOCE(WR); SIMD PER(m) f[m] = y[m] > a ? 1.0f : h; break; }
                case KELLY_GIOCATE: { const float *v1 = VOCE(GV), *v2 = VOCE(GP), *n1 = VOCE(NV), *n2 = VOCE(NP); SIMD PER(m) {              /* quota = p / perdita media - (1 - p) / vincita media, con n0 giocate di partenza al 50% */
                    float q = (n1[m] + 0.5f * n0) / (n1[m] + n2[m] + n0), v = (v1[m] + 1e-4f) / (n1[m] + 1e-2f), y = (v2[m] + 1e-4f) / (n2[m] + 1e-2f);
                    f[m] = n1[m] + n2[m] < 1.0f ? 0.0f : taglia(a * (q / y - (1.0f - q) / v)); } break; }
                case CLIMA: { const float *y = VOCE(K1 + j1[r]); SIMD PER(m) f[m] = y[m] > 0.0f ? 1.0f : h; break; }
                case CLIMA_FIDUCIA: { const float *y = VOCE(K1 + j1[r]), *q = VOCE(K2 + j1[r]); SIMD PER(m) f[m] = taglia(y[m] / (a * sqrtf(q[m] + 1e-9f))); break; }
                case OTTIMA: {
                    SIMD PER(m) { f[m] = 0.0f; meglio[m] = 0.0f; }
                    for (int q = 0; q < NO; q++) { const float *y = VOCE(LQ + q), v = (q + 1.0f) / NO; SIMD PER(m) { float v1 = y[m] > meglio[m] ? 1.0f : 0.0f; f[m] = v1 > 0 ? v : f[m]; meglio[m] = v1 > 0 ? y[m] : meglio[m]; } }
                    break; }
                case BANDA: { const float *v = ALTRA(j1[r]), *y = F + ((size_t)r * 7 + (d ? d - 1 : 6)) * M; SIMD PER(m) f[m] = fabsf(v[m] - y[m]) > a ? v[m] : y[m]; break; }      /* y: la quota di ieri */
                case MEDIA: {
                    memset(f, 0, riga);
                    for (int q = j1[r]; q <= j2[r]; q++) { const float *v = ALTRA(q); SIMD PER(m) f[m] += v[m]; }
                    float v = 1.0f / (j2[r] - j1[r] + 1); SIMD PER(m) f[m] *= v; break; }
                case MIGLIORE: {                                                                            /* si sceglie il primo del mese, tra le regole da j1 a j2; a = 0: tutto il passato, 1: gli ultimi dodici mesi */
                    float *y = scelta + (size_t)r * M;
                    if (d == primo) {
                        PER(m) meglio[m] = 0.0f;
                        for (int q = j1[r]; q <= j2[r]; q++) {
                            const float *w1 = sera + (size_t)q * M, *w0 = foto + ((size_t)(mesi % FOTO) * R + q) * M;
                            SIMD PER(m) { float v = a > 0 ? w1[m] / w0[m] : w1[m], v1 = v > meglio[m] * 1.00001f ? 1.0f : 0.0f; y[m] = v1 > 0 ? (float)q : y[m]; meglio[m] = v1 > 0 ? v : meglio[m]; }
                        }
                    }
                    PER(m) f[m] = ALTRA((size_t)y[m])[m];
                    break; }
                default: return 2;
                }

                if (quote) memcpy(quote + ((size_t)r * T + t) * M, f, riga);
                /* il conto: si pagano i cambi delle 00:00 e quelli dentro la giornata */
                SIMD PER(m) {
                    float cambi = fabsf(f[m] * s[m] - p[m]) + f[m] * u[m], y = 1.0f + f[m] * g[m] - c * cambi;
                    y = y < 0.05f ? 0.05f : y;
                    a0[m] *= y; w[m] = fmaxf(w[m] * y, NIENTE);
                    p[m] = f[m] * e[m];
                    bb[m] += f[m] * x[m];
                    qq[m] += f[m] * fabsf(x[m]);
                    kk[m] += cambi;
                }
            }
            size_t v = ((size_t)r * (T / 7) + sett) * M;
            float *q0 = Q + ((size_t)r * NT + tratto[sett * 7]) * M;
            SIMD PER(m) q0[m] += qq[m];
            SIMD PER(m) A[v + m] = a0[m] - 1.0f;
            memcpy(B + v, bb, riga); memcpy(K + v, kk, riga);
        }
        if (primo >= 0 && mese[sett * 7 + primo]) { memcpy(foto + (size_t)(mesi % FOTO) * R * M, sera, (size_t)R * riga); mesi++; }      /* i conti com'erano la sera prima */
    }
    free(cc);
    float *via[] = {c1, c2, cw, ca, Z, ep, pw, pp, dd, tp, dur, ls, ws, m2, a2, da, dc, wr, chiusa, attivo, gv, gp, nv, np, k1, k2, lq, foto, sera, scelta, meglio, F, W, Ep, W0, Wy, Wm, Pk, fermo, bb, kk, qq, IN};
    for (size_t i = 0; i < sizeof(via) / sizeof(*via); i++) free(via[i]);
    return 0;
}

#define CAMPI 9                              /* guadagno prima dei costi, esposizione, i loro quadrati e prodotto, cambi, massimo, minimo, caduta; poi la crescita a ogni livello di costo */
/* Somme per tratto di settimane. da, a: tratti; dc: quanto si risparmia per ogni cambio rispetto al costo del motore. Uscita: regole x tratti x (CAMPI + Q) x metodi. */
void tratti(int R, int SETT, int M, int P, const int *da, const int *a, int Q, const float *dc, float costo, const float *A, const float *B, const float *K, float *out)
{
    float *w = aligned_alloc(64, (sizeof(float) * M + 63) / 64 * 64);
    for (int r = 0; r < R; r++)
        for (int p = 0; p < P; p++) {
            float *o = out + ((size_t)r * P + p) * (CAMPI + Q) * M;
            float *ga = o, *x = o + M, *gg = o + 2 * M, *gx = o + 3 * M, *xx = o + 4 * M, *k = o + 5 * M, *su = o + 6 * M, *giu = o + 7 * M, *dd = o + 8 * M, *cr = o + CAMPI * M;
            PER(m) { ga[m] = x[m] = gg[m] = gx[m] = xx[m] = k[m] = dd[m] = 0.0f; su[m] = giu[m] = w[m] = 1.0f; }
            for (int q = 0; q < Q * M; q++) cr[q] = 1.0f;
            for (int t = da[p]; t < a[p]; t++) {
                size_t z = ((size_t)r * SETT + t) * M;
                const float *aa = A + z, *bb = B + z, *kk = K + z;
                SIMD PER(m) {
                    float g = aa[m] + costo * kk[m];
                    ga[m] += g; x[m] += bb[m]; gg[m] += g * g; gx[m] += g * bb[m]; xx[m] += bb[m] * bb[m]; k[m] += kk[m];
                    w[m] *= 1.0f + aa[m]; su[m] = fmaxf(su[m], w[m]); giu[m] = fminf(giu[m], w[m]); dd[m] = fminf(dd[m], w[m] / su[m] - 1.0f);
                }
                for (int q = 0; q < Q; q++) { float *y = cr + (size_t)q * M, v = dc[q]; SIMD PER(m) y[m] *= 1.0f + aa[m] + v * kk[m]; }
            }
        }
    free(w);
}

/* Uso reale: per ogni finestra passata, chi supera la soglia. Criterio 0: crescita (logaritmo); 1: abilita' netta. Ritorna quanti (anche oltre cap, ma se ne scrivono al massimo cap). */
long scorri(int R, int SETT, int M, int NFIN, const int *da, const int *a, const float *mu, float costo, const float *A, const float *B, const float *K, const float *soglia, long cap, int *chi, float *quanto)
{
    enum {CL, CG, CX, CGG, CGX, CXX, CK, NCUM};
    size_t riga = sizeof(float) * M;
    float *c = aligned_alloc(64, (NCUM * (size_t)(SETT + 1) * riga + 63) / 64 * 64), *v = aligned_alloc(64, (2 * riga + 63) / 64 * 64);
    long n = 0;
#define CUM(j, t) (c + ((size_t)(j) * (SETT + 1) + (t)) * M)
    for (int r = 0; r < R; r++) {
        for (int j = 0; j < NCUM; j++) memset(CUM(j, 0), 0, riga);
        for (int t = 0; t < SETT; t++) {
            size_t z = ((size_t)r * SETT + t) * M;
            const float *aa = A + z, *bb = B + z, *kk = K + z;
            const float *l0 = CUM(CL, t), *g0 = CUM(CG, t), *x0 = CUM(CX, t), *q0 = CUM(CGG, t), *p0 = CUM(CGX, t), *y0 = CUM(CXX, t), *k0 = CUM(CK, t);
            float *l1 = CUM(CL, t + 1), *g1 = CUM(CG, t + 1), *x1 = CUM(CX, t + 1), *q1 = CUM(CGG, t + 1), *p1 = CUM(CGX, t + 1), *y1 = CUM(CXX, t + 1), *k1 = CUM(CK, t + 1);
            SIMD PER(m) {
                float g = aa[m] + costo * kk[m];
                l1[m] = l0[m] + logf(1.0f + aa[m]); g1[m] = g0[m] + g; x1[m] = x0[m] + bb[m]; q1[m] = q0[m] + g * g; p1[m] = p0[m] + g * bb[m]; y1[m] = y0[m] + bb[m] * bb[m]; k1[m] = k0[m] + kk[m];
            }
        }
        for (int f = 0; f < NFIN; f++) {
            int i = da[f], j = a[f];
            const float *l0 = CUM(CL, i), *g0 = CUM(CG, i), *x0 = CUM(CX, i), *q0 = CUM(CGG, i), *p0 = CUM(CGX, i), *y0 = CUM(CXX, i), *k0 = CUM(CK, i);
            const float *l1 = CUM(CL, j), *g1 = CUM(CG, j), *x1 = CUM(CX, j), *q1 = CUM(CGG, j), *p1 = CUM(CGX, j), *y1 = CUM(CXX, j), *k1 = CUM(CK, j);
            float u = mu[f], s0 = soglia[2 * f], s1 = soglia[2 * f + 1], *v0 = v, *v1 = v + M;
            int trovati = 0;
#pragma GCC ivdep
            for (int m = 0; m < M; m++) {
                v0[m] = l1[m] - l0[m];
                float e = g1[m] - g0[m] - u * (x1[m] - x0[m]) - costo * (k1[m] - k0[m]), q = q1[m] - q0[m] - 2.0f * u * (p1[m] - p0[m]) + u * u * (y1[m] - y0[m]);
                v1[m] = q > 1e-8f ? e / sqrtf(q) : -99.0f;
                trovati += (v0[m] > s0) + (v1[m] > s1);
            }
            if (trovati)
                PER(m) for (int j2 = 0; j2 < 2; j2++) if (v[(size_t)j2 * M + m] > (j2 ? s1 : s0)) {
                    if (n < cap) { chi[4 * n] = f; chi[4 * n + 1] = j2; chi[4 * n + 2] = r; chi[4 * n + 3] = m; quanto[n] = v[(size_t)j2 * M + m]; }
                    n++;
                }
        }
    }
    free(c); free(v);
    return n;
}

/* Il migliore per caso: a ogni mondo si cambia a caso il segno del guadagno in piu' di ogni settimana (A - mu B), uguale per tutti, e si tiene il punteggio piu' alto tra tutti i metodi e tutte le regole.
   Sei settimane alla volta: si preparano le 64 somme possibili, poi ogni mondo sceglie la sua. Di ogni mondo si usa anche l'opposto. segni: gruppi x mondi, gruppi di 6 settimane da da[p]; uscita: periodi x (2 mondi). */
#define L16 16
#define BIT 6
#define INS 6                                /* gruppi per giro: le tabelle stanno nella memoria piu' veloce */
typedef float v16 __attribute__((vector_size(64)));
typedef float v16u __attribute__((vector_size(64), aligned(4)));
void casi(int R, int SETT, int M, int P, const int *da, const int *a, const float *mu, int W, const unsigned char *const *segni, const float *A, const float *B, float *massimi)
{
    v16 *acc = aligned_alloc(64, sizeof(v16) * W), (*T)[1 << BIT] = aligned_alloc(64, sizeof(v16) * (1 << BIT) * INS);
    float (*su)[L16] = aligned_alloc(64, sizeof(v16) * W * P), (*giu)[L16] = aligned_alloc(64, sizeof(v16) * W * P);
    for (int w = 0; w < W * P; w++) for (int m = 0; m < L16; m++) { su[w][m] = -99.0f; giu[w][m] = 99.0f; }
    for (int r = 0; r < R; r++)
        for (int m0 = 0; m0 < M; m0 += L16) {
            int n = M - m0 < L16 ? M - m0 : L16;
            for (int p = 0; p < P; p++) {
                int G = (a[p] - da[p] + BIT - 1) / BIT;
                v16 q = {0};
                memset(acc, 0, sizeof(v16) * W);
                for (int g = 0; g < G; g += INS) {
                    for (int j = 0; j < INS; j++) {
                        v16 e[BIT] = {{0}}, tot = {0};
                        for (int i = 0; i < BIT; i++) {
                            int t = da[p] + (g + j) * BIT + i;
                            if (t >= a[p]) break;
                            const float *aa = A + ((size_t)r * SETT + t) * M + m0, *bb = B + ((size_t)r * SETT + t) * M + m0;
                            if (n == L16) e[i] = *(const v16u *)aa - mu[p] * *(const v16u *)bb;
                            else for (int m = 0; m < n; m++) e[i][m] = aa[m] - mu[p] * bb[m];
                            q += e[i] * e[i];
                            tot += e[i];
                        }
                        T[j][0] = -tot;
                        for (int i = 0; i < BIT; i++) { v16 due = e[i] + e[i]; for (int k = 0; k < 1 << i; k++) T[j][k | 1 << i] = T[j][k] + due; }
                    }
                    const unsigned char *s = segni[p] + (size_t)g * W;
                    if (g + INS <= G)
                        for (int w = 0; w < W; w++) acc[w] += (T[0][s[w]] + T[1][s[W + w]]) + (T[2][s[2 * W + w]] + T[3][s[3 * W + w]]) + (T[4][s[4 * W + w]] + T[5][s[5 * W + w]]);
                    else for (int j = 0; g + j < G; j++) for (int w = 0; w < W; w++) acc[w] += T[j][s[(size_t)j * W + w]];
                }
                v16 inv;
                for (int m = 0; m < L16; m++) inv[m] = m < n && q[m] > 1e-8f ? 1.0f / sqrtf(q[m]) : 0.0f;
                float (*u)[L16] = su + (size_t)p * W, (*v)[L16] = giu + (size_t)p * W;
                for (int w = 0; w < W; w++) {
                    v16 z = acc[w] * inv;
                    for (int m = 0; m < L16; m++) { u[w][m] = fmaxf(u[w][m], z[m]); v[w][m] = fminf(v[w][m], z[m]); }
                }
            }
        }
    for (int p = 0; p < P; p++)
        for (int w = 0; w < W; w++) {
            float *o = massimi + (size_t)p * 2 * W;
            for (int m = 0; m < L16; m++) { o[w] = fmaxf(o[w], su[(size_t)p * W + w][m]); o[W + w] = fmaxf(o[W + w], -giu[(size_t)p * W + w][m]); }
        }
    free(su); free(giu);
    free(acc); free(T);
}
