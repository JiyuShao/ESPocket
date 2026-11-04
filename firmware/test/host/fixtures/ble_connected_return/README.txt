Diagnostic fixture, not a complete Product/physical acceptance result.

The complete production BoardEndpoint and hash-verified patched MouseProfile
translation units execute. The adapter delegates to MouseProfile and controls
only BLE transport/store. CONNECT and SUBSCRIBE enter the real GAP state machine;
ready/session are never assigned by the test. The encrypted/bonded connection
descriptor is the explicit Host hardware boundary, not proof of a real peer.

The existing transport fake omits a synchronous callback in ESP-IDF 6.0.1:
components/bt/host/nimble/nimble/nimble/host/src/ble_gattc.c:5296-5358
ble_gatts_notify_custom calls ble_gap_notify_tx_event before returning, including
its error path. ble_gap.c:9601-9617 calls the connection GAP callback synchronously.
The maintained HAL backend forwards that event to MouseProfile::gap. This fixture
models that boundary without replacing any Profile or Endpoint implementation.

Old-transport control omits the callback and completes clear_buttons/stop.
The faithful synchronous-callback mode blocks inside clear_buttons on the
unmodified baseline: Profile release owns its non-recursive mutex, notification
dispatch reenters gap, and gap takes the same mutex before ignoring NOTIFY_TX.
The external three-second process limit kills and waits for the blocked child.

This is a causal Host component red, not the full System Home/WatchFace/Launcher
business chain and not proof that the historical physical failure has this sole
cause. Preserve that original failure. The separately admitted HAL patch 016
filters unconsumed events before locking; the same original release/stop
assertions now complete. The expanded fixture also sends a held-button report
before clearing it, with synchronous callbacks enabled throughout. Profile
regressions retain security/subscription/disconnect, failed notifications, stale
sessions and late events after end. Complete Product/physical acceptance is still
separate from this Host component result.
