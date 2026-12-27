#include <hip/hip_runtime.h>

extern "C" __global__ void ext_fma_saxpy(const float *x, float *y, int n, int iters, float a, float b) {
  int i = blockIdx.x * blockDim.x + threadIdx.x;
  if (i >= n) return;
  float vx = x[i];
  float vy = y[i];
  for (int k = 0; k < iters; ++k) {
    vy = fmaf(a, vx, vy) + b;
    vx = fmaf(0.999999f, vx, 0.000001f);
  }
  y[i] = vy;
}
