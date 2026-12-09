/* CPU backend of the cross-backend harness.
 *
 * Uses the generated scoring_split_core.h unchanged (score_user_cpu, one
 * item at a time, every tree inlined as nested if/else). Parallelism is added
 * here, the simplest way: split the item range into T contiguous slices, one
 * pthread each ("thread per slice of items"; each thread walks all trees for
 * each of its items). Top-K: each thread keeps a K-element heap over its slice,
 * then the T*K candidates are merged.
 *
 * Usage: cpu_harness DATADIR OUTDIR MODEL SIZES ITERS THREADS K
 */
#include "scoring_split_core.h"
#include "common.h"
#include <pthread.h>

typedef struct {
    const float* user; const float* items; float* scores;
    long lo, hi; int k; int* tk_idx; float* tk_sc;
} Job;

static void* worker(void* p) {
    Job* j = (Job*)p;
    long n = j->hi - j->lo;
    score_user_cpu(j->user, j->items + j->lo * NUM_ITEM_FEATURES, j->scores + j->lo, (int)n);
    if (j->k > 0) {
        heap_topk(j->scores + j->lo, n, j->k, j->tk_idx, j->tk_sc);
        for (int i = 0; i < j->k && i < n; i++) j->tk_idx[i] += (int)j->lo;
    }
    return NULL;
}

/* Score n items with T threads; if k > 0 also return the global top-K. */
static void score_par(const float* user, const float* items, float* scores, long n, int T, int k,
                      int* out_idx, float* out_sc) {
    pthread_t th[256]; Job jobs[256];
    int* cidx = k ? (int*)malloc((size_t)T * k * sizeof(int)) : NULL;
    float* csc = k ? (float*)malloc((size_t)T * k * sizeof(float)) : NULL;
    for (int t = 0; t < T; t++) {
        jobs[t] = (Job){user, items, scores, n * t / T, n * (t + 1) / T, k,
                        k ? cidx + t * k : NULL, k ? csc + t * k : NULL};
        if (k) for (int i = 0; i < k; i++) { cidx[t * k + i] = -1; csc[t * k + i] = -1e30f; }
        pthread_create(&th[t], NULL, worker, &jobs[t]);
    }
    for (int t = 0; t < T; t++) pthread_join(th[t], NULL);
    if (k) {
        int* m_idx = (int*)malloc(k * sizeof(int));
        heap_topk(csc, (long)T * k, k, m_idx, out_sc);
        for (int i = 0; i < k; i++) out_idx[i] = cidx[m_idx[i]];
        free(m_idx); free(cidx); free(csc);
    }
}

int main(int argc, char** argv) {
    if (argc < 8) { fprintf(stderr, "usage: %s DATADIR OUTDIR MODEL SIZES ITERS THREADS K\n", argv[0]); return 2; }
    const char *dir = argv[1], *out = argv[2], *model = argv[3];
    long sizes[16]; int ns = parse_sizes(argv[4], sizes, 16);
    int iters = atoi(argv[5]), T = atoi(argv[6]), K = atoi(argv[7]);
    if (T < 1) T = 1;
    if (T > 256) T = 256;
    HData d = load_data(dir, NUM_USER_FEATURES, NUM_ITEM_FEATURES);
    float* scores = (float*)malloc((size_t)d.n_items * sizeof(float));
    int* tk_idx = (int*)malloc(K * sizeof(int));
    float* tk_sc = (float*)malloc(K * sizeof(float));

    /* ---- verification slice: every user, first verify_n items ---- */
    float* vs = (float*)malloc((size_t)d.n_users * d.verify_n * sizeof(float));
    for (long u = 0; u < d.n_users; u++)
        score_par(d.users + u * NUM_USER_FEATURES, d.items, vs + u * d.verify_n, d.verify_n, T, 0, NULL, NULL);
    char name[256];
    snprintf(name, sizeof name, "cpu_%s_scores.f32", model);
    write_file(out, name, vs, (size_t)d.n_users * d.verify_n * sizeof(float));
    score_par(d.users, d.items, scores, d.verify_n, T, K, tk_idx, tk_sc);
    snprintf(name, sizeof name, "cpu_%s_topk.i32", model);
    write_file(out, name, tk_idx, K * sizeof(int));
    free(vs);

    /* ---- benchmark: user 0 against the first n items ---- */
    const float* user = d.users;
    for (int s = 0; s < ns; s++) {
        long n = sizes[s] < d.n_items ? sizes[s] : d.n_items;
        double t0;
        score_user_cpu(user, d.items, scores, (int)(n < 10000 ? n : 10000));   /* warm */
        t0 = now_ms();
        for (int i = 0; i < iters; i++) score_user_cpu(user, d.items, scores, (int)n);
        report("cpu-1thread", model, "score", n, 0, (now_ms() - t0) / iters);

        char tag[32]; snprintf(tag, sizeof tag, "cpu-%dthreads", T);
        score_par(user, d.items, scores, n, T, 0, NULL, NULL);                    /* warm */
        t0 = now_ms();
        for (int i = 0; i < iters; i++) score_par(user, d.items, scores, n, T, 0, NULL, NULL);
        report(tag, model, "score", n, 0, (now_ms() - t0) / iters);
        t0 = now_ms();
        for (int i = 0; i < iters; i++) score_par(user, d.items, scores, n, T, K, tk_idx, tk_sc);
        report(tag, model, "score+heap-topk", n, K, (now_ms() - t0) / iters);
    }
    return 0;
}
