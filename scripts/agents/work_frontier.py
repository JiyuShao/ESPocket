"""Optional fixed work descriptions inside existing instruction receipts.

These are not another queue: the original instruction and device-acquired events
own identity and consumption. Planning never acquires a lease or launches work.
"""
import hashlib
import json
import re
from pathlib import Path

from state import WorkflowError
import tracker

CLASSES = {'host-light', 'host-heavy', 'device-installed', 'device-candidate'}
RESOURCE_KEYS = {'workers', 'cpu', 'memory_mb', 'disk_mb', 'builds', 'integration'}
RECORD_KINDS = {'check', 'build', 'review', 'delivery', 'device_attempt'}


def descriptions(value):
    items = value.get('work_items', [])
    if not isinstance(items, list) or len(items) > 64:
        raise WorkflowError('work_items must be a bounded list')
    identifiers, hosts = set(), set()
    for item in items:
        if (not isinstance(item, dict) or not isinstance(item.get('id'), str) or
                not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}', item['id']) or
                item['id'] in identifiers or item.get('ticket') not in value['tickets'] or
                item.get('resource_class') not in CLASSES):
            raise WorkflowError('Work item needs a unique fixed ID, original ticket and known resource class')
        identifiers.add(item['id'])
        resources = item.get('resources')
        if (not isinstance(resources, dict) or set(resources) - RESOURCE_KEYS or
                not {'workers', 'cpu', 'memory_mb', 'disk_mb'} <= set(resources) or
                any(type(v) is not int or v < 0 for v in resources.values()) or
                resources['workers'] != 1 or min(resources[k] for k in ('cpu', 'memory_mb', 'disk_mb')) < 1):
            raise WorkflowError('Work resources need one worker and explicit positive CPU, memory and disk')
        if item['resource_class'].startswith('host-'):
            if item['ticket'] in hosts:
                raise WorkflowError('One host resource description per original ticket')
            hosts.add(item['ticket'])
            continue
        if (resources['memory_mb'] < 256 or resources['disk_mb'] < 256 or
                set(resources) != {'workers', 'cpu', 'memory_mb', 'disk_mb'}):
            raise WorkflowError('Device work retains the device resource minimum and no build/integration writer')
        if item.get('category') not in {'acceptance', 'diagnostic', 'performance'}:
            raise WorkflowError('Device work needs its concrete acceptance/diagnostic/performance category')
        for key in ('question', 'stop_condition'):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise WorkflowError('Device work requires ' + key)
        for key in ('window_seconds', 'recovery_seconds'):
            if type(item.get(key)) is not int or item[key] <= 0:
                raise WorkflowError('Device work requires a finite ' + key)
        for key in ('request', 'capability'):
            ref = item.get(key)
            if (not isinstance(ref, dict) or set(ref) != {'path', 'sha256'} or
                    not isinstance(ref['path'], str) or not Path(ref['path']).is_absolute() or
                    not isinstance(ref['sha256'], str) or not re.fullmatch('[0-9a-f]{64}', ref['sha256'])):
                raise WorkflowError('Device work needs an exact absolute ' + key + ' reference')
        prerequisites = item.get('prerequisites', [])
        if not isinstance(prerequisites, list) or len(prerequisites) > 64:
            raise WorkflowError('Work prerequisites must be a bounded list')
        for ref in prerequisites:
            if (not isinstance(ref, dict) or set(ref) != {'kind', 'id', 'status'} or
                    ref['kind'] not in RECORD_KINDS or
                    any(not isinstance(ref[k], str) or not ref[k].strip() for k in ref)):
                raise WorkflowError('Work prerequisites must name exact existing journal records and statuses')
    return items


def reference(ref):
    path = Path(ref['path'])
    if (path.is_symlink() or not path.is_file() or path.stat().st_size > 4 * 1024 * 1024 or
            hashlib.sha256(path.read_bytes()).hexdigest() != ref['sha256']):
        raise WorkflowError('Work input missing, changed, symlinked or oversized: ' + str(path))
    return path


def marker(receipt, item):
    return {'instruction': receipt['id'], 'id': item['id'], 'digest': receipt['digest']}


def consumed(store, db, identity):
    # Acquisition is the existing durable launch boundary. Its subsequent
    # failure/recovery stays on the lease; retry needs changed inputs/new ID.
    for row in db.execute("SELECT payload FROM events WHERE kind='device-acquired'"):
        if json.loads(row['payload']).get('control_work_item') == identity:
            return True
    return False


def request_for(store, db, receipt, item):
    import integration
    for ref in item.get('prerequisites', []):
        record = integration.immutable(store, db, ref['kind'], ref['id'])
        if record.get('status') != ref['status']:
            raise WorkflowError('Work prerequisite status mismatch: ' + ref['id'])
    reference(item['capability'])
    request = json.loads(reference(item['request']).read_text())
    if not isinstance(request, dict) or 'control_work_item' in request:
        raise WorkflowError('Work request must be an untagged device acquire object')
    request = {'purpose': 'acceptance', **request}
    if ((item['resource_class'] == 'device-candidate' and request['purpose'] != 'acceptance') or
            (item['resource_class'] == 'device-installed' and request['purpose'] != 'diagnostic')):
        raise WorkflowError('Device class cannot bypass the existing candidate/diagnostic pipeline')
    if 'resources' in request and request['resources'] != item['resources']:
        raise WorkflowError('Request resources differ from fixed work resources')
    request['resources'] = item['resources']
    request['control_work_item'] = marker(receipt, item)
    import device
    return device.DeviceManager(store, '', 0)._validated_request(request)


def host_descriptions(receipts):
    result = {}
    for receipt in receipts.values():
        for item in descriptions(receipt['instruction']):
            if item['resource_class'].startswith('host-'):
                previous = result.get(item['ticket'])
                if previous and previous != item:
                    raise WorkflowError('Conflicting host work descriptions for original ticket')
                result[item['ticket']] = item
    return result


def validate_host_launch(store, db, package):
    receipts = {x['id']: x for x in store.rows(db, 'instruction')}
    item = host_descriptions(receipts).get(package['ticket'])
    if item and package['resources'] != item['resources']:
        raise WorkflowError('Actual claim resources differ from fixed host work resources')


def validate_launch(store, db, request):
    """Recheck the instruction at actual acquisition, not just at plan time."""
    identity = request.get('control_work_item')
    if identity is None:
        return
    import control
    if not isinstance(identity, dict) or set(identity) != {'instruction', 'id', 'digest'}:
        raise WorkflowError('Invalid work instruction identity')
    receipt = store.read(db, 'instruction', identity['instruction'])
    if not receipt or receipt['digest'] != identity['digest']:
        raise WorkflowError('Work instruction receipt changed or is missing')
    sources = control.discover(store.root, receipt['instruction']['target_thread_id'])
    if receipt['id'] not in sources or sources[receipt['id']]['digest'] != receipt['digest']:
        raise WorkflowError('Work instruction source changed or disappeared')
    item = next((x for x in descriptions(receipt['instruction']) if x['id'] == identity['id']), None)
    if not item or not control.authorized_ticket(store, db, item['ticket']):
        raise WorkflowError('Work original ticket is not authorized')
    reasons = tracker.reasons(store.root, item['ticket'], tracker.load(store.root))
    pause = store.read(db, 'ticket-control', item['ticket'])
    if reasons or (pause and pause.get('state') == 'paused'):
        raise WorkflowError('Work ticket has unmet dependencies or is paused')
    if consumed(store, db, identity):
        raise WorkflowError('Work instruction already acquired; reconcile its existing lease/history')
    if request_for(store, db, receipt, item) != request:
        raise WorkflowError('Actual device request differs from the fixed work instruction')


def plan_device(store, db, owner, generation, receipts, waiting_reasons):
    import device
    manager = device.DeviceManager(store, owner, generation)
    actions, observations, selected = [], [], False
    items = [(receipt, item) for receipt in receipts.values()
             for item in descriptions(receipt['instruction']) if item['resource_class'].startswith('device-')]
    items.sort(key=lambda pair: ({'acceptance': 1, 'diagnostic': 2, 'performance': 3}[pair[1]['category']],
                                 pair[0]['received_at'], pair[1]['id']))
    for receipt, item in items:
        identity = marker(receipt, item)
        detail = {'work_item': identity, 'ticket': item['ticket'], 'resource_class': item['resource_class'],
                  'resources': item['resources'], 'category': item['category'],
                  'question': item['question'], 'stop_condition': item['stop_condition'],
                  'window_seconds': item['window_seconds'], 'recovery_seconds': item['recovery_seconds'],
                  'capability': item['capability'], 'prerequisites': item.get('prerequisites', [])}
        if consumed(store, db, identity):
            observations.append({**detail, 'state': 'acquired', 'recovery_action': 'Reconcile existing device lease and immutable attempts'})
            continue
        reasons = waiting_reasons(item['ticket'])
        if reasons:
            observations.append({**detail, 'state': 'prerequisite_wait', 'reasons': reasons,
                                 'recovery_action': 'Resolve the original ticket dependency/pause before replanning'})
            continue
        try:
            request = request_for(store, db, receipt, item)
            manager._validated_request(request)
            manager._pipeline(db, request)
        except (WorkflowError, OSError, ValueError, KeyError, TypeError) as error:
            actions.append({**detail, 'action': 'prepare_device_work', 'reason': str(error),
                            'next_step': 'Resolve the named fixed request/capability/pipeline prerequisite; replan without changing old evidence'})
            observations.append({**detail, 'state': 'prerequisite_wait', 'reason': str(error)})
            continue
        try:
            manager._inventory(db, request)
        except WorkflowError as error:
            observations.append({**detail, 'state': 'recovery_or_occupied', 'reason': str(error),
                                 'recovery_action': 'Follow/reconcile the existing lease; never preempt or release it by age'})
            continue
        try:
            disk = store.check_capacity(db, item['resources'])
        except WorkflowError as error:
            actions.append({**detail, 'action': 'reconcile_capacity', 'reason': str(error),
                            'next_step': 'Retain current reservations; when capacity changes, replan this same work item'})
            observations.append({**detail, 'state': 'resource_wait', 'reason': str(error)})
            continue
        chosen = not selected
        if chosen:
            actions.append({**detail, 'action': 'start_device_work', 'request': request,
                            'storage_admission': disk,
                            'next_step': 'Assign the sole native Device Operator; use device acquire and managed run with this exact request; then restore/release through existing gates'})
            selected = True
        observations.append({**detail, 'state': 'selected_serial_window' if chosen else 'ready_serial_window'})
    return actions, observations


def device_summary(store, db, observed_at):
    """Projection only: age never changes a lease or proves physical idleness."""
    from datetime import datetime
    result = []
    for lease in store.rows(db, 'device'):
        stamp = lease.get('updated_at') or lease.get('acquired_at')
        try:
            age = max(0, (observed_at - datetime.fromisoformat(stamp.replace('Z', '+00:00'))).total_seconds())
        except (ValueError, TypeError, AttributeError):
            age = None
        attempts = lease.get('attempts', [])
        last = attempts[-1] if attempts else None
        if isinstance(last, str):
            last = store.read(db, 'device_attempt', last)
        if isinstance(last, dict):
            last = {key: last[key] for key in ('id', 'status', 'stage', 'ended_at') if key in last}
        result.append({'device_id': lease.get('device_id'), 'state': lease.get('state'),
                       'last_work_item': lease.get('control_work_item'), 'last_attempt': last,
                       'updated_at': stamp, 'observation_age_seconds': age,
                       'stale': age is None or age > 1800,
                       'recovery_required': lease.get('state') not in {'released'},
                       'physical_idle_verified': False})
    return result
