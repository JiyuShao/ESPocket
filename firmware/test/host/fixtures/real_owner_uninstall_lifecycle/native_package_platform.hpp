#pragma once
// Native package-crypto compilation seam, restricted to the complete package.cpp.
// Load its actual public/private dependency headers with the same native ABI as
// the accepted owner closure, then select the source's real mbedTLS digest path.
// No Owner/crypto method, type or algorithm is replaced. No ESP header stub.
#ifdef ESP_PLATFORM
#error "Package host seam requires native dependency headers"
#endif
#define BROOKESIA_LOG_DISABLE_DEBUG_TRACE 1
#include "brookesia/system_core/app/package.hpp"
#include "brookesia/system_core/package.hpp"
#include <cstdio>
#include <memory>
#include <new>
#include "mbedtls/md.h"
#include <algorithm>
#include <array>
#include <cctype>
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <limits>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include <vector>
#include "boost/json.hpp"
#include "zlib.h"
#include "brookesia/system_core/macro_configs.h"
#include "brookesia/service_helper/system/storage.hpp"
#include "private/app/service_requirement.hpp"
#include "private/utils.hpp"
#include "private/filesystem.hpp"
#include "private/app/package_validation.hpp"
#define ESP_PLATFORM 1
