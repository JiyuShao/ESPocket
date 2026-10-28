# 2026-10-24 Production candidate configuration blocker

The isolated production candidate built from the fixed release baseline and resource/PSRAM patch produced:

- workspace: `/private/tmp/espocket-039-11-production-candidate`
- manifest SHA-256: `a23e9249ee79bf80e4696d1c5c8654c12351f2990352c86779a22f4bb769e496`
- input fingerprint: `12537e42790260cf62eba544f2843149937acdd39e8df3aece1d307d3f023287`
- `espocket.bin` SHA-256: `4d6218b6f4954b5e36548de9f98bb9cd601434ec9089b96a4f8edc71e4f85c13`

The build completed, but the final effective configuration has both
`CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_STACK_IN_EXT` and
`CONFIG_BROOKESIA_UTILS_THREAD_CONFIG_STACK_IN_EXT` disabled. The staged input and
`sdkconfig.defaults` requested these symbols, while `idf.py reconfigure` resolved
them to `n`; therefore this candidate is rejected and must not be sent to the device.
The Kconfig symbols default to `y if SPIRAM`, so the next repair must establish why
ESP-IDF's effective Kconfig input is clearing them, then rebuild in a fresh workspace
and independently verify `firmware/sdkconfig`, `candidate/configuration/sdkconfig`,
and `build/config/sdkconfig.json` before any device handoff.
