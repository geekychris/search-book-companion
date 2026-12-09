/* GPU backend body of the cross-backend harness, shared by Metal and CUDA.
 *
 * The generated Metal (scoring_split_metal_core.h) and CUDA
 * (scoring_split_core.cuh) libraries expose the same host API:
 *   scoring_context_create(max_items)    allocate device buffers once
 *   load_items(ctx, items, n)            upload the catalogue; it stays resident
 *   score_user(ctx, user, scores)        per request: 20-byte user vector in,
 *                                        one GPU thread per item, all N scores out
 *   score_user_topk(ctx, user, k, i, s)  fused kernel: each 256-thread block keeps a
 *                                        top-K in shared memory, the host merges
 *                                        grid_size x K candidates
 * This file is included by metal_harness.mm and cuda_harness.cu after the
 * generated header, so it is compiled as Objective-C++ or CUDA C++.
 *
 * Usage: <bin> DATADIR OUTDIR MODEL SIZES ITERS K
 */
#include "common.h"

static int run_gpu(int argc, char** argv, const char* backend) {
    if (argc < 7) { fprintf(stderr, "usage: %s DATADIR OUTDIR MODEL SIZES ITERS K\n", argv[0]); return 2; }
    const char *dir = argv[1], *out = argv[2], *model = argv[3];
    long sizes[16]; int ns = parse_sizes(argv[4], sizes, 16);
    int iters = atoi(argv[5]), K = atoi(argv[6]);
    HData d = load_data(dir, NUM_USER_FEATURES, NUM_ITEM_FEATURES);

    double t0 = now_ms();
    ScoringContext* ctx = scoring_context_create((int)d.n_items);
    if (!ctx) { fprintf(stderr, "%s: no device / context creation failed\n", backend); return 1; }
    printf("INFO backend=%s context_create_ms=%.0f (includes runtime shader compile on Metal)\n", backend, now_ms() - t0);

    float* scores = (float*)malloc((size_t)d.n_items * sizeof(float));
    int* tk_idx = (int*)malloc(K * sizeof(int));
    float* tk_sc = (float*)malloc(K * sizeof(float));

    /* ---- verification slice ---- */
    if (load_items(ctx, d.items, (int)d.verify_n) != 0) return 1;
    float* vs = (float*)malloc((size_t)d.n_users * d.verify_n * sizeof(float));
    for (long u = 0; u < d.n_users; u++)
        if (score_user(ctx, d.users + u * NUM_USER_FEATURES, vs + u * d.verify_n) != 0) return 1;
    char name[256];
    snprintf(name, sizeof name, "%s_%s_scores.f32", backend, model);
    write_file(out, name, vs, (size_t)d.n_users * d.verify_n * sizeof(float));
    if (score_user_topk(ctx, d.users, K, tk_idx, tk_sc) != 0) return 1;
    snprintf(name, sizeof name, "%s_%s_topk.i32", backend, model);
    write_file(out, name, tk_idx, K * sizeof(int));
    free(vs);

    /* ---- benchmark: user 0 against the first n resident items ---- */
    const float* user = d.users;
    for (int s = 0; s < ns; s++) {
        long n = sizes[s] < d.n_items ? sizes[s] : d.n_items;
        t0 = now_ms();
        if (load_items(ctx, d.items, (int)n) != 0) return 1;
        report(backend, model, "load-items", n, 0, now_ms() - t0);
        for (int w = 0; w < 3; w++) { score_user(ctx, user, scores); score_user_topk(ctx, user, K, tk_idx, tk_sc); }

        t0 = now_ms();
        for (int i = 0; i < iters; i++) score_user(ctx, user, scores);
        report(backend, model, "score", n, 0, (now_ms() - t0) / iters);

        t0 = now_ms();
        for (int i = 0; i < iters; i++) score_user_topk(ctx, user, K, tk_idx, tk_sc);
        report(backend, model, "fused-device-topk", n, K, (now_ms() - t0) / iters);

        t0 = now_ms();
        for (int i = 0; i < iters; i++) { score_user(ctx, user, scores); heap_topk(scores, n, K, tk_idx, tk_sc); }
        report(backend, model, "score+host-heap-topk", n, K, (now_ms() - t0) / iters);
    }
    scoring_context_destroy(ctx);
    return 0;
}
