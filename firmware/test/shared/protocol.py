"""Protocol names and compatibility mapping shared by Host and Device runners.

Device protocol names remain authoritative. Host-only clock control and evidence
metadata stay outside the device command namespace.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

DEVICE_OPERATIONS = frozenset({
    'hello',
    'stimulus.powerShort',
    'stimulus.touch',
    'snapshot',
    'screenshot',
    'screenshot.read',
    'release',
})
HOST_CONTROL_OPERATIONS = frozenset({'input_tick'})

DEVICE_OPERATION_ALIASES = {
    'touch': 'stimulus.touch',
    'power_short': 'stimulus.powerShort',
}
SNAPSHOT_FIELD_ALIASES = {
    'observation_seq': 'seq',
    'state_revision': 'stateRevision',
    'frame_revision': 'frameRevision',
    'display_state': 'display',
    'foreground_app_id': 'foregroundAppId',
    'page_id': 'pageId',
    'can_back': 'canBack',
    'back_pending': 'backPending',
    'input_busy': 'inputBusy',
}
EVIDENCE_FIELD_ALIASES = {
    'observation_seq': 'observationSeq',
    'state_revision': 'stateRevision',
    'frame_revision': 'frameRevision',
    'capture_id': 'captureId',
}


def _rename(fields: Mapping[str, Any], aliases: Mapping[str, str]) -> dict[str, Any]:
    """Return canonical fields without allowing a legacy key to overwrite one."""
    if not isinstance(fields, Mapping):
        raise TypeError('snapshot/evidence fields must be an object')
    result = dict(fields)
    for legacy, canonical in aliases.items():
        if canonical not in result and legacy in result:
            result[canonical] = result[legacy]
        result.pop(legacy, None)
    if 'display' in result and isinstance(result['display'], str):
        result['display'] = {'on': True, 'off': False}.get(result['display'], result['display'])
    return result


def normalize_snapshot(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    """Map pre-v1 Host snapshot names to the formal device snapshot shape."""
    return _rename(snapshot, SNAPSHOT_FIELD_ALIASES)


def normalize_evidence(evidence: Mapping[str, Any]) -> dict[str, Any]:
    """Map pre-v1 Host evidence names to the Host evidence contract."""
    return _rename(evidence, EVIDENCE_FIELD_ALIASES)
