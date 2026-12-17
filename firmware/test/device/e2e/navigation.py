"""Minimal navigation pilot; assertions use real Owner snapshots."""

from ..support.usb_test_client import DeviceTestError


def run(runner, profile):
    """Exercise the frozen vertical slice, not the full navigation matrix.

    Surface, confirmation, timeout, and wake coverage belongs to their own
    suites; keeping this path small makes its layered evidence unambiguous.
    """
    home = {'surface': 'watch_face', 'display': True, 'foregroundAppId': '', 'pageId': '',
            'canBack': False, 'backPending': False}
    initial = runner.snapshot()
    if initial['inputBusy']:
        raise DeviceTestError('device already has an occupied input sequence')
    if not initial['display']:
        runner.power('initial wake', home)
        initial = runner.snapshot()
    if initial['foregroundAppId'] or initial['surface'] != 'watch_face':
        runner.power('initial Home', home)
    else:
        runner.wait(home, after=initial['seq'])

    runner.touch('Watch Face to Launcher', {**home, 'surface': 'launcher'}, *profile['up'])
    root = {'foregroundAppId': 'espocket.app.hello', 'pageId': 'root', 'display': True,
            'canBack': False, 'backPending': False}
    detail = {**root, 'pageId': 'detail', 'canBack': True}
    runner.touch('Open Native Root', root, profile['native_tap'])
    runner.touch('Open Detail', detail, profile['detail_tap'])
    runner.touch('Detail Edge Back to Root', root, *profile['edge_back'])
    runner.power('PWR Home', home)
