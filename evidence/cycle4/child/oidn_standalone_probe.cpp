#include <OpenImageDenoise/oidn.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>
struct Result {
  std::vector<float> out;
  double sec;
};
static void err(void *, OIDNError e, const char *m) {
  if (e != OIDN_ERROR_NONE) {
    std::fprintf(stderr, "OIDN error %d: %s\n", (int)e, m ? m : "");
    std::exit(4);
  }
}
Result run(OIDNDeviceType type, const std::vector<float> &c,
           const std::vector<float> &a, const std::vector<float> &n, size_t W,
           size_t H) {
  OIDNDevice d = oidnNewDevice(type);
  oidnSetDeviceErrorFunction(d, err, nullptr);
  oidnCommitDevice(d);
  const size_t bytes = c.size() * sizeof(float);
  OIDNBuffer cb = oidnNewBuffer(d, bytes), ab = oidnNewBuffer(d, bytes),
             nb = oidnNewBuffer(d, bytes), ob = oidnNewBuffer(d, bytes);
  oidnWriteBuffer(cb, 0, bytes, c.data());
  oidnWriteBuffer(ab, 0, bytes, a.data());
  oidnWriteBuffer(nb, 0, bytes, n.data());
  OIDNFilter f = oidnNewFilter(d, "RT");
  oidnSetFilterImage(f, "color", cb, OIDN_FORMAT_FLOAT3, W, H, 0, 0, 0);
  oidnSetFilterImage(f, "albedo", ab, OIDN_FORMAT_FLOAT3, W, H, 0, 0, 0);
  oidnSetFilterImage(f, "normal", nb, OIDN_FORMAT_FLOAT3, W, H, 0, 0, 0);
  oidnSetFilterImage(f, "output", ob, OIDN_FORMAT_FLOAT3, W, H, 0, 0, 0);
  oidnSetFilterBool(f, "hdr", true);
  oidnSetFilterBool(f, "cleanAux", false);
  oidnCommitFilter(f);
  auto start = std::chrono::steady_clock::now();
  oidnExecuteFilter(f);
  oidnSyncDevice(d);
  double t =
      std::chrono::duration<double>(std::chrono::steady_clock::now() - start)
          .count();
  const char *msg = nullptr;
  OIDNError e = oidnGetDeviceError(d, &msg);
  if (e != OIDN_ERROR_NONE)
    std::fprintf(stderr, "device error %d: %s\n", (int)e, msg ? msg : "");
  Result r;
  r.out.resize(c.size());
  oidnReadBuffer(ob, 0, bytes, r.out.data());
  r.sec = t;
  oidnReleaseFilter(f);
  oidnReleaseBuffer(cb);
  oidnReleaseBuffer(ab);
  oidnReleaseBuffer(nb);
  oidnReleaseBuffer(ob);
  oidnReleaseDevice(d);
  return r;
}
int main() {
  const size_t W = 512, H = 512, N = W * H * 3;
  std::vector<float> c(N), a(N), n(N);
  uint32_t s = 0x12345678;
  for (size_t i = 0; i < N; i++) {
    s = 1664525u * s + 1013904223u;
    float u = (s & 0xffffff) / 16777216.0f;
    c[i] = 0.05f + u * 4.0f;
    a[i] = 0.25f + u * 0.7f;
    n[i] = (i % 3 == 2) ? 1.0f : (u - 0.5f) * 0.1f;
  }
  bool hs = oidnIsHIPDeviceSupported(0);
  std::printf("oidnIsHIPDeviceSupported(0): %s\n", hs ? "true" : "false");
  if (!hs)
    return 2;
  auto cpu = run(OIDN_DEVICE_TYPE_CPU, c, a, n, W, H);
  auto hip = run(OIDN_DEVICE_TYPE_HIP, c, a, n, W, H);
  double mse = 0;
  size_t bad = 0;
  for (size_t i = 0; i < N; i++) {
    double x = hip.out[i], y = cpu.out[i];
    if (!std::isfinite(x) || !std::isfinite(y))
      bad++;
    double d = x - y;
    mse += d * d;
  }
  mse /= N;
  double psnr = 10 * std::log10(1.0 / mse);
  float mn = *std::min_element(hip.out.begin(), hip.out.end()),
        mx = *std::max_element(hip.out.begin(), hip.out.end());
  std::printf("cpu_seconds=%.6f hip_seconds=%.6f psnr_db=%.3f nonfinite=%zu "
              "hip_min=%.6g hip_max=%.6g\n",
              cpu.sec, hip.sec, psnr, bad, mn, mx);
  return (bad == 0 && psnr > 40 && mx > mn && mx > 0) ? 0 : 3;
}
