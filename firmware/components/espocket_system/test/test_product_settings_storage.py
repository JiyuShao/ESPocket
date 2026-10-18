"""Production settings writes/restoration must respect the NVS name contract."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / 'firmware/components/espocket_system/src'


class ProductSettingsStorageTest(unittest.TestCase):
    def test_writes_restore_and_failed_writes_keep_live_state(self):
        settings = (SOURCE / 'system_settings.cpp').read_text()
        startup = (SOURCE / 'system.cpp').read_text()
        shared = SOURCE / 'product_settings_storage.hpp'
        constants = 'using namespace product_settings_storage;'
        normalize = settings[settings.index('uint32_t clamp_timeout('):settings.index('std::string phase_name(')]
        write_timeout = settings[settings.index('std::expected<void, std::string> System::set_screen_timeout_seconds('):settings.index('std::string System::read_device_name(')]
        write_name = settings[settings.index('std::expected<void, std::string> System::set_device_name('):settings.index('std::expected<void, std::string> System::reset_product_settings(')]
        restore = startup[startup.index('    if (auto timeout = esp_brookesia::service::helper::Storage::get_key_value<uint32_t>('):startup.index('    init_cards();')]
        harness = r'''
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <expected>
#include <map>
#include <mutex>
#include <string>
#include <variant>
struct Storage {
    static inline bool fail = false;
    static inline std::map<std::string, std::variant<uint32_t, std::string>> saved;
    template<class T> static std::expected<void, std::string> save_key_value(
        const std::string &ns, const std::string &key, const T &value, unsigned) {
        // Locked NVS backend accepts at most 15 bytes, excluding the terminator.
        if (ns.empty() || key.empty() || ns.size() > 15 || key.size() > 15)
            return std::unexpected("ESP_ERR_NVS_KEY_TOO_LONG");
        if (fail) return std::unexpected("injected persistence failure");
        saved[ns + "|" + key] = value;
        return {};
    }
    template<class T> static std::expected<T, std::string> get_key_value(
        const std::string &ns, const std::string &key, unsigned) {
        auto it = saved.find(ns + "|" + key);
        if (it == saved.end()) return std::unexpected("not found");
        return std::get<T>(it->second);
    }
};
namespace esp_brookesia::service::helper { using Storage = ::Storage; }
namespace espocket {
struct System {
    std::atomic<uint32_t> screen_timeout_seconds_{30};
    std::mutex product_settings_mutex_;
    std::string device_name_;
    std::expected<void, std::string> set_screen_timeout_seconds(uint32_t);
    std::expected<void, std::string> set_device_name(std::string);
    void restore();
};
'''
        harness = '#include \"' + str(shared) + '\"\n' + harness
        harness += constants + '\n' + normalize + '\n' + write_timeout + '\n' + write_name
        # The startup reader uses the same normalization as the setter.
        harness += '\nuint32_t normalize_screen_timeout(uint32_t s) { return clamp_timeout(s); }\nvoid System::restore() {\n' + restore + '\n}\n}\n'
        harness += r'''
int main() {
    espocket::System live;
    assert(live.set_screen_timeout_seconds(61));
    assert(live.screen_timeout_seconds_ == 60);
    assert(live.set_device_name("Desk"));
    espocket::System restarted;
    restarted.restore();
    assert(restarted.screen_timeout_seconds_ == 60);
    assert(restarted.device_name_ == "Desk");
    Storage::fail = true;
    assert(!live.set_screen_timeout_seconds(120));
    assert(!live.set_device_name("Unsaved"));
    assert(live.screen_timeout_seconds_ == 60);
    assert(live.device_name_ == "Desk");
    Storage::fail = false;
    espocket::System after_failure;
    after_failure.restore();
    assert(after_failure.screen_timeout_seconds_ == 60);
    assert(after_failure.device_name_ == "Desk");
}
'''
        with tempfile.TemporaryDirectory(prefix='espocket-product-storage-') as directory:
            source, binary = Path(directory) / 'test.cpp', Path(directory) / 'test'
            source.write_text(harness)
            subprocess.run([os.environ.get('CXX', 'clang++'), '-std=c++23', str(source), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True)


if __name__ == '__main__':
    unittest.main()
