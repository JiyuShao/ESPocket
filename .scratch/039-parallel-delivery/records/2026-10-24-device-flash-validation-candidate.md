# 039/11 Production Candidate Verification — 2026-10-24

The production candidate selected for the requested deployment validation is:

- Build `build-e5a7b5ab0b914dbba43d40b9d4564058`.
- Frozen batch `batch-79bcbe84de754070b2f862fe5feeca9b`.
- Commit `27483b24767828234e7ebec9768dbbcdbce63763`.
- Candidate manifest `/private/tmp/espocket-production-first-batch-20261021-threshold/candidate/manifest.json`, SHA256 `294bffe8707ed4633e936ed082ac8b1c08bf4156e49800a9c270b4fb4a6ac9ac`.
- Verified artifact hashes: bootloader `fc3bbd019854358a7e3fd36c4ac60915e28a46c4f974bb4dba19b3e624f4db06`; app `9f7c1a28ac3ad6731c4b2f9c32c856a420ef14d74cb52695b15d1f5e27def39b`; partition table `a36fc76cb99ebb23c40b352afc9434aa8d760ee9f76ed9f6feb4a41b539e286d`; LittleFS `8be8a46486428433f72b6f6b08d074867e51d18bf25aefcc860ffb9065eb97fc`; flasher args `19cb190b10a74abbda80831991234e81f6a9a9a572cf0191209de9c25a487bec`.

The candidate is a frozen successful production build, but no deployment is claimed. The existing device lease remains a diagnostic recovery lease with placeholder `expected_image`/`final_image`; `device.py` therefore rejects ordinary acceptance or flashing. Device Lab is first collecting a real read-only backup/bootloader/partition identity report under the same recovery lease. That report is required to repair the legal acceptance transition while preserving user data; no manual lease mutation, erase, fresh filesystem, or arbitrary image is allowed.
