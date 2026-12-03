"""Native Hello scenario expressed only through the shared interaction client.

Supervisors provide the client; this module owns no transport or product state.
"""
from __future__ import annotations

from typing import Any, Mapping, Protocol


class InteractionClient(Protocol):
    """Minimal seam implemented by Host and Device supervisors."""

    def snapshot(self) -> Mapping[str, Any]: ...
    def touch(self, name: str, expected: Mapping[str, Any], start: Any, end: Any = None) -> Any: ...
    def power(self, name: str, expected: Mapping[str, Any], *, quiet_window: float = 0) -> Any: ...
    def release(self) -> Any: ...
    def stop(self) -> Any: ...


HOME = {
    'surface': 'watch_face', 'display': True, 'foregroundAppId': '',
    'pageId': '', 'canBack': False, 'backPending': False,
}


def run_native_hello(client: InteractionClient, profile: Mapping[str, Any]) -> None:
    """Run Watch Face → Launcher → Native Hello → Detail → Back → Home → release → stop."""
    initial = client.snapshot()
    if initial.get('inputBusy'):
        raise RuntimeError('device already has an occupied input sequence')
    if not initial.get('display'):
        client.power('initial wake', {'display': True})
    if initial.get('foregroundAppId') or initial.get('surface') != 'watch_face':
        client.power('initial Home', HOME)

    root = {**HOME, 'foregroundAppId': 'espocket.app.hello', 'pageId': 'root'}
    detail = {**root, 'pageId': 'detail', 'canBack': True}
    client.touch('Watch Face to Launcher', {**HOME, 'surface': 'launcher'}, *profile['up'])
    client.touch('Launcher to Native Hello Root', root, profile['native_tap'])
    client.touch('Native Hello Root to Detail', detail, profile['detail_tap'])
    client.touch('Native Hello Detail Back to Root', root, *profile['edge_back'])
    client.power('Native Hello Home', HOME)
    client.release()
    client.stop()
