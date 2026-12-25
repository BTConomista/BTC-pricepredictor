/* Reference binary probability scorer for future research.
 * Not the legacy aggregate polynomial motor. Inputs are explicit row-level
 * probabilities, corrections, outcomes and a fixed shared row mask.
 * Missing correction (NaN) falls back only in declared fallback mode.
 */
#include <math.h>
#include <stddef.h>
#include <stdint.h>

static double bounded(double x, double lo, double hi) {
    return x < lo ? lo : (x > hi ? hi : x);
}
static double log_loss(double p, double y, double eps) {
    p = bounded(p, eps, 1.0-eps);
    return y == 1.0 ? -log(p) : -log1p(-p);
}
/* Candidate-major d[m*n]. Output candidate-major sums: Brier, baseline
 * Brier, log loss, baseline log loss. Counts: evaluated, missing correction
 * fallback, lower clipped, upper clipped. 0 = success, nonzero = invalid.
 */
int bounded_score(size_t n, size_t m, const double *y, const double *p0,
                  const double *d, const uint8_t *mask, int fallback,
                  double eps, double *result, uint64_t *counts) {
    if (!n || !m || !isfinite(eps) || eps <= 0.0 || eps >= 0.5 ||
        1.0-eps >= 1.0 || (fallback!=0 && fallback!=1)) return 1;
    for (size_t j=0; j<m; ++j) {
        double bc=0, bb=0, lc=0, lb=0;
        uint64_t c=0, missing=0, below=0, above=0;
        for (size_t i=0; i<n; ++i) {
            if (!mask[i]) continue;
            const double b=p0[i], target=y[i];
            double adjust=d[j*n+i];
            if (!(target==0.0 || target==1.0) || !isfinite(b) ||
                b<0.0 || b>1.0) return 2;
            if (isnan(adjust)) {
                if (!fallback) return 3;
                adjust=0.0; ++missing;
            } else if (!isfinite(adjust)) return 4;
            double raw=b+adjust;
            below += raw<0.0; above += raw>1.0;
            double prob=bounded(raw,0.0,1.0);
            double ec=prob-target, eb=b-target;
            bc += ec*ec; bb += eb*eb;
            lc += log_loss(prob,target,eps); lb += log_loss(b,target,eps);
            ++c;
        }
        result[4*j]=bc; result[4*j+1]=bb;
        result[4*j+2]=lc; result[4*j+3]=lb;
        counts[4*j]=c; counts[4*j+1]=missing;
        counts[4*j+2]=below; counts[4*j+3]=above;
    }
    return 0;
}
