"""Scenario/mapping regressions only: controlled protocol observations, no device."""
import copy
import hashlib
import io
import json
from pathlib import Path
import unittest

from firmware.test.device.e2e import cards
from firmware.test.device.support.device_test_runner import DeviceTestRunner
from firmware.test.device.support.usb_test_client import CAPABILITIES, DeviceTestError
from firmware.test.host.test_device_test_runner import Clock, Transport, snapshot

PROFILE = Path(__file__).resolve().parents[1] / 'device/profiles/circular-466.json'


# Frozen pre-repair trace, including every expected state and input timing.
# Original cards.py SHA256: 5f358609dfc64b931830f6998339e63a88bb44f73ecf200c9ca20efc04f0870e.
LEGACY_TRACE = [{'method': 'initial wait',
  'expected': {'surface': 'watch_face',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'after': 1},
 {'method': 'stimulate',
  'name': 'Native summary Card',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.left',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 130, 'y': 180, 'elapsedMs': 0, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 160, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Native summary opens Root',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'points': [{'x': 233, 'y': 290, 'elapsedMs': 0, 'pressed': True},
             {'x': 233, 'y': 290, 'elapsedMs': 80, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Native Root Edge Back stays Root',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'points': [{'x': 10, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 210, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 210, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'observe',
  'name': 'Native Root has no Back',
  'expected': {'foregroundAppId': 'espocket.app.hello',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'duration': 0.5},
 {'method': 'stimulate',
  'name': 'Native Root PWR Home',
  'op': 'stimulus.powerShort',
  'expected': {'surface': 'watch_face',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'quiet_window': 0},
 {'method': 'stimulate',
  'name': 'Native first Card after Home',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.left',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 130, 'y': 180, 'elapsedMs': 0, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 160, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Native second Card',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.left',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 130, 'y': 180, 'elapsedMs': 0, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 160, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Native sequence boundary stays on last Card',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.left',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 130, 'y': 180, 'elapsedMs': 0, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 160, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Native target opens Detail',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello',
               'pageId': 'detail',
               'display': True,
               'canBack': True,
               'backPending': False},
  'points': [{'x': 233, 'y': 290, 'elapsedMs': 0, 'pressed': True},
             {'x': 233, 'y': 290, 'elapsedMs': 80, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Native Detail Back to Root',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'points': [{'x': 10, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 210, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 210, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Native Detail task PWR Home',
  'op': 'stimulus.powerShort',
  'expected': {'surface': 'watch_face',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'quiet_window': 0},
 {'method': 'stimulate',
  'name': 'Native summary after Detail task',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.left',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 130, 'y': 180, 'elapsedMs': 0, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 160, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Native reopen from Root',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'points': [{'x': 233, 'y': 290, 'elapsedMs': 0, 'pressed': True},
             {'x': 233, 'y': 290, 'elapsedMs': 80, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Native reopened Root PWR Home',
  'op': 'stimulus.powerShort',
  'expected': {'surface': 'watch_face',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'quiet_window': 0},
 {'method': 'stimulate',
  'name': 'Native summary Card for pause',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.left',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 130, 'y': 180, 'elapsedMs': 0, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 160, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'await_state',
  'name': 'Native Card automatic screen off',
  'expected': {'surface': 'app_card.left',
               'display': False,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'timeout': 35,
  'invariants': {'surface': 'app_card.left',
                 'foregroundAppId': '',
                 'pageId': '',
                 'canBack': False,
                 'backPending': False}},
 {'method': 'stimulate',
  'name': 'Native Card wake restores Card',
  'op': 'stimulus.powerShort',
  'expected': {'surface': 'app_card.left',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'quiet_window': 0},
 {'method': 'stimulate',
  'name': 'Native Card inward returns Home',
  'op': 'stimulus.touch',
  'expected': {'surface': 'watch_face',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 350, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime summary Card',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.right',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 350, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime summary opens Root',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello_runtime',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'points': [{'x': 233, 'y': 290, 'elapsedMs': 0, 'pressed': True},
             {'x': 233, 'y': 290, 'elapsedMs': 80, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime Root Edge Back stays Root',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello_runtime',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'points': [{'x': 10, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 210, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 210, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'observe',
  'name': 'Runtime Root has no Back',
  'expected': {'foregroundAppId': 'espocket.app.hello_runtime',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'duration': 0.5},
 {'method': 'stimulate',
  'name': 'Runtime Root PWR Home',
  'op': 'stimulus.powerShort',
  'expected': {'surface': 'watch_face',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'quiet_window': 0},
 {'method': 'stimulate',
  'name': 'Runtime first Card after Home',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.right',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 350, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime second Card',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.right',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 350, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime sequence boundary stays on last Card',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.right',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 350, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime target opens Detail',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello_runtime',
               'pageId': 'detail',
               'display': True,
               'canBack': True,
               'backPending': False},
  'points': [{'x': 233, 'y': 290, 'elapsedMs': 0, 'pressed': True},
             {'x': 233, 'y': 290, 'elapsedMs': 80, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime Detail Back to Root',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello_runtime',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'points': [{'x': 10, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 210, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 210, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime Detail task PWR Home',
  'op': 'stimulus.powerShort',
  'expected': {'surface': 'watch_face',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'quiet_window': 0},
 {'method': 'stimulate',
  'name': 'Runtime summary after Detail task',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.right',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 350, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime reopen from Root',
  'op': 'stimulus.touch',
  'expected': {'foregroundAppId': 'espocket.app.hello_runtime',
               'pageId': 'root',
               'display': True,
               'canBack': False,
               'backPending': False},
  'points': [{'x': 233, 'y': 290, 'elapsedMs': 0, 'pressed': True},
             {'x': 233, 'y': 290, 'elapsedMs': 80, 'pressed': False}]},
 {'method': 'stimulate',
  'name': 'Runtime reopened Root PWR Home',
  'op': 'stimulus.powerShort',
  'expected': {'surface': 'watch_face',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'quiet_window': 0},
 {'method': 'stimulate',
  'name': 'Runtime summary Card for pause',
  'op': 'stimulus.touch',
  'expected': {'surface': 'app_card.right',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 350, 'y': 233, 'elapsedMs': 0, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 160, 'pressed': True},
             {'x': 130, 'y': 233, 'elapsedMs': 240, 'pressed': False}]},
 {'method': 'await_state',
  'name': 'Runtime Card automatic screen off',
  'expected': {'surface': 'app_card.right',
               'display': False,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'timeout': 35,
  'invariants': {'surface': 'app_card.right',
                 'foregroundAppId': '',
                 'pageId': '',
                 'canBack': False,
                 'backPending': False}},
 {'method': 'stimulate',
  'name': 'Runtime Card wake restores Card',
  'op': 'stimulus.powerShort',
  'expected': {'surface': 'app_card.right',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'quiet_window': 0},
 {'method': 'stimulate',
  'name': 'Runtime Card inward returns Home',
  'op': 'stimulus.touch',
  'expected': {'surface': 'watch_face',
               'display': True,
               'foregroundAppId': '',
               'pageId': '',
               'canBack': False,
               'backPending': False},
  'points': [{'x': 130, 'y': 180, 'elapsedMs': 0, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 160, 'pressed': True},
             {'x': 350, 'y': 180, 'elapsedMs': 240, 'pressed': False}]}]
BASELINE_COORDINATES_SHA256 = '8a6bd4b5239b88018e475e9bd984b9b9f7dad1f85ef68a3b07d32e9ceb330c13'

class TraceRunner(DeviceTestRunner):
    """Capture public calls, using the real runner's touch/power/points adapters."""
    def __init__(self, initial=None):
        self.steps = []
        self.trace = []
        self.initial = initial or snapshot(1)

    def snapshot(self):
        return self.initial

    def wait(self, expected, *, after):
        self.trace.append({'method': 'initial wait', 'expected': expected, 'after': after})

    def stimulate(self, name, op, expected, **parameters):
        entry = {'method': 'stimulate', 'name': name, 'op': op, 'expected': expected, **parameters}
        self.trace.append(entry)
        self.steps.append({'name': name})

    def observe(self, name, expected, duration=0.5):
        self.trace.append({'method': 'observe', 'name': name, 'expected': expected, 'duration': duration})
        self.steps.append({'name': name})

    def await_state(self, name, expected, *, timeout, invariants):
        self.trace.append({'method': 'await_state', 'name': name, 'expected': expected,
                           'timeout': timeout, 'invariants': invariants})
        self.steps.append({'name': name})


class Owner:
    """Independent empty-sequence Shell model or fixed historical sample responses."""
    def __init__(self, clock, scripted=None, initial=None, fail=False):
        self.clock = clock
        self.state = initial or snapshot(0)
        self.sequence = 0
        self.last_input = 0
        self.scripted = iter(scripted) if scripted is not None else None
        self.fail = fail

    def respond(self, request):
        op = request['op']
        if op == 'hello':
            return {'image_identity': 'controlled-owner', 'capabilities': sorted(CAPABILITIES)}
        if op == 'snapshot':
            self.sequence += 1
            if self.clock.now - self.last_input >= 30:
                self.state['display'] = False
            return {'snapshot': {**self.state, 'seq': self.sequence}}
        if op.startswith('stimulus.'):
            if self.fail:
                return {'ok': False, 'error_code': 'injected_failure'}
            self.last_input = self.clock.now
            if self.scripted is not None:
                self.state = snapshot(0, **next(self.scripted))
            elif op == 'stimulus.powerShort':
                if not self.state['display']:
                    self.state['display'] = True
                else:
                    self.state = snapshot(0)
            else:
                points = request['points']
                dx = points[-1]['x'] - points[0]['x']
                surface = self.state['surface']
                if surface == 'watch_face':
                    self.state['surface'] = 'shell.battery' if dx > 0 else 'shell.brightness'
                elif (surface == 'shell.battery' and dx < 0) or (surface == 'shell.brightness' and dx > 0):
                    self.state['surface'] = 'watch_face'
        return {}


class CardsCurrentConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads(PROFILE.read_text())

    def sample_profile(self):
        profile = copy.deepcopy(self.profile)
        profile['cards_fixture'] = copy.deepcopy(cards.FIXTURES['configured-samples'])
        return profile

    def driver(self, **kwargs):
        clock = Clock()
        owner = Owner(clock, **kwargs)
        transport = Transport(owner.respond, clock)
        # CLI default budget; fake clock means there is no physical 30-second wait.
        driver = DeviceTestRunner(transport, io.BytesIO(), clock=clock, sleep=clock.sleep,
                                  timeout=5, request_seed=100)
        return driver, transport, owner

    def test_original_sample_trace_is_unchanged(self):
        runner = TraceRunner()
        cards.run(runner, self.sample_profile())
        self.assertEqual(runner.trace, LEGACY_TRACE)
        self.assertEqual(len(runner.steps), 36)
        self.assertTrue(all(s['fixtureMode'] == 'configured-samples' for s in runner.steps))

    def test_original_samples_run_through_real_protocol_runner(self):
        targets = [s['expected'] for s in LEGACY_TRACE if s['method'] == 'stimulate']
        driver, transport, owner = self.driver(scripted=targets)
        cards.run(driver, self.sample_profile())
        self.assertEqual(len(driver.steps), 36)
        self.assertTrue(all(s['status'] == 'PASS' for s in driver.steps))
        self.assertEqual([s['timeoutSeconds'] for s in driver.steps if s['operation'] == 'observe-transition'], [35, 35])
        taps = [r['points'] for r in transport.requests if r['op'] == 'stimulus.touch' and len(r['points']) == 2]
        self.assertEqual(len(taps), 6)
        self.assertTrue(all(points[-1]['elapsedMs'] == 80 for points in taps))
        self.assertEqual(driver.timeout, 5)
        self.assertEqual(owner.state['surface'], 'watch_face')

    def test_current_ordinary_configuration_full_owner_flow(self):
        driver, transport, owner = self.driver()
        cards.run(driver, self.profile)
        self.assertEqual(len(driver.steps), 16)
        for offset, name, surface in ((0, 'Battery', 'shell.battery'), (8, 'Brightness', 'shell.brightness')):
            steps = driver.steps[offset:offset + 8]
            self.assertEqual([s['name'] for s in steps], [name + suffix for suffix in (
                ' Card', ' outward boundary stays on Card', ' boundary has no App or loop',
                ' PWR Home', ' Card for pause', ' Card automatic screen off',
                ' Card wake restores Card', ' Card inward returns Home')])
            self.assertEqual([s['expected']['surface'] for s in steps],
                             [surface, surface, surface, 'watch_face', surface, surface, surface, 'watch_face'])
            self.assertEqual(steps[5]['timeoutSeconds'], 35)
            self.assertFalse(steps[5]['expected']['display'])
            self.assertNotIn('display', steps[5]['invariants'])
        for step in driver.steps:
            self.assertEqual(step['status'], 'PASS')
            self.assertEqual(step['fixtureMode'], 'builtin-empty')
            self.assertIn('App Card opening', step['evidenceLimitations'])
            for key, value in {'foregroundAppId': '', 'pageId': '', 'canBack': False, 'backPending': False}.items():
                self.assertEqual(step['expected'][key], value)
        self.assertTrue(all(len(r['points']) == 3 for r in transport.requests if r['op'] == 'stimulus.touch'))
        self.assertEqual(owner.state['surface'], 'watch_face')
        self.assertTrue(owner.state['display'])

    def test_sample_precondition_mismatch_fails_without_downgrade(self):
        driver, _, _ = self.driver()
        report = driver.attempt(self.sample_profile(), device_id='fake', suite='cards')
        self.assertEqual(report['status'], 'FAIL')
        self.assertIn('owner state timeout', report['error'])
        self.assertEqual(len(report['steps']), 1)
        step = report['steps'][0]
        self.assertEqual(step['expected']['surface'], 'app_card.left')
        self.assertEqual(step['status'], 'FAIL')
        self.assertEqual(step['fixtureMode'], 'configured-samples')
        self.assertEqual(report['cleanup']['release'], 'ok')

    def test_builtin_precondition_mismatch_fails_without_invented_pass(self):
        driver, _, _ = self.driver(scripted=[{'surface': 'app_card.left'}])
        with self.assertRaisesRegex(DeviceTestError, 'owner state timeout'):
            cards.run(driver, self.profile)
        self.assertEqual(len(driver.steps), 1)
        self.assertEqual(driver.steps[0]['status'], 'FAIL')

    def test_invalid_fixture_rejects_before_any_stimulus(self):
        invalid = [None, {}, {'mode': []}, {'mode': 'auto'},
                   {**cards.FIXTURES['builtin-empty'], 'mapping': {'left': 'app_card.left'}},
                   {**cards.FIXTURES['builtin-empty'], 'configuration': {'version': True, 'left': [], 'right': []}},
                   {**cards.FIXTURES['configured-samples'], 'configuration': {'version': 1, 'left': [], 'right': []}},
                   {**cards.FIXTURES['builtin-empty'], 'extra': True}]
        for fixture in invalid:
            with self.subTest(fixture=fixture):
                profile = {**self.profile, 'cards_fixture': fixture}
                driver, transport, _ = self.driver(initial=snapshot(0, display=False))
                with self.assertRaises(DeviceTestError):
                    cards.run(driver, profile)
                self.assertEqual([r['op'] for r in transport.requests], ['snapshot'])
        profile = dict(self.profile)
        del profile['cards_fixture']
        with self.assertRaises(DeviceTestError):
            cards.run(TraceRunner(), profile)

    def test_busy_input_still_precedes_fixture_validation(self):
        driver, transport, _ = self.driver(initial=snapshot(0, inputBusy=True))
        with self.assertRaisesRegex(DeviceTestError, 'occupied input'):
            cards.run(driver, {})
        self.assertEqual([r['op'] for r in transport.requests], ['snapshot'])

    def test_initial_wake_and_home_are_real_assertions(self):
        driver, _, _ = self.driver(initial=snapshot(0, display=False, surface='launcher'))
        cards.run(driver, self.profile)
        self.assertEqual([s['name'] for s in driver.steps[:2]], ['initial wake', 'initial Home'])
        self.assertTrue(all(s['status'] == 'PASS' for s in driver.steps))

    def test_injected_failure_propagates_with_mode_and_limitations(self):
        driver, _, _ = self.driver(fail=True)
        with self.assertRaisesRegex(DeviceTestError, 'injected_failure'):
            cards.run(driver, self.profile)
        self.assertEqual(driver.steps[0]['status'], 'FAIL')
        self.assertEqual(driver.steps[0]['fixtureMode'], 'builtin-empty')
        self.assertIn('must be verified externally', driver.steps[0]['evidenceLimitations'])

    def test_profile_change_preserves_all_coordinates(self):
        # Coordinates remain the calibrated baseline; fixture repair must not recalibrate them.
        actual = {k: v for k, v in self.profile.items() if k not in ('name', 'calibration', 'cards_fixture')}
        self.assertEqual(hashlib.sha256(json.dumps(actual, sort_keys=True).encode()).hexdigest(),
                         BASELINE_COORDINATES_SHA256)


if __name__ == '__main__':
    unittest.main()
