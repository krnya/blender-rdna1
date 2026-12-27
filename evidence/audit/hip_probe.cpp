#include <hip/hip_runtime.h>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <thread>
#include <vector>

static int read_int_file(const char *path) {
  std::ifstream f(path);
  int v = -1;
  if (f) f >> v;
  return v;
}

static long long read_ll_file(const char *path) {
  std::ifstream f(path);
  long long v = -1;
  if (f) f >> v;
  return v;
}

__global__ void fma_saxpy_kernel(const float *x, float *y, int n, int iters, float a, float b) {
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

static void check_hip(hipError_t err, const char *expr, int line) {
  if (err != hipSuccess) {
    fprintf(stderr, "HIP ERROR at line %d (%s): %d (%s) - %s\n",
            line, expr, (int)err, hipGetErrorName(err), hipGetErrorString(err));
    std::exit(1);
  }
}

#define HIP_CHECK(expr) check_hip((expr), #expr, __LINE__)

int main(int argc, char **argv) {
  const char *fatbin_path = (argc > 1) ? argv[1] : nullptr;
  const char *busy_path = "/sys/class/drm/card1/device/gpu_busy_percent";
  const char *vram_path = "/sys/class/drm/card1/device/mem_info_vram_used";

  printf("=== HIP STANDALONE PROBE (native, no overrides) ===\n");
  printf("Env HSA_OVERRIDE_GFX_VERSION=%s\n", getenv("HSA_OVERRIDE_GFX_VERSION") ? getenv("HSA_OVERRIDE_GFX_VERSION") : "(unset)");
  printf("Env ROCR_VISIBLE_DEVICES=%s\n", getenv("ROCR_VISIBLE_DEVICES") ? getenv("ROCR_VISIBLE_DEVICES") : "(unset)");
  printf("Env HIP_VISIBLE_DEVICES=%s\n", getenv("HIP_VISIBLE_DEVICES") ? getenv("HIP_VISIBLE_DEVICES") : "(unset)");

  hipError_t init_res = hipInit(0);
  printf("hipInit(0): %d (%s) %s\n", (int)init_res, hipGetErrorName(init_res), hipGetErrorString(init_res));
  if (init_res != hipSuccess) return 2;

  int driver_ver = 0, runtime_ver = 0, dev_count = 0;
  HIP_CHECK(hipDriverGetVersion(&driver_ver));
  HIP_CHECK(hipRuntimeGetVersion(&runtime_ver));
  HIP_CHECK(hipGetDeviceCount(&dev_count));
  printf("hipDriverGetVersion: %d\n", driver_ver);
  printf("hipRuntimeGetVersion: %d\n", runtime_ver);
  printf("hipGetDeviceCount: %d\n", dev_count);
  if (dev_count <= 0) {
    fprintf(stderr, "No HIP devices detected!\n");
    return 3;
  }

  for (int i = 0; i < dev_count; ++i) {
    hipDeviceProp_t prop{};
    HIP_CHECK(hipGetDeviceProperties(&prop, i));
    int timeout = 0, pci_dom = 0, pci_bus = 0, pci_dev = 0;
    hipDeviceGetAttribute(&timeout, hipDeviceAttributeKernelExecTimeout, i);
    hipDeviceGetAttribute(&pci_dom, hipDeviceAttributePciDomainID, i);
    hipDeviceGetAttribute(&pci_bus, hipDeviceAttributePciBusId, i);
    hipDeviceGetAttribute(&pci_dev, hipDeviceAttributePciDeviceId, i);
    printf("\n--- Device %d ---\n", i);
    printf("name: %s\n", prop.name);
    printf("gcnArchName: %s\n", prop.gcnArchName);
    printf("major.minor: %d.%d\n", prop.major, prop.minor);
    printf("totalGlobalMem: %zu bytes (%.2f MiB)\n", prop.totalGlobalMem, prop.totalGlobalMem / (1024.0 * 1024.0));
    printf("multiProcessorCount: %d\n", prop.multiProcessorCount);
    printf("warpSize: %d\n", prop.warpSize);
    printf("maxThreadsPerBlock: %d\n", prop.maxThreadsPerBlock);
    printf("PCI: %04x:%02x:%02x\n", pci_dom, pci_bus, pci_dev);
    printf("kernelExecTimeoutEnabled: %d\n", timeout);
    printf("canMapHostMemory: %d\n", prop.canMapHostMemory);
    printf("integrated: %d\n", prop.integrated);
    printf("concurrentKernels: %d\n", prop.concurrentKernels);
  }

  HIP_CHECK(hipSetDevice(0));
  const int n = 16 * 1024 * 1024; // 64 MiB per array
  const int iters = 512;
  const float a = 1.0001f, b = 0.00025f;
  const size_t bytes = (size_t)n * sizeof(float);

  long long vram_before = read_ll_file(vram_path);
  printf("\n=== Direct HIP kernel test (n=%d, %.1f MiB x2, iters=%d) ===\n", n, bytes / (1024.0 * 1024.0), iters);
  printf("VRAM before hipMalloc: %lld bytes\n", vram_before);

  std::vector<float> hx(n), hy(n), h_out(n);
  for (int i = 0; i < n; ++i) {
    hx[i] = 0.5f + (i % 1024) * 0.001f;
    hy[i] = -0.25f + (i % 512) * 0.002f;
  }

  float *dx = nullptr, *dy = nullptr;
  HIP_CHECK(hipMalloc(&dx, bytes));
  HIP_CHECK(hipMalloc(&dy, bytes));
  long long vram_alloc = read_ll_file(vram_path);
  printf("VRAM after hipMalloc: %lld bytes (delta %+.2f MiB)\n", vram_alloc, (vram_alloc - vram_before) / (1024.0 * 1024.0));

  HIP_CHECK(hipMemcpy(dx, hx.data(), bytes, hipMemcpyHostToDevice));
  HIP_CHECK(hipMemcpy(dy, hy.data(), bytes, hipMemcpyHostToDevice));

  int block = 256;
  int grid = (n + block - 1) / block;
  int peak_busy = -1;
  bool done = false;
  std::thread sampler([&]() {
    while (!done) {
      int bval = read_int_file(busy_path);
      if (bval > peak_busy) peak_busy = bval;
      std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
  });

  auto t0 = std::chrono::steady_clock::now();
  hipLaunchKernelGGL(fma_saxpy_kernel, dim3(grid), dim3(block), 0, 0, dx, dy, n, iters, a, b);
  HIP_CHECK(hipGetLastError());
  HIP_CHECK(hipDeviceSynchronize());
  auto t1 = std::chrono::steady_clock::now();
  done = true;
  sampler.join();

  double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
  HIP_CHECK(hipMemcpy(h_out.data(), dy, bytes, hipMemcpyDeviceToHost));

  double max_err = 0.0;
  for (int i = 0; i < n; i += 4096) {
    float vx = hx[i];
    float vy = hy[i];
    for (int k = 0; k < iters; ++k) {
      vy = std::fmaf(a, vx, vy) + b;
      vx = std::fmaf(0.999999f, vx, 0.000001f);
    }
    double err = std::fabs((double)h_out[i] - (double)vy);
    if (err > max_err) max_err = err;
  }
  printf("Direct kernel elapsed: %.3f ms, peak gpu_busy_percent: %d%%, max_err(sampled): %.3e\n", ms, peak_busy, max_err);
  if (std::isnan(max_err) || max_err > 1e-2) {
    fprintf(stderr, "Direct kernel numerical verification FAILED!\n");
    return 4;
  }

  if (fatbin_path && fatbin_path[0]) {
    printf("\n=== Fatbin hipModuleLoad test (%s) ===\n", fatbin_path);
    hipModule_t mod = nullptr;
    hipError_t mres = hipModuleLoad(&mod, fatbin_path);
    printf("hipModuleLoad: %d (%s) %s\n", (int)mres, hipGetErrorName(mres), hipGetErrorString(mres));
    if (mres != hipSuccess) return 5;

    hipFunction_t fn = nullptr;
    hipError_t fres = hipModuleGetFunction(&fn, mod, "ext_fma_saxpy");
    printf("hipModuleGetFunction(ext_fma_saxpy): %d (%s) %s\n", (int)fres, hipGetErrorName(fres), hipGetErrorString(fres));
    if (fres != hipSuccess) return 6;

    HIP_CHECK(hipMemcpy(dy, hy.data(), bytes, hipMemcpyHostToDevice));
    int n_arg = n, iters_arg = iters;
    float a_arg = a, b_arg = b;
    void *args[] = {&dx, &dy, &n_arg, &iters_arg, &a_arg, &b_arg};

    peak_busy = -1;
    done = false;
    std::thread sampler2([&]() {
      while (!done) {
        int bval = read_int_file(busy_path);
        if (bval > peak_busy) peak_busy = bval;
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
      }
    });

    t0 = std::chrono::steady_clock::now();
    hipError_t lres = hipModuleLaunchKernel(fn, grid, 1, 1, block, 1, 1, 0, nullptr, args, nullptr);
    printf("hipModuleLaunchKernel: %d (%s) %s\n", (int)lres, hipGetErrorName(lres), hipGetErrorString(lres));
    if (lres != hipSuccess) {
      done = true;
      sampler2.join();
      return 7;
    }
    HIP_CHECK(hipDeviceSynchronize());
    t1 = std::chrono::steady_clock::now();
    done = true;
    sampler2.join();

    ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
    HIP_CHECK(hipMemcpy(h_out.data(), dy, bytes, hipMemcpyDeviceToHost));

    double max_err2 = 0.0;
    for (int i = 0; i < n; i += 4096) {
      float vx = hx[i];
      float vy = hy[i];
      for (int k = 0; k < iters; ++k) {
        vy = std::fmaf(a, vx, vy) + b;
        vx = std::fmaf(0.999999f, vx, 0.000001f);
      }
      double err = std::fabs((double)h_out[i] - (double)vy);
      if (err > max_err2) max_err2 = err;
    }
    printf("Fatbin kernel elapsed: %.3f ms, peak gpu_busy_percent: %d%%, max_err(sampled): %.3e\n", ms, peak_busy, max_err2);
    HIP_CHECK(hipModuleUnload(mod));
    if (std::isnan(max_err2) || max_err2 > 1e-2) {
      fprintf(stderr, "Fatbin kernel numerical verification FAILED!\n");
      return 8;
    }
  }

  HIP_CHECK(hipFree(dx));
  HIP_CHECK(hipFree(dy));
  printf("\nALL HIP PROBE CHECKS PASSED.\n");
  return 0;
}
