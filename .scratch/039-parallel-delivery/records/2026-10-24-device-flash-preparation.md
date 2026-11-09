# 039/11 Flash Preparation and Backup Gate — 2026-10-24

Device Lab independently verified the selected production candidate:

- Inventory report `.agent-runtime/device-lab/flash-preparation-039-11-20261024-01/candidate-inventory.json`, SHA256 `49291c9a592f24edbcaa42c4a3312f66cd8c89bdb2e56904f46ab519c738d19f`.
- `candidate_manifest()` matched all 140 artifacts and the immutable build `build-e5a7b5ab0b914dbba43d40b9d4564058` / `batch-79bcbe84de754070b2f862fe5feeca9b` / commit `27483b24767828234e7ebec9768dbbcdbce63763`.
- Candidate ELF `150d9b5fa8e13c4720a4db6204e9db7f9467334aed2895e5516e219e865d029a`; app `14576624` bytes, SHA256 `9f7c1a28ac3ad6731c4b2f9c32c856a420ef14d74cb52695b15d1f5e27def39b`; 14MiB factory partition leaves 103440 bytes.
- Parsed candidate partitions: factory `0x60000/0xe00000`; LittleFS `0xe60000/0x11a0000`; NVS/model and boot text require real-device read verification. Candidate LittleFS is never treated as permission to overwrite private data.

Next device action is a read-only,受管 full-flash backup under the existing recovery lease. The wrapper must use `require_managed`, verify port ownership and no write/erase, run esptool 5.3.1 `read-mac`, `flash-id/security-info`, `read-flash --no-progress 0 0x2000000 <new backup>`, then `verify-flash` against the same backup, and hash/extract partition, factory, NVS/model, and LittleFS regions. The backup becomes the real rollback identity; no deploy, erase, fresh filesystem, or release is authorized by this record.
