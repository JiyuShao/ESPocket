# 2026-10-16 — Files policy seam (offline)

`FileAccessPolicy` lives in `espocket_system` because Core/Storage owns the
volume and package trust boundary. It does not browse or mutate files itself.
The future official Files adapter must call it when enumerating a path and
again immediately before rename/delete. Storage remains responsible for the
operation, commit result, cancellation semantics and flash worker.

The policy is fail-closed for absolute volume containment, protected package
and private roots, protected ancestors, source-descendant rename targets and
symbolic-link components. Browse may read protected paths so the UI can show
an explicit unavailable/masked result; mutation is denied. No package install,
preview, media playback, or Assistant capability is exposed.

The official Files 0.8.2 component is not in the locked dependency graph, so
the adapter and visual navigation remain pending. This seam prevents a future
integration from creating a raw filesystem owner in the Shell.
