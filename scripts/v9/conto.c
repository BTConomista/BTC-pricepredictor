/* Backtest V9, motore del budget. Per M metodi insieme e R regole: ogni giorno alle 00:00 UTC si decide quanta parte del budget affidare al metodo,
   sapendo solo quello che è successo fino a quel momento, poi si aggiorna il conto. Tutto in float, un giorno alla volta, i metodi affiancati.

   I climi (giorni x NQ) dicono in che classe cade ogni giorno: tendenza e volatilita', paura, tono delle notizie, giorno della settimana.

   Ingressi (giorni x metodi): G guadagno lordo del giorno con tutto il budget, X esposizione media, U cambi dentro la giornata,
   S posizione alle 00:00 dopo la decisione, E posizione a fine giornata. L[m]: da che parte sta il metodo quando S vale zero.
   Uscite (regole x settimane x metodi): A guadagno netto composto della settimana, B somma delle esposizioni giornaliere, K cambi pagati. */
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
static inline float taglia(float x) { return x < 0.0f ? 0.0f : x > 1.0f ? 1.0f : x; }
static inline float segno(float x) { return x > 1e-6f ? 1.0f : x < -1e-6f ? -1.0f : 0.0f; }

int corri(int T, int M, int R, int J, float c, const float *G, const float *X, const float *U, const float *S, const float *E, const float *L,
          const float *su, const float *giu, const int *tipo, const float *pa, const float *pb, const float *pk, const int *fin, const int *j1, const int *j2,
          const unsigned char *anno, const unsigned char *mese, int NQ, const int *clima, float *A, float *B, float *K)
{
    size_t riga = sizeof(float) * M;
#define V(nome, righe) float *nome = aligned_alloc(64, ((righe) * riga + 63) / 64 * 64); if (!nome) return 1; memset(nome, 0, (righe) * riga)
    V(c1, T + 1); V(c2, T + 1); V(cw, T + 1); V(ca, T + 1);                                                  /* somme progressive del conto di carta: guadagni, quadrati, giorni vinti, giorni attivi */
    double *cc = aligned_alloc(64, ((size_t)(T + 1) * M * sizeof(double) + 63) / 64 * 64); if (!cc) return 1; memset(cc, 0, (size_t)(T + 1) * M * sizeof(double));      /* somma della curva: in doppia precisione */
    V(s1, NF); V(s2, NF); V(fw, NF); V(fa, NF); V(cm, NM);
    V(ep, 1); V(pw, 1); V(pp, 1); V(dd, 1); V(tp, 1); V(dur, 1); V(ls, 1); V(ws, 1); V(m2, 1); V(a2, 1); V(da, 1); V(dc, 1); V(wr, 1); V(chiusa, 1); V(attivo, 1);
    V(gv, 1); V(gp, 1); V(nv, 1); V(np, 1);                                                                 /* giocate: somma e numero di vinte e perse */
    V(k1, NQ * NC); V(k2, NQ * NC); V(lq, NO); V(foto, (size_t)FOTO * R); V(scelta, R); V(meglio, 1);                /* guadagni e quadrati per clima; crescita con quote fisse; fotografie dei conti; regola scelta */
    int mesi = 0;
    V(F, R); V(W, R); V(Ep, R); V(W0, R); V(b, R); V(k, R); V(Wy, R); V(Wm, R); V(Pk, R); V(fermo, R);
    PER(m) { pw[m] = pp[m] = m2[m] = a2[m] = 1.0f; da[m] = dc[m] = 0.5f; wr[m] = 0.5f; }
    for (int i = 0; i < R * M; i++) W[i] = W0[i] = Wy[i] = Wm[i] = Pk[i] = 1.0f;
    for (size_t i = 0; i < (size_t)FOTO * R * M; i++) foto[i] = 1.0f;

    for (int t = 0; t < T; t++) {
        const float *g = G + (size_t)t * M, *x = X + (size_t)t * M, *u = U + (size_t)t * M, *s = S + (size_t)t * M, *e = E + (size_t)t * M;
        const float *C1 = c1 + (size_t)t * M, *C2 = c2 + (size_t)t * M, *CW = cw + (size_t)t * M, *CA = ca + (size_t)t * M;
        const double *CC = cc + (size_t)t * M;

        /* 1. che cosa si sa alle 00:00: le somme delle ultime settimane, e come e' finita l'ultima giocata */
        for (int q = 0; q < NF; q++) {
            int z = t - FIN[q] < 0 ? 0 : t - FIN[q];
            const float *o1 = c1 + (size_t)z * M, *o2 = c2 + (size_t)z * M, *ow = cw + (size_t)z * M, *oa = ca + (size_t)z * M;
            float *y1 = s1 + q * M, *y2 = s2 + q * M, *yw = fw + q * M, *ya = fa + q * M;
            SIMD PER(m) { y1[m] = C1[m] - o1[m]; y2[m] = C2[m] - o2[m]; yw[m] = CW[m] - ow[m]; ya[m] = CA[m] - oa[m]; }
        }
        for (int q = 0; q < NM; q++) {
            int n = t < MED[q] ? t : MED[q];
            const double *o = cc + (size_t)(t - n) * M, w = n ? 1.0 / n : 0.0;
            float *y = cm + q * M;
            SIMD PER(m) y[m] = (float)(C1[m] - (CC[m] - o[m]) * w);                                                  /* la curva sopra (+) o sotto (-) la sua media degli ultimi n giorni */
        }
        SIMD PER(m) {
            float chiude = (attivo[m] > 0.0f) && (chiusa[m] > 0.0f || segno(s[m]) != segno(ep[m])) ? 1.0f : 0.0f;
            float vinta = chiude * (tp[m] > 0.0f ? 1.0f : 0.0f), persa = chiude - vinta;
            gv[m] += vinta * tp[m]; gp[m] -= persa * tp[m]; nv[m] += vinta; np[m] += persa;
            ls[m] = vinta > 0 ? 0.0f : ls[m] + persa;
            ws[m] = persa > 0 ? 0.0f : ws[m] + vinta;
            m2[m] = vinta > 0 ? 1.0f : persa > 0 ? fminf(m2[m] * 2.0f, 1024.0f) : m2[m];
            a2[m] = persa > 0 ? 1.0f : vinta > 0 ? fminf(a2[m] * 2.0f, 1024.0f) : a2[m];
            da[m] = fminf(1.0f, fmaxf(0.1f, da[m] + 0.1f * (persa - vinta)));
            dc[m] = fminf(1.0f, fmaxf(0.1f, dc[m] + 0.1f * (vinta - persa)));
            wr[m] += chiude * (vinta - wr[m]) * 0.1f;
            tp[m] = chiude > 0 ? 0.0f : tp[m];
            dur[m] = chiude > 0 || segno(s[m]) == 0.0f ? 0.0f : dur[m];
            chiusa[m] = chiude;                                                                             /* da qui in poi: 1 se alle 00:00 comincia una giocata nuova */
            dd[m] = 1.0f - pw[m] / pp[m];
        }

        /* 2. quanto budget: una regola alla volta, tutti i metodi insieme */
        for (int r = 0; r < R; r++) {
            float *f = F + (size_t)r * M, *w = W + (size_t)r * M;
            const float a = pa[r], h = pb[r], n0 = pk[r];
            const float *y1 = s1 + fin[r] * M, *y2 = s2 + fin[r] * M, *yw = fw + fin[r] * M, *ya = fa + fin[r] * M;
            switch (tipo[r]) {
            case FISSO: SIMD PER(m) f[m] = a; break;
            case IMPORTO: { float *y = Wy + (size_t)r * M; if (anno[t]) memcpy(y, w, riga); SIMD PER(m) f[m] = fminf(1.0f, a * y[m] / w[m]); break; }
            case FREQ_SOGLIA: SIMD PER(m) f[m] = (yw[m] + 0.5f * n0) > a * (ya[m] + n0) + 1e-3f ? 1.0f : h; break;                        /* i pari non contano */
            case FREQ_LINEARE: SIMD PER(m) f[m] = taglia(((yw[m] + 0.5f * n0) / (ya[m] + n0) - 0.5f) / a); break;
            case KELLY: SIMD PER(m) f[m] = taglia(a * y1[m] / (ya[m] + n0) * (ya[m] + 1e-6f) / (y2[m] + 1e-9f)); break;
            case FIDUCIA: SIMD PER(m) f[m] = taglia(y1[m] / (a * sqrtf(y2[m] + 1e-9f))); break;
            case FIDUCIA_SOGLIA: SIMD PER(m) f[m] = y1[m] > a * sqrtf(y2[m] + 1e-9f) ? 1.0f : h; break;
            case SOMMA: SIMD PER(m) f[m] = a * y1[m] > 0.0f ? 1.0f : h; break;
            case CURVA: { const float *y = cm + fin[r] * M; SIMD PER(m) f[m] = a * y[m] > 1e-5f ? 1.0f : h; break; }
            case PERSE_DI_FILA: SIMD PER(m) f[m] = ls[m] >= a ? h : n0; break;                                /* n0: quanto si mette finche' le perse di fila sono meno di a */
            case VINTE_DI_FILA: SIMD PER(m) f[m] = ws[m] >= a ? 1.0f : h; break;
            case MARTINGALA: SIMD PER(m) f[m] = fminf(1.0f, a * m2[m]); break;
            case ANTIMARTINGALA: SIMD PER(m) f[m] = fminf(1.0f, a * a2[m]); break;
            case DALEMBERT: memcpy(f, da, riga); break;
            case CONTRODALEMBERT: memcpy(f, dc, riga); break;
            case CARTA_DD: SIMD PER(m) f[m] = taglia(1.0f - dd[m] / a); break;
            case COMPRA_DD: SIMD PER(m) f[m] = taglia(dd[m] / a); break;
            case STOP_MESE: { float *y = Wm + (size_t)r * M; if (mese[t]) memcpy(y, w, riga); SIMD PER(m) { float q = w[m] / y[m] - 1.0f; f[m] = q < -a || q > h ? 0.0f : 1.0f; } break; }
            case CPPI: { float *y = Wy + (size_t)r * M; if (anno[t]) memcpy(y, w, riga); SIMD PER(m) f[m] = taglia(a * (1.0f - h * y[m] / w[m])); break; }
            case TIPP: { float *y = Pk + (size_t)r * M; SIMD PER(m) { y[m] = fmaxf(y[m], w[m]); f[m] = taglia(a * (1.0f - h * y[m] / w[m])); } break; }
            case STOP_GIOCATA: { float *y = fermo + (size_t)r * M; SIMD PER(m) { float q = chiusa[m] > 0 ? 0.0f : y[m]; y[m] = tp[m] < -a || tp[m] > h ? 1.0f : q; f[m] = 1.0f - y[m]; } break; }
            case MEDIA_RIBASSO: SIMD PER(m) f[m] = fminf(1.0f, 0.25f + 0.25f * floorf(fmaxf(0.0f, -tp[m]) / a)); break;
            case PIRAMIDE: SIMD PER(m) f[m] = fminf(1.0f, 0.25f + 0.25f * floorf(fmaxf(0.0f, tp[m]) / a)); break;
            case GRADUALE: SIMD PER(m) f[m] = fminf(1.0f, (dur[m] + 1.0f) / a); break;
            case FRESCO: SIMD PER(m) f[m] = dur[m] < a ? 1.0f : 0.0f; break;
            case MATURO: SIMD PER(m) f[m] = dur[m] >= a ? 1.0f : 0.0f; break;
            case CONTESTO: { float p = su[(size_t)t * J + j1[r]], q = giu[(size_t)t * J + j1[r]]; SIMD PER(m) { float v = fabsf(s[m]) > 1e-6f ? s[m] : L[m]; f[m] = v > 1e-6f ? p : v < -1e-6f ? q : 0.5f * (p + q); } break; }
            case VOL_PROPRIA: { float n = t < FIN[fin[r]] ? (t ? t : 1) : FIN[fin[r]]; SIMD PER(m) f[m] = fminf(1.0f, a / sqrtf(y2[m] * 365.0f / n + 1e-9f)); break; }
            case PRODOTTO: { const float *p = F + (size_t)j1[r] * M, *q = F + (size_t)j2[r] * M; SIMD PER(m) f[m] = p[m] * q[m]; break; }
            case ULTIME_GIOCATE: SIMD PER(m) f[m] = wr[m] > a ? 1.0f : h; break;
            case KELLY_GIOCATE: SIMD PER(m) {                                                              /* quota = p / perdita media - (1 - p) / vincita media, con n0 giocate di partenza al 50% */
                float p = (nv[m] + 0.5f * n0) / (nv[m] + np[m] + n0), v = (gv[m] + 1e-4f) / (nv[m] + 1e-2f), q = (gp[m] + 1e-4f) / (np[m] + 1e-2f);
                f[m] = nv[m] + np[m] < 1.0f ? 0.0f : taglia(a * (p / q - (1.0f - p) / v)); } break;
            case CLIMA: { const float *y = k1 + (size_t)(j1[r] * NC + clima[(size_t)t * NQ + j1[r]]) * M; SIMD PER(m) f[m] = y[m] > 0.0f ? 1.0f : h; break; }
            case CLIMA_FIDUCIA: { size_t z = (size_t)(j1[r] * NC + clima[(size_t)t * NQ + j1[r]]) * M; const float *y = k1 + z, *q = k2 + z; SIMD PER(m) f[m] = taglia(y[m] / (a * sqrtf(q[m] + 1e-9f))); break; }
            case OTTIMA: {
                SIMD PER(m) { f[m] = 0.0f; meglio[m] = 0.0f; }
                for (int q = 0; q < NO; q++) { const float *y = lq + (size_t)q * M, v = (q + 1.0f) / NO; SIMD PER(m) { float su = y[m] > meglio[m] ? 1.0f : 0.0f; f[m] = su > 0 ? v : f[m]; meglio[m] = su > 0 ? y[m] : meglio[m]; } }
                break; }
            case BANDA: { const float *p = F + (size_t)j1[r] * M; SIMD PER(m) f[m] = fabsf(p[m] - f[m]) > a ? p[m] : f[m]; break; }          /* f vale ancora la quota di ieri */
            case MEDIA: {
                memset(f, 0, riga);
                for (int q = j1[r]; q <= j2[r]; q++) { const float *p = F + (size_t)q * M; SIMD PER(m) f[m] += p[m]; }
                float v = 1.0f / (j2[r] - j1[r] + 1); SIMD PER(m) f[m] *= v; break; }
            case MIGLIORE: {                                                                                /* si sceglie il primo del mese, tra le regole da j1 a j2; a = 0: tutto il passato, 1: gli ultimi dodici mesi */
                float *y = scelta + (size_t)r * M;
                if (mese[t] || t == 0) {
                    PER(m) meglio[m] = 0.0f;
                    for (int q = j1[r]; q <= j2[r]; q++) { const float *w1 = W + (size_t)q * M, *w0 = foto + ((size_t)(mesi % FOTO) * R + q) * M; SIMD PER(m) { float v = a > 0 ? w1[m] / w0[m] : w1[m], su = v > meglio[m] * 1.00001f ? 1.0f : 0.0f; y[m] = su > 0 ? (float)q : y[m]; meglio[m] = su > 0 ? v : meglio[m]; } }
                }
                PER(m) f[m] = F[(size_t)y[m] * M + m];
                break; }
            default: return 2;
            }
        }
        if (mese[t]) { memcpy(foto + (size_t)(mesi % FOTO) * R * M, W, (size_t)R * riga); mesi++; }      /* i conti com'erano ieri sera */

        /* 3. i conti, solo dopo aver deciso tutte le regole: si pagano i cambi delle 00:00 e quelli dentro la giornata */
        for (int r = 0; r < R; r++) {
            float *f = F + (size_t)r * M, *w = W + (size_t)r * M;
            float *p = Ep + (size_t)r * M, *bb = b + (size_t)r * M, *kk = k + (size_t)r * M;
            SIMD PER(m) {
                float cambi = fabsf(f[m] * s[m] - p[m]) + f[m] * u[m], y = 1.0f + f[m] * g[m] - c * cambi;
                w[m] *= y < 0.05f ? 0.05f : y;
                p[m] = f[m] * e[m];
                bb[m] += f[m] * x[m];
                kk[m] += cambi;
            }
            if (t % 7 == 6) {
                size_t z = ((size_t)r * (T / 7) + t / 7) * M;
                float *a0 = W0 + (size_t)r * M;
                SIMD PER(m) { A[z + m] = w[m] / a0[m] - 1.0f; B[z + m] = bb[m]; K[z + m] = kk[m]; a0[m] = w[m]; bb[m] = 0.0f; kk[m] = 0.0f; }
            }
        }

        /* 4. il conto di carta del metodo, sempre con tutto il budget */
        float *D1 = c1 + (size_t)(t + 1) * M, *D2 = c2 + (size_t)(t + 1) * M, *DW = cw + (size_t)(t + 1) * M, *DA = ca + (size_t)(t + 1) * M;
        double *DC = cc + (size_t)(t + 1) * M;
        SIMD PER(m) {
            float n = g[m] - c * (fabsf(s[m] - ep[m]) + u[m]), viva = fabsf(x[m]) > 1e-6f || u[m] > 1e-6f ? 1.0f : 0.0f;
            D1[m] = C1[m] + n; D2[m] = C2[m] + n * n; DW[m] = CW[m] + (n > 0.0f ? viva : 0.0f); DA[m] = CA[m] + viva; DC[m] = CC[m] + D1[m];
            float y = 1.0f + n; pw[m] *= y < 0.05f ? 0.05f : y;
            pp[m] = fmaxf(pp[m], pw[m]);
            tp[m] += n; dur[m] += viva; attivo[m] = viva; chiusa[m] = u[m] > 1e-6f ? 1.0f : 0.0f; ep[m] = e[m];
        }
        for (int q = 0; q < NQ; q++) {
            size_t z = (size_t)(q * NC + clima[(size_t)t * NQ + q]) * M;
            float *y = k1 + z, *v = k2 + z;
            SIMD PER(m) { float n = D1[m] - C1[m]; y[m] += n; v[m] += n * n; }
        }
        for (int q = 0; q < NO; q++) { float *y = lq + (size_t)q * M, v = (q + 1.0f) / NO; SIMD PER(m) { float x1 = 1.0f + v * (D1[m] - C1[m]); y[m] += logf(x1 < 0.05f ? 0.05f : x1); } }
    }
    free(cc);
    float *via[] = {c1, c2, cw, ca, s1, s2, fw, fa, cm, ep, pw, pp, dd, tp, dur, ls, ws, m2, a2, da, dc, wr, chiusa, attivo, gv, gp, nv, np, F, W, Ep, W0, b, k, Wy, Wm, Pk, fermo, k1, k2, lq, foto, scelta, meglio};
    for (size_t i = 0; i < sizeof(via) / sizeof(*via); i++) free(via[i]);
    return 0;
}

/* Per ogni regola, periodo e metodo, dalle settimane: crescita netta con piu' costi, somma e quadrati dell'abilita' netta, esposizione, cambi, caduta massima (chiusure settimanali).
   mu: rendimento medio giornaliero di Bitcoin nel periodo. dcosti: quanto si risparmia per ogni cambio rispetto al costo del motore. */
void riassumi(int R, int SETT, int M, int P, int Q, const int *da, const int *a, const float *mu, const float *dcosti, const float *A, const float *B, const float *K,
              float *cresce, float *e1, float *e2, float *espo, float *cambi, float *caduta)
{
    float *w = aligned_alloc(64, (sizeof(float) * M * 2 + 63) / 64 * 64), *pk = w + M;
    for (int r = 0; r < R; r++)
        for (int p = 0; p < P; p++) {
            size_t o = ((size_t)r * P + p) * M;
            float *s1 = e1 + o, *s2 = e2 + o, *x = espo + o, *k = cambi + o, *d = caduta + o;
            PER(m) { s1[m] = s2[m] = x[m] = k[m] = d[m] = 0.0f; w[m] = pk[m] = 1.0f; }
            for (int q = 0; q < Q; q++) { float *y = cresce + ((size_t)r * Q + q) * P * M + (size_t)p * M; PER(m) y[m] = 1.0f; }
            for (int t = da[p]; t < a[p]; t++) {
                size_t z = ((size_t)r * SETT + t) * M;
                const float *aa = A + z, *bb = B + z, *kk = K + z;
                SIMD PER(m) {
                    float v = aa[m] - mu[p] * bb[m];
                    s1[m] += v; s2[m] += v * v; x[m] += bb[m]; k[m] += kk[m];
                    w[m] *= 1.0f + aa[m]; pk[m] = fmaxf(pk[m], w[m]); d[m] = fminf(d[m], w[m] / pk[m] - 1.0f);
                }
                for (int q = 0; q < Q; q++) { float *y = cresce + ((size_t)r * Q + q) * P * M + (size_t)p * M, v = dcosti[q]; SIMD PER(m) y[m] *= 1.0f + aa[m] + v * kk[m]; }
            }
        }
    free(w);
}
