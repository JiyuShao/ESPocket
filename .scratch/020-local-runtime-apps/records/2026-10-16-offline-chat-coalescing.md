# 2026-10-16 — Chat transcript coalescing (offline)

## Change

`ai_chatbot` now batches contiguous `UserSpeakingTextGot` and
`AgentSpeakingTextGot` events into one 32 ms `SystemTimer` flush. The flush
creates missing transcript views and applies the normal binding refresh once;
the existing 50 ms scroll timer remains responsible for the final scroll.
Pending transcript work is cancelled during history clear and App stop, so a
late timer cannot update a new Running Instance.

## Verification

- `firmware/runtime_apps/ai_chatbot/test/test_history_update_coalescing.py`
  executes the production lifecycle module and verifies two contiguous events
  leave the GUI untouched until one timer callback, then create both message
  views. A later event schedules a new flush.
- Existing playback/capture, owned audio queue, active-close, startup and
  navigation tests remain the required host regression set.

This reduces GUI work during fast transcript bursts; it does not prove audio
continuity, acoustic echo rejection, Wi-Fi packet delivery, or touch latency.
Those remain real-device acceptance conditions for issue 020/03.
