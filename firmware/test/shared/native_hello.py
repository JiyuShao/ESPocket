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


HOME = {
    'surface': 'watch_face', 'display': True, 'foregroundAppId': '',
    'pageId': '', 'canBack': False, 'backPending': False,
}


def run_hello(client: InteractionClient, profile: Mapping[str, Any], *, app_id: str,
              root_tap: str, detail_tap: str, label: str) -> None:
    """Run the shared Watch Face → Launcher → App → Detail → Back → Home path."""
    initial = client.snapshot()
    if initial.get('inputBusy'):
        raise RuntimeError('device already has an occupied input sequence')
    if not initial.get('display'):
        client.power('initial wake', {'display': True})
    if initial.get('foregroundAppId') or initial.get('surface') != 'watch_face':
        client.power('initial Home', HOME)

    root = {**HOME, 'surface': 'launcher', 'foregroundAppId': app_id, 'pageId': 'root'}
    detail = {**root, 'pageId': 'detail', 'canBack': True}
    client.touch(f'Watch Face to Launcher ({label})', {**HOME, 'surface': 'launcher'}, *profile['up'])
    client.touch(f'Launcher to {label} Root', root, profile[root_tap])
    client.touch(f'{label} Root to Detail', detail, profile[detail_tap])
    client.touch(f'{label} Detail Back to Root', root, *profile['edge_back'])
    client.power(f'{label} Home', HOME)
    if app_id == 'espocket.app.hello_runtime' and (capture := getattr(client, 'capture_frame', None)):
        capture()
    client.release()


def run_native_hello(client: InteractionClient, profile: Mapping[str, Any]) -> None:
    """Run Native Hello with the shared navigation and cleanup semantics."""
    run_hello(client, profile, app_id='espocket.app.hello', root_tap='native_tap',
              detail_tap='detail_tap', label='Native Hello')


def run_runtime_hello(client: InteractionClient, profile: Mapping[str, Any]) -> None:
    """Run Runtime Hello with the same navigation and cleanup semantics."""
    run_hello(client, profile, app_id='espocket.app.hello_runtime', root_tap='runtime_tap',
              detail_tap='runtime_detail_tap', label='Runtime Hello')
