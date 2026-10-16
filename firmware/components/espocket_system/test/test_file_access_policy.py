"""Exercise the Files boundary before an operation reaches Storage."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / "firmware/components/espocket_system/src/file_access_policy.cpp"


class FileAccessPolicyTest(unittest.TestCase):
    def test_volume_containment_protected_subtrees_and_symlinks(self):
        harness = r'''
#include <cassert>
#include <filesystem>
#include <string>
#include <vector>
#include "espocket/file_access_policy.hpp"
using espocket::FileAccessPolicy;
namespace fs = std::filesystem;
int main(int argc, char **argv) {
    assert(argc == 2);
    const fs::path root = fs::path(argv[1]);
    assert(!FileAccessPolicy::create(fs::path("relative"), {}));
    assert(!FileAccessPolicy::create(root, {root.parent_path()}));
    fs::create_directories(root / "public/docs");
    fs::create_directories(root / "packages/app");
    fs::create_directories(root / "private/user");
    std::ofstream(root / "public/docs/note.txt") << "ok";
    auto policy = FileAccessPolicy::create(root, {root / "packages", root / "private"});
    assert(policy);
    assert(policy->validate_browse(root / "public/docs"));
    assert(policy->validate_browse(root / "packages/app"));
    assert(!policy->validate_browse(root / "../outside"));
    assert(!policy->validate_browse(root / "public/../.."));
    assert(!policy->validate_browse("public/docs"));
    assert(policy->validate_remove(root / "public/docs/note.txt"));
    assert(!policy->validate_remove(root));
    assert(!policy->validate_remove(root / "packages/app"));
    assert(!policy->validate_remove(root / "packages"));
    assert(policy->validate_rename(root / "public/docs/note.txt", root / "public/docs/renamed.txt"));
    assert(!policy->validate_rename(root / "public/docs/note.txt", root / "packages/new.txt"));
    assert(!policy->validate_rename(root / "public/docs", root / "public/docs/archive"));
    std::error_code error;
    fs::create_directory_symlink(root / "public", root / "link", error);
    if (!error) assert(!policy->validate_browse(root / "link/docs"));
}
'''
        with tempfile.TemporaryDirectory(prefix="espocket-file-policy-") as directory:
            source = Path(directory) / "test.cpp"
            binary = Path(directory) / "test"
            source.write_text("#include <fstream>\n" + harness)
            subprocess.run([
                os.environ.get("CXX", "clang++"), "-std=c++23", "-Wall", "-Wextra", "-Werror",
                "-I", str(ROOT / "firmware/components/espocket_system/include"),
                str(SOURCE), str(source), "-o", str(binary),
            ], check=True)
            subprocess.run([str(binary), str(Path(directory) / "volume")], check=True)


if __name__ == "__main__":
    unittest.main()
