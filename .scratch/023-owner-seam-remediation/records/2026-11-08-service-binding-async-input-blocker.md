# 023/04 Host successor — service-binding async input blocker (2026-11-08)

## Scope and source closure

This is the bounded successor for `host-successor-023-service-binding-frontier-20261108`,
owner `codex-01a153ef`, coordinator generation `2`, ticket
`TECH-LEAD-023-SNAPSHOT-20261108-37`. The source snapshot was read from the
main checkout at `/Users/jiyu/Code/personal/@projects/ESPocket` and was not
modified. The source checkout was at `6937a6a0e452ebcf8685fa837d734b305897b52a`.

| input | SHA-256 |
| --- | --- |
| `espressif__brookesia_system_core/src/runtime/host_bridge.cpp` | `306b97356f892685d03ead386176e6b527e2613ef0663735a78abb8038ef6034` |
| `espressif__brookesia_system_core/src/private/runtime/host_bridge.hpp` | `4551def9ada93d88c6d242a11af92ea76092e06618f864b909acdd4296e97174` |
| `espressif__brookesia_service_manager/src/service/base.cpp` | `9e251b94df4b172d9452f36f8233cd2caa70bc03ab47ded807dea1ccbcd0685e` |
| `espressif__brookesia_service_manager/src/service/manager.cpp` | `d09936f1cc810ec570a932bfa035ff0f037c15e44fb0fcce3ed2bc8822933928` |
| `espressif__brookesia_system_core/host_test/main.cpp` | `c3b541cecbdebd1d1d648f5948b9707d35e29e7215d18825e469980e99fbf45a` |

The two Core hashes also match the locked 0.8.4 manifest entries. No device,
serial, cloud CI, or generated dependency was changed in the successor worktree.

## Exact blocker

The current public seam cannot express the requested owner boundary:

1. `SystemHostBridge::Impl::start_service` calls `manager.bind(service_name)`
   synchronously and returns a handle only after recursive dependency binding,
   `Starting`/`Stopping` waits, and `ServiceBase::start()` complete.
2. `ServiceManager::bind` has no callback, future, operation token, or
   cancellation input. `ServiceBinding` is a completed RAII value; it cannot
   represent a pending bind or release a completion that arrives after the App
   Owner has been stopped.
3. `release_app_resources` only indexes completed bindings in `services_` by
   handle. There is no pending-bind registry keyed by App instance/epoch, so
   cancellation and late-completion release cannot be tested or implemented at
   the Host Bridge boundary without adding a new Service Owner API.
4. The available Core host fixture (`host_test/main.cpp`) exercises only the
   synchronous `start_service`/`stop_service` path. Its service starts are
   immediate; it has no delayed bind gate, cancellation hook, late completion
   injector, or reference-count assertion. The repository Host tests do not
   provide an equivalent fixture.

Consequently, a purported “minimal implementation” here would have to invent
an async ServiceManager contract and a new test seam. That would violate the
ticket requirement to use the current public API and would not prove pending
bind cancellation, late completion release, or reference-count cleanup.

## Required successor input

Resume implementation only after the upstream/managed Service Owner publishes
an async bind operation with explicit cancellation and completion ownership (or
an approved adapter seam), and the Core Host fixture can deterministically:

- hold a bind in `pending` while stopping the App;
- deliver its completion after cancellation and assert the binding is released;
- assert dependency and service reference counts return to their pre-bind values;
- complete a non-cancelled bind and expose its handle to the existing stop path.

Until those inputs exist, no code change can satisfy the 023/04 acceptance
without making up API or weakening the owner contract.
