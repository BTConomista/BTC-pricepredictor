/* Backtest V6, motore: prova tutte le combinazioni di s indicatori su W mercati insieme (0 = vero, gli altri finti).

   Per ogni blocco j di 91 giorni i pesi si stimano sul passato (regressione regolarizzata) e si giudicano sul blocco: punti = errore
   quadratico tolto alla probabilità di base, 2xe - x*x. Tutto si ricava dai prodotti già fatti:
     G[k][l][j]  indicatori k e l nel passato (con la regolarizzazione sulla diagonale)    B[k][j][w]  indicatore k ed errore nel passato
     N[k][l][j]  indicatori k e l nel blocco                                               C[k][j][w]  indicatore k ed errore nel blocco
   Aggiungere c a un insieme A: u = inv(G_AA) G_Ac, s = G_cc - u'G_Ac, peso g = (B_c - G_cA b_A)/s, e i punti cambiano di g (2h - r g). */
#include <math.h>
#include <omp.h>
#include <stdlib.h>
#include <string.h>

#define RMAX 3
#define FASCIA 12            /* quanti ultimi indicatori tenere in cache */
#define SOGLIE 6
static const float SOGLIA[SOGLIE] = {1.0f, 2.0f, 2.5f, 3.0f, 3.5f, 4.0f};

typedef struct {             /* tutto quello che serve in lettura */
    int K, J, W, j0, Q, T, s;
    float s0;
    const float *G, *N, *B, *C;
} Dati;

typedef struct {             /* risultati di un processo */
    float *zmax, *pmax;      /* [W] la z e i punti della combinazione migliore */
    double *sopra;           /* [SOGLIE + 1][W] quante superano ogni soglia di z; ultima riga: quante tolgono errore */
    float *tz, *tp;          /* [T] elenco delle migliori vere per z */
    int *ti, nt;
    float *hv, *hmin;        /* [J][W][Q], [J][W]: le Q migliori fino al blocco j - 2, per mercato */
    int *hi;
} Esiti;

static void inserisci(const Dati *D, Esiti *E, int j, int w, float v, const int *id) {
    float *q = E->hv + ((size_t)j * D->W + w) * D->Q;
    int *n = E->hi + ((size_t)j * D->W + w) * D->Q * D->s, m = 0;
    for (int i = 1; i < D->Q; i++) if (q[i] < q[m]) m = i;
    q[m] = v;
    memcpy(n + m * D->s, id, D->s * sizeof(int));
    float x = q[0];
    for (int i = 1; i < D->Q; i++) if (q[i] < x) x = q[i];
    E->hmin[(size_t)j * D->W + w] = x;
}

static void elenco(const Dati *D, Esiti *E, float z, float p, const int *id) {
    int i = E->nt < D->T ? E->nt++ : D->T - 1;
    if (E->nt == D->T && i == D->T - 1 && E->tz[i] > z && E->ti[i * D->s] >= 0) return;
    while (i > 0 && E->tz[i - 1] < z) {
        E->tz[i] = E->tz[i - 1]; E->tp[i] = E->tp[i - 1];
        memcpy(E->ti + i * D->s, E->ti + (i - 1) * D->s, D->s * sizeof(int));
        i--;
    }
    E->tz[i] = z; E->tp[i] = p;
    memcpy(E->ti + i * D->s, id, D->s * sizeof(int));
}

/* Stato di un insieme A di r indicatori: inversa P[j], pesi b[k][j][w], punti S[j][w]. */
static void stato(const Dati *D, int r, const int *A, float *P, float *b, float *S) {
    const int K = D->K, J = D->J, W = D->W;
    for (int j = 0; j < J; j++) {
        double M[RMAX][2 * RMAX];
        for (int p = 0; p < r; p++) for (int q = 0; q < r; q++) { M[p][q] = D->G[((size_t)A[p] * K + A[q]) * J + j]; M[p][r + q] = p == q; }
        for (int p = 0; p < r; p++) {                                           /* Gauss-Jordan: la matrice è definita positiva */
            double d = 1 / M[p][p];
            for (int q = 0; q < 2 * r; q++) M[p][q] *= d;
            for (int i = 0; i < r; i++) if (i != p) { double f = M[i][p]; for (int q = 0; q < 2 * r; q++) M[i][q] -= f * M[p][q]; }
        }
        float *Sj = S + (size_t)j * W;
        memset(Sj, 0, W * sizeof(float));
        for (int p = 0; p < r; p++) {
            float *bp = b + ((size_t)p * J + j) * W;
            memset(bp, 0, W * sizeof(float));
            for (int q = 0; q < r; q++) {
                const float *Bq = D->B + ((size_t)A[q] * J + j) * W, f = (float)M[p][r + q];
                P[(j * r + p) * r + q] = f;
                #pragma omp simd
                for (int w = 0; w < W; w++) bp[w] += f * Bq[w];
            }
        }
        for (int p = 0; p < r; p++) {
            const float *bp = b + ((size_t)p * J + j) * W, *Cp = D->C + ((size_t)A[p] * J + j) * W;
            #pragma omp simd
            for (int w = 0; w < W; w++) Sj[w] += 2 * bp[w] * Cp[w];
            for (int q = 0; q < r; q++) {
                const float *bq = b + ((size_t)q * J + j) * W, n = D->N[((size_t)A[p] * K + A[q]) * J + j];
                #pragma omp simd
                for (int w = 0; w < W; w++) Sj[w] -= n * bp[w] * bq[w];
            }
        }
    }
}

/* L'insieme A più c: punti per blocco, classifica fino al blocco j - 2, z contro la media di tutti i mercati (così vero e finti sono trattati allo stesso modo).
   r è una costante a ogni chiamata. */
static inline __attribute__((always_inline)) void aggiungi(const Dati *D, Esiti *E, const int r, const int *id, const float *restrict P, const float *restrict b, const float *restrict S) {
    const int K = D->K, J = D->J, W = D->W, c = id[r];
    float tot[W] __attribute__((aligned(64))), cum[W] __attribute__((aligned(64))), uno[W] __attribute__((aligned(64))), due[W] __attribute__((aligned(64)));
    memset(tot, 0, sizeof tot); memset(cum, 0, sizeof cum); memset(uno, 0, sizeof uno);
    const float *gc[RMAX], *nc[RMAX], *Gcc = D->G + ((size_t)c * K + c) * J, *Ncc = D->N + ((size_t)c * K + c) * J;
    for (int p = 0; p < r; p++) { gc[p] = D->G + ((size_t)id[p] * K + c) * J; nc[p] = D->N + ((size_t)id[p] * K + c) * J; }
    for (int j = 0; j < J; j++) {
        float u[RMAX], g[RMAX], n[RMAX], s = Gcc[j], ro = Ncc[j];
        for (int p = 0; p < r; p++) { g[p] = gc[p][j]; u[p] = 0; for (int q = 0; q < r; q++) u[p] += P[(j * r + p) * r + q] * gc[q][j]; }
        for (int p = 0; p < r; p++) {
            s -= u[p] * g[p];
            n[p] = nc[p][j];
            for (int q = 0; q < r; q++) n[p] -= u[q] * D->N[((size_t)id[p] * K + id[q]) * J + j];
            ro -= u[p] * (nc[p][j] + n[p]);                                     /* quadrato di c senza la parte spiegata da A */
        }
        const float *Bc = D->B + ((size_t)c * J + j) * W, *Cc = D->C + ((size_t)c * J + j) * W, *Sj = r ? S + (size_t)j * W : 0, is = 1 / s;
        const float *bp[RMAX], *Cp[RMAX];
        for (int p = 0; p < r; p++) { bp[p] = b + ((size_t)p * J + j) * W; Cp[p] = D->C + ((size_t)id[p] * J + j) * W; }
        const float *hm = E->hmin + (size_t)j * W;
        const int valuta = j >= D->j0;
        int trovati = 0;
        if (valuta) {
            #pragma omp simd reduction(+ : trovati)
            for (int w = 0; w < W; w++) trovati += cum[w] > hm[w];
            if (trovati) for (int w = 0; w < W; w++) if (cum[w] > hm[w]) inserisci(D, E, j, w, cum[w], id);
        }
        #pragma omp simd
        for (int w = 0; w < W; w++) {
            float x = Bc[w], h = Cc[w];
            for (int p = 0; p < r; p++) { x -= g[p] * bp[p][w]; h -= u[p] * Cp[p][w] + n[p] * bp[p][w]; }
            x *= is;
            due[w] = (r ? Sj[w] : 0) + x * (2 * h - ro * x);
        }
        #pragma omp simd
        for (int w = 0; w < W; w++) { cum[w] += uno[w]; uno[w] = due[w]; }      /* il blocco j - 1 non è ancora maturo: entra al giro dopo */
        if (valuta) {
            #pragma omp simd
            for (int w = 0; w < W; w++) tot[w] += due[w];
        }
    }
    float m = 0, v = 0;
    #pragma omp simd reduction(+ : m)
    for (int w = 0; w < W; w++) m += tot[w];
    m /= W;
    #pragma omp simd reduction(+ : v)
    for (int w = 0; w < W; w++) v += (tot[w] - m) * (tot[w] - m);
    const float f = 1 / (sqrtf(v / W) + D->s0);
    float z[W] __attribute__((aligned(64)));
    #pragma omp simd
    for (int w = 0; w < W; w++) {
        z[w] = (tot[w] - m) * f;
        E->zmax[w] = z[w] > E->zmax[w] ? z[w] : E->zmax[w];
        E->pmax[w] = tot[w] > E->pmax[w] ? tot[w] : E->pmax[w];
        E->sopra[SOGLIE * W + w] += tot[w] > 0;
    }
    for (int k = 0; k < SOGLIE; k++) {
        double *q = E->sopra + (size_t)k * W;
        #pragma omp simd
        for (int w = 0; w < W; w++) q[w] += z[w] > SOGLIA[k];
    }
    if (E->nt < D->T || z[0] > E->tz[D->T - 1]) elenco(D, E, z[0], tot[0], id);
}

static void scegli(const Dati *D, Esiti *E, int r, const int *id, const float *P, const float *b, const float *S) {
    if (r == 0) aggiungi(D, E, 0, id, P, b, S);
    else if (r == 1) aggiungi(D, E, 1, id, P, b, S);
    else if (r == 2) aggiungi(D, E, 2, id, P, b, S);
    else aggiungi(D, E, 3, id, P, b, S);
}

/* Tutte le combinazioni con i primi s - 2 indicatori fissati in `id`: gli ultimi due (b, c) girano a fasce perché c resti in cache. */
static void ramo(const Dati *D, Esiti *E, int *id, int primo, float *P, float *b, float *S) {
    const int K = D->K, r = D->s - 1, x = r - 1;
    const size_t np = (size_t)D->J * r * r, nb = (size_t)r * D->J * D->W, ns = (size_t)D->J * D->W;
    for (int k = primo; k < K; k++) { id[x] = k; stato(D, r, id, P + np * k, b + nb * k, S + ns * k); }
    for (int c0 = primo + 1; c0 < K; c0 += FASCIA)
        for (int k = primo; k < K && k < c0 + FASCIA - 1; k++) {
            id[x] = k;
            for (int c = k + 1 > c0 ? k + 1 : c0; c < K && c < c0 + FASCIA; c++) { id[x + 1] = c; scegli(D, E, r, id, P + np * k, b + nb * k, S + ns * k); }
        }
}

int cerca(int K, int J, int W, int s, int j0, int Q, int T, float s0, const float *G, const float *N, const float *B, const float *C,
          float *zmax, float *pmax, double *sopra, float *tz, float *tp, int *ti, float *hv, int *hi, int processi) {
    if (s < 1 || s > RMAX + 1 || K < s) return 1;
    Dati D = {K, J, W, j0, Q, T, s, s0, G, N, B, C};
    const size_t nh = (size_t)J * W * Q;
    for (int w = 0; w < W; w++) zmax[w] = pmax[w] = -INFINITY;
    memset(sopra, 0, (SOGLIE + 1) * (size_t)W * sizeof(double));
    for (int i = 0; i < T; i++) tz[i] = -INFINITY;
    for (int i = 0; i < T * s; i++) ti[i] = -1;
    for (size_t i = 0; i < nh; i++) hv[i] = 0;                                  /* si sceglie solo chi finora ha tolto errore */
    for (size_t i = 0; i < nh * s; i++) hi[i] = -1;
    int errore = 0;
    #pragma omp parallel num_threads(processi)
    {
        Esiti E = {malloc(W * 4), malloc(W * 4), calloc((SOGLIE + 1) * (size_t)W, 8), malloc(T * 4), malloc(T * 4), malloc((size_t)T * s * 4), 0, calloc(nh, 4), calloc((size_t)J * W, 4), malloc(nh * s * 4)};
        const int r = s - 1;
        const size_t kk = s > 1 ? K : 1;
        float *P = malloc((kk * J * r * r + 16) * 4), *b = malloc((kk * r * J * W + 16) * 4), *S = malloc((kk * J * W + 16) * 4);
        if (!E.hi || !P || !b || !S || !E.hv) {
            #pragma omp atomic write
            errore = 2;
        } else {
            for (int w = 0; w < W; w++) E.zmax[w] = E.pmax[w] = -INFINITY;
            for (int i = 0; i < T; i++) E.tz[i] = -INFINITY;
            for (int i = 0; i < T * s; i++) E.ti[i] = -1;
            for (size_t i = 0; i < nh * s; i++) E.hi[i] = -1;
            int id[RMAX + 1];
            if (s == 1) {
                #pragma omp for schedule(dynamic, 4)
                for (int c = 0; c < K; c++) { id[0] = c; scegli(&D, &E, 0, id, P, b, S); }
            } else if (s == 2) {
                #pragma omp single
                ramo(&D, &E, id, 0, P, b, S);
            } else if (s == 3) {
                #pragma omp for schedule(dynamic, 1)
                for (int a = 0; a < K - 2; a++) { id[0] = a; ramo(&D, &E, id, a + 1, P, b, S); }
            } else {
                #pragma omp for schedule(dynamic, 1)
                for (int q = 0; q < K * K; q++) { id[0] = q / K; id[1] = q % K; if (id[1] > id[0] && id[1] < K - 2) ramo(&D, &E, id, id[1] + 1, P, b, S); }
            }
            #pragma omp critical
            {
                for (int w = 0; w < W; w++) { if (E.zmax[w] > zmax[w]) zmax[w] = E.zmax[w]; if (E.pmax[w] > pmax[w]) pmax[w] = E.pmax[w]; }
                for (size_t i = 0; i < (SOGLIE + 1) * (size_t)W; i++) sopra[i] += E.sopra[i];
                Esiti F = {0, 0, 0, tz, tp, ti, 0, 0, 0, 0};
                F.nt = 0; while (F.nt < T && ti[F.nt * s] >= 0) F.nt++;
                for (int i = 0; i < E.nt; i++) if (F.nt < T || E.tz[i] > tz[T - 1]) elenco(&D, &F, E.tz[i], E.tp[i], E.ti + i * s);
                for (size_t h = 0; h < (size_t)J * W; h++) for (int i = 0; i < Q; i++) {
                    float x = E.hv[h * Q + i];
                    int m = 0;
                    for (int q = 1; q < Q; q++) if (hv[h * Q + q] < hv[h * Q + m]) m = q;
                    if (x > hv[h * Q + m]) { hv[h * Q + m] = x; memcpy(hi + (h * Q + m) * s, E.hi + (h * Q + i) * s, s * 4); }
                }
            }
        }
        free(E.zmax); free(E.pmax); free(E.sopra); free(E.tz); free(E.tp); free(E.ti); free(E.hv); free(E.hmin); free(E.hi); free(P); free(b); free(S);
    }
    return errore;
}

/* Media delle previsioni delle Q combinazioni scelte per ogni blocco e mercato. X[j]: giorni del blocco x indicatori; esce x[giorno][w]. */
int media(int K, int J, int W, int s, int Q, const float *G, const float *B, const int *inizio, const float *X, const int *hi, float *esce, int processi) {
    #pragma omp parallel for num_threads(processi) schedule(dynamic, 1)
    for (int j = 0; j < J; j++) for (int w = 0; w < W; w++) {
        const int *id = hi + ((size_t)j * W + w) * Q * s;
        double peso[RMAX + 1];
        int n = 0;
        for (int i = 0; i < Q; i++) n += id[i * s] >= 0;
        for (int i = 0; i < Q; i++) {
            const int *q = id + i * s;
            if (q[0] < 0) continue;
            double M[RMAX + 1][RMAX + 2];
            for (int a = 0; a < s; a++) { for (int b = 0; b < s; b++) M[a][b] = G[((size_t)q[a] * K + q[b]) * J + j]; M[a][s] = B[((size_t)q[a] * J + j) * W + w]; }
            for (int a = 0; a < s; a++) { double d = 1 / M[a][a]; for (int b = a; b <= s; b++) M[a][b] *= d;
                for (int k = 0; k < s; k++) if (k != a) { double f = M[k][a]; for (int b = a; b <= s; b++) M[k][b] -= f * M[a][b]; } }
            for (int a = 0; a < s; a++) peso[a] = M[a][s] / n;
            for (int t = inizio[j]; t < inizio[j + 1]; t++) { double x = 0; for (int a = 0; a < s; a++) x += peso[a] * X[(size_t)t * K + q[a]]; esce[(size_t)t * W + w] += (float)x; }
        }
    }
    return 0;
}

/* Regole «A e B (e C)»: condizioni sì/no come file di bit, 64 giorni per parola. Prime T1 parole: scoperta; le altre T2: verifica.
   D = successi in più della frequenza di base nei giorni in cui la regola vale. zmax: la più grande |z| di ogni mercato, su tutto il periodo.
   Le Q regole con la |z| più alta nella scoperta si seguono nella verifica: hd = successi in più nel verso scelto, hn = giorni. */
typedef struct { float *zmax, *tz, *hz, *hd; int *ti, *hn, nt; double conta; float *minimo; } Regole;

static void regola(const int T1, const int TT, const int W, const int s, const int Q, const int T, const float s0, const int m1, const int m2,
                   const unsigned long long *m, const unsigned long long *Y, const float *b1, const float *b2, const int *id, Regole *E) {
    int N1 = 0, N2 = 0;
    for (int t = 0; t < T1; t++) N1 += __builtin_popcountll(m[t]);
    for (int t = T1; t < TT; t++) N2 += __builtin_popcountll(m[t]);
    if (N1 < m1 || N2 < m2) return;
    E->conta += 1;
    unsigned long long a[2][W] __attribute__((aligned(64)));
    memset(a, 0, sizeof a);
    for (int t = 0; t < TT; t++) {
        const unsigned long long k = m[t], *y = Y + (size_t)t * W;
        unsigned long long *q = a[t >= T1];
        if (!k) continue;
        #pragma omp simd
        for (int w = 0; w < W; w++) q[w] += __builtin_popcountll(k & y[w]);
    }
    float D1[W] __attribute__((aligned(64))), D2[W] __attribute__((aligned(64))), D[W] __attribute__((aligned(64))), u = 0, u1 = 0, v = 0, v1 = 0;
    #pragma omp simd reduction(+ : u, u1)
    for (int w = 0; w < W; w++) { D1[w] = (float)a[0][w] - N1 * b1[w]; D2[w] = (float)a[1][w] - N2 * b2[w]; D[w] = D1[w] + D2[w]; u += D[w]; u1 += D1[w]; }
    u /= W; u1 /= W;
    #pragma omp simd reduction(+ : v, v1)
    for (int w = 0; w < W; w++) { v += (D[w] - u) * (D[w] - u); v1 += (D1[w] - u1) * (D1[w] - u1); }
    const float f = 1 / fmaxf(sqrtf(v / W), s0), f1 = 1 / fmaxf(sqrtf(v1 / W), s0);
    for (int w = 0; w < W; w++) {
        const float z = (D[w] - u) * f, z1 = (D1[w] - u1) * f1;
        if (fabsf(z) > E->zmax[w]) E->zmax[w] = fabsf(z);
        if (fabsf(z1) > E->minimo[w]) {
            float *q = E->hz + (size_t)w * Q;
            int k = 0;
            for (int i = 1; i < Q; i++) if (q[i] < q[k]) k = i;
            q[k] = fabsf(z1); E->hd[(size_t)w * Q + k] = z1 > 0 ? D2[w] : -D2[w]; E->hn[(size_t)w * Q + k] = N2;
            float x = q[0];
            for (int i = 1; i < Q; i++) if (q[i] < x) x = q[i];
            E->minimo[w] = x;
        }
    }
    const float z = fabsf((D[0] - u) * f);
    if (E->nt == T && z <= E->tz[T - 1]) return;
    int i = E->nt < T ? E->nt++ : T - 1;
    while (i > 0 && E->tz[i - 1] < z) { E->tz[i] = E->tz[i - 1]; memcpy(E->ti + i * s, E->ti + (i - 1) * s, s * sizeof(int)); i--; }
    E->tz[i] = z;
    memcpy(E->ti + i * s, id, s * sizeof(int));
}

int regole(int R, int T1, int TT, int W, int s, int Q, int T, float s0, int m1, int m2, const unsigned long long *M, const int *di, const unsigned long long *Y, const float *b1, const float *b2,
           float *zmax, float *tz, int *ti, float *hz, float *hd, int *hn, double *conta, int processi) {
    if (s < 1 || s > 3) return 1;
    for (int w = 0; w < W; w++) zmax[w] = 0;
    for (int i = 0; i < T; i++) tz[i] = 0;
    for (int i = 0; i < T * s; i++) ti[i] = -1;
    for (int i = 0; i < W * Q; i++) { hz[i] = hd[i] = 0; hn[i] = 0; }
    *conta = 0;
    #pragma omp parallel num_threads(processi)
    {
        Regole E = {calloc(W, 4), calloc(T, 4), calloc((size_t)W * Q, 4), calloc((size_t)W * Q, 4), malloc((size_t)T * s * 4), calloc((size_t)W * Q, 4), 0, 0, calloc(W, 4)};
        unsigned long long m[TT], q[TT];
        #pragma omp for schedule(dynamic, 1)
        for (int a = 0; a < R; a++) {
            const unsigned long long *A = M + (size_t)a * TT;
            int id[3] = {a, 0, 0};
            if (s == 1) { regola(T1, TT, W, s, Q, T, s0, m1, m2, A, Y, b1, b2, id, &E); continue; }
            for (int b = a + 1; b < R; b++) {
                if (di[b] == di[a]) continue;
                for (int t = 0; t < TT; t++) m[t] = A[t] & M[(size_t)b * TT + t];
                id[1] = b;
                if (s == 2) { regola(T1, TT, W, s, Q, T, s0, m1, m2, m, Y, b1, b2, id, &E); continue; }
                int n = 0;
                for (int t = 0; t < TT; t++) n += __builtin_popcountll(m[t]);
                if (n < m1 + m2) continue;
                for (int c = b + 1; c < R; c++) {
                    if (di[c] == di[b] || di[c] == di[a]) continue;
                    for (int t = 0; t < TT; t++) q[t] = m[t] & M[(size_t)c * TT + t];
                    id[2] = c;
                    regola(T1, TT, W, s, Q, T, s0, m1, m2, q, Y, b1, b2, id, &E);
                }
            }
        }
        #pragma omp critical
        {
            *conta += E.conta;
            for (int w = 0; w < W; w++) if (E.zmax[w] > zmax[w]) zmax[w] = E.zmax[w];
            for (int i = 0; i < E.nt; i++) {
                if (E.tz[i] <= tz[T - 1]) break;
                int k = T - 1;
                while (k > 0 && tz[k - 1] < E.tz[i]) { tz[k] = tz[k - 1]; memcpy(ti + k * s, ti + (k - 1) * s, s * 4); k--; }
                tz[k] = E.tz[i];
                memcpy(ti + k * s, E.ti + i * s, s * 4);
            }
            for (int w = 0; w < W; w++) for (int i = 0; i < Q; i++) {
                int k = 0;
                for (int x = 1; x < Q; x++) if (hz[w * Q + x] < hz[w * Q + k]) k = x;
                if (E.hz[w * Q + i] > hz[w * Q + k]) { hz[w * Q + k] = E.hz[w * Q + i]; hd[w * Q + k] = E.hd[w * Q + i]; hn[w * Q + k] = E.hn[w * Q + i]; }
            }
        }
        free(E.zmax); free(E.tz); free(E.hz); free(E.hd); free(E.ti); free(E.hn); free(E.minimo);
    }
    return 0;
}

/* Per ogni colonna di x (K x n, NaN solo all'inizio): -1 sotto il primo terzo dei valori dei giorni prima, +1 sopra il secondo, 0 altrimenti o con meno di `minimo` giorni. */
int terzi(int K, int n, int minimo, const double *x, signed char *out, int processi) {
    #pragma omp parallel num_threads(processi)
    {
        double *s = malloc(n * sizeof(double));
        #pragma omp for schedule(dynamic, 8)
        for (int k = 0; k < K; k++) {
            const double *v = x + (size_t)k * n;
            signed char *o = out + (size_t)k * n;
            int m = 0;
            for (int t = 0; t < n; t++) {
                o[t] = 0;
                if (v[t] != v[t]) continue;
                if (m >= minimo) {
                    double q[2];
                    for (int i = 0; i < 2; i++) { double p = (i + 1) * (m - 1) / 3.0; int a = (int)p; q[i] = s[a] + (a + 1 < m ? (p - a) * (s[a + 1] - s[a]) : 0); }
                    o[t] = v[t] > q[1] ? 1 : v[t] < q[0] ? -1 : 0;
                }
                int a = 0, b = m;
                while (a < b) { int c = (a + b) / 2; if (s[c] < v[t]) a = c + 1; else b = c; }
                memmove(s + a + 1, s + a, (m - a) * sizeof(double));
                s[a] = v[t]; m++;
            }
        }
        free(s);
    }
    return 0;
}
