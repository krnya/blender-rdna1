#define __HIP_PLATFORM_AMD__
#include <hip/hip_runtime_api.h>
#include <vulkan/vulkan.h>

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <unistd.h>
#include <vector>

static void vk_check(VkResult r, const char *expr, int line) {
  if (r != VK_SUCCESS) {
    fprintf(stderr, "VK ERROR %d at line %d: %s\n", (int)r, line, expr);
    std::exit(1);
  }
}
#define VK_CHECK(x) vk_check((x), #x, __LINE__)

static void hip_check(hipError_t r, const char *expr, int line) {
  if (r != hipSuccess) {
    fprintf(stderr, "HIP ERROR %d (%s) at line %d: %s\n",
            (int)r, hipGetErrorName(r), line, expr);
    std::exit(2);
  }
}
#define HIP_CHECK(x) hip_check((x), #x, __LINE__)

static uint32_t find_mem_type(const VkPhysicalDeviceMemoryProperties &mp,
                              uint32_t type_bits,
                              VkMemoryPropertyFlags req) {
  for (uint32_t i = 0; i < mp.memoryTypeCount; ++i) {
    if ((type_bits & (1u << i)) && ((mp.memoryTypes[i].propertyFlags & req) == req)) {
      return i;
    }
  }
  fprintf(stderr, "No matching Vulkan memory type found (bits=0x%x req=0x%x)\n", type_bits, req);
  std::exit(3);
}

int main() {
  printf("=== VULKAN RADV OPAQUE_FD -> ROCM HIP EXTERNAL MEMORY PROBE ===\n");

  VkApplicationInfo app{};
  app.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO;
  app.pApplicationName = "vk_hip_interop_probe";
  app.apiVersion = VK_API_VERSION_1_2;

  VkInstanceCreateInfo ici{};
  ici.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
  ici.pApplicationInfo = &app;

  VkInstance inst = VK_NULL_HANDLE;
  VK_CHECK(vkCreateInstance(&ici, nullptr, &inst));

  uint32_t phys_count = 0;
  VK_CHECK(vkEnumeratePhysicalDevices(inst, &phys_count, nullptr));
  std::vector<VkPhysicalDevice> phys_list(phys_count);
  VK_CHECK(vkEnumeratePhysicalDevices(inst, &phys_count, phys_list.data()));

  VkPhysicalDevice phys = VK_NULL_HANDLE;
  VkPhysicalDevicePCIBusInfoPropertiesEXT pci_props{};
  pci_props.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PCI_BUS_INFO_PROPERTIES_EXT;
  VkPhysicalDeviceIDProperties id_props{};
  id_props.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES;
  id_props.pNext = &pci_props;

  for (VkPhysicalDevice pd : phys_list) {
    VkPhysicalDeviceProperties2 p2{};
    p2.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2;
    p2.pNext = &id_props;
    vkGetPhysicalDeviceProperties2(pd, &p2);
    if (p2.properties.vendorID == 0x1002 && p2.properties.deviceID == 0x731f) {
      phys = pd;
      printf("Selected Vulkan device: %s (vendor=0x%04x device=0x%04x)\n",
             p2.properties.deviceName, p2.properties.vendorID, p2.properties.deviceID);
      printf("Vulkan PCI: %04x:%02x:%02x.%u\n",
             pci_props.pciDomain, pci_props.pciBus, pci_props.pciDevice, pci_props.pciFunction);
      printf("Vulkan deviceUUID: ");
      for (uint8_t b : id_props.deviceUUID) printf("%02x", b);
      printf("\n");
      break;
    }
  }
  if (phys == VK_NULL_HANDLE) {
    fprintf(stderr, "RX 5700 XT Vulkan device (1002:731f) not found\n");
    return 4;
  }

  uint32_t qf_count = 0;
  vkGetPhysicalDeviceQueueFamilyProperties(phys, &qf_count, nullptr);
  std::vector<VkQueueFamilyProperties> qfs(qf_count);
  vkGetPhysicalDeviceQueueFamilyProperties(phys, &qf_count, qfs.data());
  uint32_t qf_idx = UINT32_MAX;
  for (uint32_t i = 0; i < qf_count; ++i) {
    if (qfs[i].queueFlags & (VK_QUEUE_GRAPHICS_BIT | VK_QUEUE_TRANSFER_BIT)) {
      qf_idx = i;
      break;
    }
  }
  if (qf_idx == UINT32_MAX) {
    fprintf(stderr, "No graphics/transfer queue family found\n");
    return 5;
  }

  // Check required device extensions
  uint32_t ext_count = 0;
  VK_CHECK(vkEnumerateDeviceExtensionProperties(phys, nullptr, &ext_count, nullptr));
  std::vector<VkExtensionProperties> exts(ext_count);
  VK_CHECK(vkEnumerateDeviceExtensionProperties(phys, nullptr, &ext_count, exts.data()));
  bool has_ext_mem_fd = false, has_pci_bus = false;
  for (const auto &e : exts) {
    if (strcmp(e.extensionName, VK_KHR_EXTERNAL_MEMORY_FD_EXTENSION_NAME) == 0) has_ext_mem_fd = true;
    if (strcmp(e.extensionName, VK_EXT_PCI_BUS_INFO_EXTENSION_NAME) == 0) has_pci_bus = true;
  }
  printf("Extensions: VK_KHR_external_memory_fd=%d VK_EXT_pci_bus_info=%d\n", has_ext_mem_fd, has_pci_bus);
  if (!has_ext_mem_fd) {
    fprintf(stderr, "Missing VK_KHR_external_memory_fd\n");
    return 6;
  }

  const char *dev_exts[] = {
      VK_KHR_EXTERNAL_MEMORY_FD_EXTENSION_NAME,
      VK_EXT_PCI_BUS_INFO_EXTENSION_NAME,
  };
  float qprio = 1.0f;
  VkDeviceQueueCreateInfo qci{};
  qci.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO;
  qci.queueFamilyIndex = qf_idx;
  qci.queueCount = 1;
  qci.pQueuePriorities = &qprio;

  VkDeviceCreateInfo dci{};
  dci.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO;
  dci.queueCreateInfoCount = 1;
  dci.pQueueCreateInfos = &qci;
  dci.enabledExtensionCount = has_pci_bus ? 2 : 1;
  dci.ppEnabledExtensionNames = dev_exts;

  VkDevice dev = VK_NULL_HANDLE;
  VK_CHECK(vkCreateDevice(phys, &dci, nullptr, &dev));
  VkQueue queue = VK_NULL_HANDLE;
  vkGetDeviceQueue(dev, qf_idx, 0, &queue);

  auto pfnGetMemoryFdKHR =
      reinterpret_cast<PFN_vkGetMemoryFdKHR>(vkGetDeviceProcAddr(dev, "vkGetMemoryFdKHR"));
  if (!pfnGetMemoryFdKHR) {
    fprintf(stderr, "vkGetMemoryFdKHR not resolved\n");
    return 7;
  }

  const VkDeviceSize buf_size = 4096 * 4; // 16 KiB
  VkExternalMemoryBufferCreateInfo ext_buf_ci{};
  ext_buf_ci.sType = VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_BUFFER_CREATE_INFO;
  ext_buf_ci.handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD_BIT;

  VkBufferCreateInfo bci{};
  bci.sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO;
  bci.pNext = &ext_buf_ci;
  bci.size = buf_size;
  bci.usage = VK_BUFFER_USAGE_TRANSFER_SRC_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
  bci.sharingMode = VK_SHARING_MODE_EXCLUSIVE;

  VkBuffer vk_buf = VK_NULL_HANDLE;
  VK_CHECK(vkCreateBuffer(dev, &bci, nullptr, &vk_buf));

  VkMemoryRequirements mem_req{};
  vkGetBufferMemoryRequirements(dev, vk_buf, &mem_req);
  VkPhysicalDeviceMemoryProperties mp{};
  vkGetPhysicalDeviceMemoryProperties(phys, &mp);

  VkMemoryDedicatedAllocateInfo ded{};
  ded.sType = VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO;
  ded.buffer = vk_buf;

  VkExportMemoryAllocateInfo exp_ai{};
  exp_ai.sType = VK_STRUCTURE_TYPE_EXPORT_MEMORY_ALLOCATE_INFO;
  exp_ai.pNext = &ded;
  exp_ai.handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD_BIT;

  VkMemoryAllocateInfo mai{};
  mai.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO;
  mai.pNext = &exp_ai;
  mai.allocationSize = mem_req.size;
  mai.memoryTypeIndex = find_mem_type(mp, mem_req.memoryTypeBits, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);

  VkDeviceMemory vk_mem = VK_NULL_HANDLE;
  VK_CHECK(vkAllocateMemory(dev, &mai, nullptr, &vk_mem));
  VK_CHECK(vkBindBufferMemory(dev, vk_buf, vk_mem, 0));
  printf("Allocated exportable Vulkan buffer: req_size=%llu bytes, mem_type=%u\n",
         (unsigned long long)mem_req.size, mai.memoryTypeIndex);

  VkMemoryGetFdInfoKHR fd_info{};
  fd_info.sType = VK_STRUCTURE_TYPE_MEMORY_GET_FD_INFO_KHR;
  fd_info.memory = vk_mem;
  fd_info.handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_OPAQUE_FD_BIT;
  int fd = -1;
  VK_CHECK(pfnGetMemoryFdKHR(dev, &fd_info, &fd));
  printf("Exported OPAQUE_FD=%d\n", fd);

  // HIP side: match device by PCI domain:bus:device
  HIP_CHECK(hipInit(0));
  int hip_count = 0;
  HIP_CHECK(hipGetDeviceCount(&hip_count));
  int matched_hip = -1;
  for (int i = 0; i < hip_count; ++i) {
    int dom = 0, bus = 0, d = 0;
    HIP_CHECK(hipDeviceGetAttribute(&dom, hipDeviceAttributePciDomainID, i));
    HIP_CHECK(hipDeviceGetAttribute(&bus, hipDeviceAttributePciBusId, i));
    HIP_CHECK(hipDeviceGetAttribute(&d, hipDeviceAttributePciDeviceId, i));
    hipUUID hu{};
    HIP_CHECK(hipDeviceGetUuid(&hu, i));
    printf("HIP device %d PCI: %04x:%02x:%02x UUID: ", i, dom, bus, d);
    for (uint8_t b : hu.bytes) printf("%02x", b);
    printf("\n");
    if ((uint32_t)dom == pci_props.pciDomain && (uint32_t)bus == pci_props.pciBus &&
        (uint32_t)d == pci_props.pciDevice) {
      matched_hip = i;
    }
  }
  if (matched_hip < 0) {
    fprintf(stderr, "No HIP device matched Vulkan PCI %04x:%02x:%02x\n",
            pci_props.pciDomain, pci_props.pciBus, pci_props.pciDevice);
    close(fd);
    return 8;
  }
  printf("Matched HIP device %d by PCI BDF!\n", matched_hip);
  HIP_CHECK(hipSetDevice(matched_hip));

  hipExternalMemoryHandleDesc emhd{};
  emhd.type = hipExternalMemoryHandleTypeOpaqueFd;
  emhd.handle.fd = fd;
  emhd.size = mem_req.size;

  hipExternalMemory_t ext_mem = nullptr;
  hipError_t import_rc = hipImportExternalMemory(&ext_mem, &emhd);
  printf("hipImportExternalMemory: %d (%s) %s\n",
         (int)import_rc, hipGetErrorName(import_rc), hipGetErrorString(import_rc));
  if (import_rc != hipSuccess) {
    close(fd);
    return 9;
  }

  hipExternalMemoryBufferDesc embd{};
  embd.offset = 0;
  embd.size = buf_size;
  void *hip_ptr = nullptr;
  hipError_t map_rc = hipExternalMemoryGetMappedBuffer(&hip_ptr, ext_mem, &embd);
  printf("hipExternalMemoryGetMappedBuffer: %d (%s) ptr=%p\n",
         (int)map_rc, hipGetErrorName(map_rc), hip_ptr);
  if (map_rc != hipSuccess) {
    hipDestroyExternalMemory(ext_mem);
    return 10;
  }

  // Write known pattern from HIP
  const uint32_t pattern = 0x11223344u;
  HIP_CHECK(hipMemsetD32(reinterpret_cast<hipDeviceptr_t>(hip_ptr), pattern, buf_size / 4));
  HIP_CHECK(hipDeviceSynchronize());
  printf("HIP wrote pattern 0x%08x to imported Vulkan buffer.\n", pattern);

  // Copy Vulkan buffer to host-visible staging buffer
  VkBufferCreateInfo sbci{};
  sbci.sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO;
  sbci.size = buf_size;
  sbci.usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT;
  sbci.sharingMode = VK_SHARING_MODE_EXCLUSIVE;
  VkBuffer staging_buf = VK_NULL_HANDLE;
  VK_CHECK(vkCreateBuffer(dev, &sbci, nullptr, &staging_buf));

  VkMemoryRequirements sreq{};
  vkGetBufferMemoryRequirements(dev, staging_buf, &sreq);
  VkMemoryAllocateInfo smai{};
  smai.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO;
  smai.allocationSize = sreq.size;
  smai.memoryTypeIndex = find_mem_type(
      mp, sreq.memoryTypeBits, VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
  VkDeviceMemory staging_mem = VK_NULL_HANDLE;
  VK_CHECK(vkAllocateMemory(dev, &smai, nullptr, &staging_mem));
  VK_CHECK(vkBindBufferMemory(dev, staging_buf, staging_mem, 0));

  VkCommandPoolCreateInfo cpci{};
  cpci.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO;
  cpci.queueFamilyIndex = qf_idx;
  VkCommandPool pool = VK_NULL_HANDLE;
  VK_CHECK(vkCreateCommandPool(dev, &cpci, nullptr, &pool));

  VkCommandBufferAllocateInfo cbai{};
  cbai.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO;
  cbai.commandPool = pool;
  cbai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;
  cbai.commandBufferCount = 1;
  VkCommandBuffer cmd = VK_NULL_HANDLE;
  VK_CHECK(vkAllocateCommandBuffers(dev, &cbai, &cmd));

  VkCommandBufferBeginInfo bi{};
  bi.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO;
  VK_CHECK(vkBeginCommandBuffer(cmd, &bi));
  VkBufferCopy region{0, 0, buf_size};
  vkCmdCopyBuffer(cmd, vk_buf, staging_buf, 1, &region);
  VK_CHECK(vkEndCommandBuffer(cmd));

  VkFenceCreateInfo fci{};
  fci.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO;
  VkFence fence = VK_NULL_HANDLE;
  VK_CHECK(vkCreateFence(dev, &fci, nullptr, &fence));

  VkSubmitInfo si{};
  si.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO;
  si.commandBufferCount = 1;
  si.pCommandBuffers = &cmd;
  VK_CHECK(vkQueueSubmit(queue, 1, &si, fence));
  VK_CHECK(vkWaitForFences(dev, 1, &fence, VK_TRUE, UINT64_MAX));

  uint32_t *mapped = nullptr;
  VK_CHECK(vkMapMemory(dev, staging_mem, 0, buf_size, 0, reinterpret_cast<void **>(&mapped)));
  int mismatches = 0;
  for (size_t i = 0; i < buf_size / 4; ++i) {
    if (mapped[i] != pattern) {
      if (mismatches < 4) {
        fprintf(stderr, "MISMATCH[%zu]: got 0x%08x expected 0x%08x\n", i, mapped[i], pattern);
      }
      ++mismatches;
    }
  }
  printf("Readback sample[0]=0x%08x sample[last]=0x%08x mismatches=%d/%zu\n",
         mapped[0], mapped[buf_size / 4 - 1], mismatches, (size_t)(buf_size / 4));
  vkUnmapMemory(dev, staging_mem);

  HIP_CHECK(hipFree(hip_ptr));
  HIP_CHECK(hipDestroyExternalMemory(ext_mem));
  vkDestroyFence(dev, fence, nullptr);
  vkDestroyCommandPool(dev, pool, nullptr);
  vkDestroyBuffer(dev, staging_buf, nullptr);
  vkFreeMemory(dev, staging_mem, nullptr);
  vkDestroyBuffer(dev, vk_buf, nullptr);
  vkFreeMemory(dev, vk_mem, nullptr);
  vkDestroyDevice(dev, nullptr);
  vkDestroyInstance(inst, nullptr);

  if (mismatches != 0) {
    fprintf(stderr, "PROBE FAILED: data mismatch\n");
    return 11;
  }
  printf("PROBE PASSED: Zero-copy RADV OPAQUE_FD -> ROCm HIP import & write verified on RX 5700 XT!\n");
  return 0;
}
