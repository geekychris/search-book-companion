/* Shared helpers for the cross-backend harness (C, Objective-C++ and CUDA C++).
 *
 * Every backend reads the same files written by make_data.py, writes its scores
 * for the verification slice so compare.py can check them against XGBoost, and
 * prints one machine-readable line per measurement:
 *
 *   RESULT backend=<b> model=<m> op=<op> n=<items> k=<k> ms=<ms> mitems_s=<M items/s>
 */
#ifndef HARNESS_COMMON_H
#define HARNESS_COMMON_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct {
    long n_items, n_users, verify_n, uf, itf;
    float *items, *users;
} HData;

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

static void* read_file(const char* dir, const char* name, size_t bytes) {
    char path[4096];
    snprintf(path, sizeof path, "%s/%s", dir, name);
    FILE* f = fopen(path, "rb");
    if (!f) { perror(path); exit(1); }
    void* buf = malloc(bytes);
    if (!buf || fread(buf, 1, bytes, f) != bytes) { fprintf(stderr, "short read: %s\n", path); exit(1); }
    fclose(f);
    return buf;
}

static void write_file(const char* dir, const char* name, const void* buf, size_t bytes) {
    char path[4096];
    snprintf(path, sizeof path, "%s/%s", dir, name);
    FILE* f = fopen(path, "wb");
    if (!f || fwrite(buf, 1, bytes, f) != bytes) { perror(path); exit(1); }
    fclose(f);
}

static HData load_data(const char* dir, int uf_expected, int itf_expected) {
    HData d;
    char path[4096];
    snprintf(path, sizeof path, "%s/meta.txt", dir);
    FILE* f = fopen(path, "r");
    if (!f || fscanf(f, "%ld %ld %ld %ld %ld", &d.n_items, &d.n_users, &d.verify_n, &d.uf, &d.itf) != 5) {
        fprintf(stderr, "cannot read %s (run make_data.py)\n", path); exit(1);
    }
    fclose(f);
    if (d.uf != uf_expected || d.itf != itf_expected) {
        fprintf(stderr, "data has %ld+%ld features, scorer expects %d+%d\n", d.uf, d.itf, uf_expected, itf_expected);
        exit(1);
    }
    d.items = (float*)read_file(dir, "items.f32", (size_t)d.n_items * d.itf * sizeof(float));
    d.users = (float*)read_file(dir, "users.f32", (size_t)d.n_users * d.uf * sizeof(float));
    return d;
}

/* Top-K by a size-K min-heap: O(N log K). Output sorted descending. */
static void heap_sift(float* hs, int* hi, int k, int i) {
    for (;;) {
        int l = 2 * i + 1, r = l + 1, m = i;
        if (l < k && hs[l] < hs[m]) m = l;
        if (r < k && hs[r] < hs[m]) m = r;
        if (m == i) return;
        float ts = hs[i]; hs[i] = hs[m]; hs[m] = ts;
        int ti = hi[i]; hi[i] = hi[m]; hi[m] = ti;
        i = m;
    }
}

static void heap_topk(const float* scores, long n, int k, int* out_idx, float* out_sc) {
    float* hs = (float*)malloc(k * sizeof(float));
    int* hi = (int*)malloc(k * sizeof(int));
    int sz = 0;
    for (long j = 0; j < n; j++) {
        float s = scores[j];
        if (sz < k) {
            hs[sz] = s; hi[sz] = (int)j; sz++;
            if (sz == k) for (int i = k / 2 - 1; i >= 0; i--) heap_sift(hs, hi, k, i);
        } else if (s > hs[0]) {
            hs[0] = s; hi[0] = (int)j; heap_sift(hs, hi, k, 0);
        }
    }
    if (sz < k) for (int i = sz / 2 - 1; i >= 0; i--) heap_sift(hs, hi, sz, i);
    for (int out = sz - 1; out >= 0; out--) {          /* pop min into the back */
        out_sc[out] = hs[0]; out_idx[out] = hi[0];
        hs[0] = hs[out]; hi[0] = hi[out];
        heap_sift(hs, hi, out, 0);
    }
    free(hs); free(hi);
}

static void report(const char* backend, const char* model, const char* op, long n, int k, double ms) {
    printf("RESULT backend=%s model=%s op=%s n=%ld k=%d ms=%.3f mitems_s=%.2f\n",
           backend, model, op, n, k, ms, n / ms / 1000.0);
    fflush(stdout);
}

/* Parse "100000,1000000,5000000" */
static int parse_sizes(const char* s, long* out, int max) {
    int c = 0;
    while (*s && c < max) { out[c++] = strtol(s, (char**)&s, 10); if (*s == ',') s++; }
    return c;
}

#endif
