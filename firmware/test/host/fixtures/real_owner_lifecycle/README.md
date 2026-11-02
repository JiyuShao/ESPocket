# Real Owner lifecycle fixture

This fixture compiles complete, unchanged patched production translation units.
Core owns entry/hook sequencing, Running Instance identity, stop cleanup and GUI
retention. Runtime/HostBridge/FunctionBridge, QuickJS-ng, GUI Runtime/datastore and
native scheduler task groups are real. The private bootstrap uses the compiler's
`-fno-access-control` only for the test harness; it does not add an SDK test API or
copy lifecycle method bodies.

The bootstrap inserts a test AppRecord and wires the real owners directly. It
intentionally does not exercise package installation/admission or System::init.
The narrow host file provider handles FSStat/FSRead/FSReadText only inside the
attempt directory. `mock_backend.hpp` is the shipped GUIInterface test MockBackend;
its observations represent the hardware boundary, not replacement GUI owners.

Run `python3 scripts/firmware/prepare_host_dependencies.py`, then
`python3 -B -m unittest -v firmware.test.host.test_real_owner_lifecycle` from the
repository root. Checks verify the pinned component checksums and current patch
manifests, then create independent prepared copies. Existing locked Host crypto
sources supply the full Core's native crypto link closure. No temporary absolute
path is a test input, and the test performs no network or dependency installation.

The regression covers both preload_dom policies, actual entry/on_start/on_stop,
normal/throwing stop cleanup, old/new JS Promise completion, instance/activity
epoch revocation and an old GUI action queued while the SystemApp strand is held
across a reentrant public stop/reopen. A failing assertion remains a failure;
product repairs need their own scope. Native output cannot establish LVGL/ESP,
physical inputs, response-time acceptance, package security or a product candidate.
