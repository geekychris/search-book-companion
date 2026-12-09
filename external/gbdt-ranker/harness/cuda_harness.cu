/* CUDA backend: NVIDIA GPU. Build:
 *   nvcc -O2 -I GEN -I harness cuda_harness.cu -o cuda_harness
 * (add -arch=sm_XX for your GPU; see README). */
#include "scoring_split_core.cuh"
#include "gpu_harness.inc"

int main(int argc, char** argv) {
    int dev_count = 0;
    if (cudaGetDeviceCount(&dev_count) != cudaSuccess || dev_count == 0) {
        fprintf(stderr, "cuda: no CUDA device visible (cudaGetDeviceCount=%d)\n", dev_count);
        return 1;
    }
    cudaDeviceProp p; cudaGetDeviceProperties(&p, 0);
    printf("INFO backend=cuda device=\"%s\" sm=%d.%d sms=%d mem_gb=%.1f\n",
           p.name, p.major, p.minor, p.multiProcessorCount, p.totalGlobalMem / 1073741824.0);
    return run_gpu(argc, argv, "cuda");
}
