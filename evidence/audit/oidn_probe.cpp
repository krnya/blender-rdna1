#include <OpenImageDenoise/oidn.h>
#include <cstdio>

int main() {
  printf("=== OIDN PROBE ===\n");
  printf("OIDN_VERSION: %d.%d.%d\n", OIDN_VERSION_MAJOR, OIDN_VERSION_MINOR, OIDN_VERSION_PATCH);
  int count = oidnGetNumPhysicalDevices();
  printf("oidnGetNumPhysicalDevices(): %d\n", count);
  for (int i = 0; i < count; ++i) {
    int type = oidnGetPhysicalDeviceInt(i, "type");
    const char *name = oidnGetPhysicalDeviceString(i, "name");
    printf("  Device %d: type=%d name=%s\n", i, type, name ? name : "(null)");
  }
  bool hip_sup = oidnIsHIPDeviceSupported(0);
  printf("oidnIsHIPDeviceSupported(0): %s\n", hip_sup ? "true" : "false");

  OIDNDevice dev = oidnNewDevice(OIDN_DEVICE_TYPE_HIP);
  if (!dev) {
    printf("oidnNewDevice(OIDN_DEVICE_TYPE_HIP): returned NULL\n");
    const char *msg = nullptr;
    OIDNError err = oidnGetDeviceError(nullptr, &msg);
    printf("  error=%d msg=%s\n", (int)err, msg ? msg : "(null)");
  } else {
    oidnCommitDevice(dev);
    const char *msg = nullptr;
    OIDNError err = oidnGetDeviceError(dev, &msg);
    printf("oidnNewDevice(OIDN_DEVICE_TYPE_HIP) commit: err=%d msg=%s\n", (int)err, msg ? msg : "(ok)");
    oidnReleaseDevice(dev);
  }
  return 0;
}
