"""Cards scenarios with explicit configuration preconditions and Owner assertions."""

import json

from ..support.usb_test_client import DeviceTestError

# Declarations only: the USB snapshot API cannot read the configured Card identities.
# Operators must bind these preconditions to separate candidate/configuration evidence.
FIXTURES = {
    'builtin-empty': {
        'mode': 'builtin-empty',
        'configuration': {'version': 1, 'left': [], 'right': []},
        'mapping': {'left': 'shell.battery', 'right': 'shell.brightness'},
    },
    'configured-samples': {
        'mode': 'configured-samples',
        'configuration': {'version': 1,
                          'left': [{'appId': 'espocket.app.hello', 'cardId': 'summary'},
                                   {'appId': 'espocket.app.hello', 'cardId': 'detail'}],
                          'right': [{'appId': 'espocket.app.hello_runtime', 'cardId': 'summary'},
                                    {'appId': 'espocket.app.hello_runtime', 'cardId': 'detail'}]},
        'mapping': {'left': 'app_card.left', 'right': 'app_card.right'},
    },
}


def _fixture(profile):
    fixture = profile.get('cards_fixture')
    if not isinstance(fixture, dict) or not isinstance(fixture.get('mode'), str):
        raise DeviceTestError('cards_fixture requires an explicit fixture mode')
    mode = fixture['mode']
    # Canonical JSON also rejects Python bool/float aliases for integer schema fields.
    if mode not in FIXTURES or json.dumps(fixture, sort_keys=True) != json.dumps(FIXTURES[mode], sort_keys=True):
        raise DeviceTestError('unknown or malformed cards_fixture configuration/mapping')
    return mode


def run(runner, profile):
    initial = runner.snapshot()
    if initial['inputBusy']:
        raise DeviceTestError('device already has an occupied input sequence')
    mode = _fixture(profile)
    limitations = (
        'Declared configuration must be verified externally; USB snapshots do not '
        'read Card identities. Synthetic input does not verify physical touch or visual output. '
        + ('Only empty-sequence Shell Battery/Brightness coverage; App Card opening, Root/Detail '
           'and Native/Runtime Card physical acceptance remain unverified.'
           if mode == 'builtin-empty' else
           'Configured Native/Runtime sample sequence required; snapshots do not distinguish '
           'summary/detail Card identity before opening their targets.')
    )
    start = len(runner.steps)
    try:
        _run(runner, profile, initial, mode)
    finally:
        # Annotate real assertions, including a failing step; never manufacture a PASS step.
        for step in runner.steps[start:]:
            step.update(fixtureMode=mode, evidenceLimitations=limitations)


def _run(runner, profile, initial, mode):
    home = {'surface': 'watch_face', 'display': True, 'foregroundAppId': '', 'pageId': '',
            'canBack': False, 'backPending': False}
    if not initial['display']:
        runner.power('initial wake', {'display': True})
        initial = runner.snapshot()
    if initial['foregroundAppId'] or initial['surface'] != 'watch_face':
        runner.power('initial Home', home)
    else:
        runner.wait(home, after=initial['seq'])
    if mode == 'builtin-empty':
        _builtin(runner, profile, home)
    else:
        _samples(runner, profile, home)


def _builtin(runner, profile, home):
    for name, surface, outward, inward in (
        ('Battery', 'shell.battery', 'right', 'left'),
        ('Brightness', 'shell.brightness', 'left', 'right'),
    ):
        card = {**home, 'surface': surface}
        runner.touch(name + ' Card', card, *profile[outward])
        runner.touch(name + ' outward boundary stays on Card', card, *profile[outward])
        runner.observe(name + ' boundary has no App or loop', card)
        runner.power(name + ' PWR Home', home)
        runner.touch(name + ' Card for pause', card, *profile[outward])
        runner.await_state(name + ' Card automatic screen off', {**card, 'display': False},
                           timeout=35, invariants={key: value for key, value in card.items() if key != 'display'})
        runner.power(name + ' Card wake restores Card', card)
        runner.touch(name + ' Card inward returns Home', home, *profile[inward])


def _samples(runner, profile, home):
    for model, app, side, outward, inward in (
        ('Native', 'espocket.app.hello', 'left', 'right', 'left'),
        ('Runtime', 'espocket.app.hello_runtime', 'right', 'left', 'right'),
    ):
        card = {**home, 'surface': 'app_card.' + side}
        root = {'foregroundAppId': app, 'pageId': 'root', 'display': True,
                'canBack': False, 'backPending': False}
        detail = {**root, 'pageId': 'detail', 'canBack': True}
        runner.touch(model + ' summary Card', card, *profile[outward])
        runner.touch(model + ' summary opens Root', root, profile['card_open_tap'])
        runner.touch(model + ' Root Edge Back stays Root', root, *profile['edge_back'])
        runner.observe(model + ' Root has no Back', root)
        runner.power(model + ' Root PWR Home', home)
        runner.touch(model + ' first Card after Home', card, *profile[outward])
        runner.touch(model + ' second Card', card, *profile[outward])
        runner.touch(model + ' sequence boundary stays on last Card', card, *profile[outward])
        runner.touch(model + ' target opens Detail', detail, profile['card_open_tap'])
        runner.touch(model + ' Detail Back to Root', root, *profile['edge_back'])
        runner.power(model + ' Detail task PWR Home', home)
        runner.touch(model + ' summary after Detail task', card, *profile[outward])
        runner.touch(model + ' reopen from Root', root, profile['card_open_tap'])
        runner.power(model + ' reopened Root PWR Home', home)
        runner.touch(model + ' summary Card for pause', card, *profile[outward])
        runner.await_state(model + ' Card automatic screen off', {**card, 'display': False},
                         timeout=35, invariants={key: value for key, value in card.items() if key != 'display'})
        runner.power(model + ' Card wake restores Card', card)
        runner.touch(model + ' Card inward returns Home', home, *profile[inward])
