/* Metal backend: Apple Silicon GPU. Build:
 *   clang++ -O2 -std=c++17 -fobjc-arc -I GEN -I harness metal_harness.mm \
 *           -framework Metal -framework Foundation -o metal_harness
 * The shader source is embedded in the generated header and compiled at run
 * time with newLibraryWithSource, so Xcode's offline Metal toolchain
 * (xcrun metal) is not needed. */
#include "scoring_split_metal_core.h"
#include "gpu_harness.inc"

int main(int argc, char** argv) {
    @autoreleasepool { return run_gpu(argc, argv, "metal"); }
}
