# 041/05 esp-boost JSON include closure

- Captured at: 2026-11-08T07:09:20.693332+00:00
- Source root: `/Users/jiyu/Code/personal/@projects/ESPocket/firmware/managed_components/espressif__esp-boost/src`
- Closure manifest: `/private/tmp/espboost-closure.json` (sha256 `56f3d9acbbc69109e228f1c70c975fda38317ce31ecfacd83b6d2d19b3710d6e`)
- Files: 375 exact transitive `#include` dependencies rooted at `boost/json.hpp` and `boost/json/src.hpp`
- Every source file matched recorded SHA-256 and byte count before integration.
- Scope is limited to the required `src/boost` include closure; no component-wide files were copied.
- This restores the 041/05 test input only; it is not a product or device acceptance result.

2026-11-08 correction: this record proves the include subset's source bytes, but
does not make `managed_components/` versioned source. Commit `5e47cdf` tracked
those 375 generated dependency files contrary to the repository layout contract.
The [independent raw-input audit and tracking repair](2026-11-08-boost-generated-layout-repair.md)
preserves the complete locked component as ignored local input and removes only
the subset's Git tracking. Weather source and acceptance conditions are unchanged.
