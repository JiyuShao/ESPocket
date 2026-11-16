# Security monitor provenance baseline

The Tech Lead selected the current verified workspace files as authoritative inputs. Those inputs were captured into immutable commits `5b1c5cd`, `ee600d5`, `3418806`, and `87b45cf`; the final immutable binding is `87b45cfdf82fa695623dcfe11d7009887533607f` in this clone. `provenance-manifest.json` lists only committed source/test files and excludes generated `__pycache__` artifacts.

The manifest records the captured workspace HEAD and source hashes for traceability, while `source_provenance` points to the committed files used by the re-review. No dirty workspace path is used as an immutable source reference.

This source provenance does not authorize serial, device, flash, erase, release, or reconnect operations.
