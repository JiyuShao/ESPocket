# Same-object Product lifecycle prerequisite

This fixture is a source prerequisite for 019/02. Its presence, test discovery or
Python syntax validation does **not** mean the lifecycle passed. Compile and run
it only under an admitted complete Product build allowance. It intentionally does
not trigger an SDK copy or build during ordinary unittest discovery.

The CMake entry reuses `real_product_assembly_failure` and its complete production
translation units, generated resources and named host hardware boundaries. Only
the executable's `lifecycle.cpp` changes. The existing package lifecycle fixture's
native_package_platform.hpp selects the complete package.cpp's real mbedTLS
digest after loading the unchanged native dependency ABI. No algorithm or
Product/Core/Shell lifecycle hook is replaced. A hidden Native probe uses real
install/start/stop and timer APIs.

One stack-allocated `espocket::System` performs three stop/start cycles followed
by three deinit/init cycles, without subprocesses between cycles. Each cycle
starts the real Native and Runtime Hello packages plus the background probe,
opens a keyboard and two system dialogs, and retains actual Shell callback and
navigation queue objects. Old input IDs, Running Instance APIs, Shell owner
revocation and navigation ingress are checked before and after restart, and
again after the next Apps start. Request IDs must remain distinct across cycles.
The input queue uses its actual ingress but consumption can race stop; the
keyboard/dialog assertions provide the deterministic pending-request coverage.

Resource samples include one System address, registry size, host task/queue/
semaphore counts, font acquisition/release and background start/stop counts.
Final service shutdown joins host tasks and requires the hardware counters to
reach zero. These are host boundary counts, not target heap measurements.

## Separate build and run

Use independently verified/frozen prepared inputs and a writable crypto overlay
as documented by the existing Product assembly driver. Do not point this entry
at another active attempt's mutable build directory. `PRODUCT_ROOT` contains the
candidate firmware; `INPUT_ROOT` contains the exact prepared managed components;
`CRYPTO_ROOT` contains verified host crypto. A fresh build requires the complete
Product resource budget, not the 512MiB/256MiB source-audit allowance.

```sh
cmake --debug-trycompile -S "$REPO/firmware/test/host/fixtures/real_same_object_lifecycle" \
  -B "$ATTEMPT/build" -G Ninja -DPRODUCT_ROOT="$PRODUCT" \
  -DINPUT_ROOT="$INPUTS" -DCRYPTO_ROOT="$CRYPTO" \
  -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS_DEBUG='-O0 -g0' \
  -DCMAKE_C_FLAGS_DEBUG='-O0 -g0' -DCMAKE_C_FLAGS="-I$CRYPTO_OVERLAY" \
  -DCMAKE_JOB_POOL_COMPILE=console -DCMAKE_JOB_POOL_LINK=console \
  '-DCMAKE_TRY_COMPILE_PLATFORM_VARIABLES=CMAKE_JOB_POOL_COMPILE;CMAKE_JOB_POOL_LINK'
cmake --build "$ATTEMPT/build" --target native_proof -j1
python3 "$REPO/firmware/test/host/fixtures/real_same_object_lifecycle/stage_case.py" \
  "$PRODUCT" "$INPUTS" "$ATTEMPT/case"
```

Before running, save an immutable JSON receipt containing `binary`, `case`,
`binary_sha256`, `fixture_sha256`, `source_commit`, `production_translation_units`
and `frozen_input_inventory`. Review the compile commands to ensure exactly this
entry and complete real production TUs were built. The opt-in driver checks the
binary and fixture digests; the supplied source/build provenance still requires
independent review. Use a new staged case for every attempt: it is writable
Product storage, not a shared golden fixture.

```sh
ESPOCKET_SAME_OBJECT_RUN_RECEIPT="$ATTEMPT/run-receipt.json" \
ESPOCKET_SAME_OBJECT_EVIDENCE_ROOT="$ATTEMPT" \
python3 -m unittest discover -s "$REPO/firmware/test/host" \
  -p test_real_same_object_lifecycle.py -v
```

The same-object stager delegates package staging to the original Product helper
and stages System's circular/startup.json through the unchanged production Shell
CMake helper. Its receipt preserves source/helper hashes and includes both apps
and system resource bytes. An apps-only case cannot initialize the current
Product startup overlay.

The driver records an immutable attempt, supervises inherited-group execution,
limits process-tree RSS to 512MiB, runtime to 120 seconds and log size to 16MiB,
and waits/cleans its child. Build resource admission is separate. Inspect failures
before repair; never silently retry a critical startup failure in place.

The fixture does not prove arbitrary in-flight GUI/callback interleavings,
physical scheduling/LCD/input, target heap stability, full firmware compilation,
independent review or ticket closure. The old Runtime isolation evidence remains
separate. Real device three-cycle evidence and physical acceptance remain open.
