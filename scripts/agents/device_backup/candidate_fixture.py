"""Fixed offline driver for the real candidate branch, never a production toggle.

No arbitrary transport module/path is accepted. Only the bundled strict fake can
stand in for pyserial, and only inside an explicitly marked temporary Store.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import types
from . import candidate
from .fake import Serial as FixedSerial
from .package import digest


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--manifest-sha256', required=True)
    parser.add_argument('--change', default='none', choices=('none', 'identity', 'token', 'generation',
        'operation', 'pgid', 'owner', 'coordinator', 'stage', 'port', 'stale', 'future',
        'review', 'policy', 'cleanup', 'rom-identity', 'occupied', 'port-unknown', 'port-error'))
    parser.add_argument('--fault', choices=('configure', 'open', 'fileno', 'read', 'write', 'timeout', 'close', 'corrupt'))
    parser.add_argument('--verify-source', type=Path)
    parser.add_argument('--verify-source-sha256')
    args = parser.parse_args(argv)
    try:
        root = candidate._temporary_fixture(os.environ['ESPOCKET_DEVICE_ROOT'])
        proof = candidate._fixture_proof(root)
        manifest = args.package/'manifest.json'
        if digest(manifest) != args.manifest_sha256:
            raise ValueError('fixture package manifest differs')
        members = {r['path']: r for r in json.loads(manifest.read_text())['files']}
        # The serial replacement must be the same reviewed source bytes as bundle.
        for name in members:
            if digest(Path(__file__).with_name(name)) != members[name]['sha256']:
                raise ValueError('fixture bootstrap differs from fixed bundle')
        from scripts.agents import device
        store = device.Store(root)
        with store.transaction() as db:
            lease = store.read(db, 'device', os.environ['ESPOCKET_DEVICE_ID'])
        command = lease['command']
        active_port = '/dev/offline-candidate-fresh'
        binding = {'device_go': False, 'package_manifest_sha256': args.manifest_sha256,
            'policy_sha256': candidate.POLICY_SHA256, 'api_values': [0], 'cleanup': 'close-hold-only',
            'device_id': lease['device_id'], 'identity': lease['identity'], 'generation': lease['generation'],
            'token_sha256': hashlib.sha256(os.environ['ESPOCKET_DEVICE_TOKEN'].encode()).hexdigest(),
            'operation_id': lease['operation_id'], 'pgid': os.getpgrp(), 'port': active_port,
            'expected_image': lease['recovery_conditions']['final_image'], 'owner': lease['coordinator_owner'],
            'coordinator_generation': lease['coordinator_generation'], 'stage': command['stage']}
        binding['observation'] = {k: binding[k] for k in ('device_id','identity','generation','token_sha256','operation_id','pgid','port')}
        binding['observation'].update(observed_at_epoch=time.time(), provider='reviewed-passive-inventory', unique_identity_match=True)
        name = 'candidate-fixture-'+str(os.getpid())
        review = root/(name+'-review.json')
        review.write_text(json.dumps({'kind':'OFFLINE_CANDIDATE_REHEARSAL','status':'PASS',
            'package_manifest_sha256':args.manifest_sha256,'policy_sha256':candidate.POLICY_SHA256,
            'cleanup':'close-hold-only','api_values':[0]}))
        binding['review'] = {'path':str(review),'sha256':digest(review)}
        change = args.change
        if change=='identity':binding['identity']={}
        if change=='token':os.environ['ESPOCKET_DEVICE_TOKEN']='wrong'
        if change=='generation':os.environ['ESPOCKET_DEVICE_GENERATION']=str(lease['generation']+1)
        if change=='operation':binding['operation_id']='wrong'
        if change=='pgid':binding['pgid']=-1
        if change=='owner':binding['owner']='wrong'
        if change=='coordinator':binding['coordinator_generation']+=1
        if change=='stage':binding['stage']='deploy'
        if change=='port':binding['port']='/dev/unbound'
        if change=='stale':binding['observation']['observed_at_epoch']-=61
        if change=='future':binding['observation']['observed_at_epoch']+=61
        if change=='review':binding['review']['sha256']='0'*64
        if change=='policy':binding['policy_sha256']='0'*64
        if change=='cleanup':binding['cleanup']='rtc-exit-unapproved'
        path = root/(name+'-binding.json');path.write_text(json.dumps(binding))
        counts = {'serial_imports':0,'serial_constructors':0,'open_calls':0,'real_serial_imports':0,
                  'port_checks':[]}
        # Execute the original reviewed blocker; only its lsof system-call result
        # is fixed for this strictly isolated subprocess. Never inspect host ports.
        import subprocess
        from unittest.mock import patch
        original_blocker = device._port_blocker
        def fixed_blocker(port):
            counts['port_checks'].append(port)
            def lsof(argv, **kwargs):
                if argv != ['lsof', '-t', '--', active_port]:
                    raise ValueError('fixture unexpected occupancy system call')
                if change == 'occupied':
                    return subprocess.CompletedProcess(argv, 0, '12345\n', '')
                if change == 'port-error':
                    raise FileNotFoundError('fixed lsof unavailable')
                if change == 'port-unknown':
                    return subprocess.CompletedProcess(argv, 2, '', 'fixed lsof failure')
                return subprocess.CompletedProcess(argv, 1, '', '')
            with patch.object(device.subprocess, 'run', side_effect=lsof):
                return original_blocker(port)
        device._port_blocker = fixed_blocker
        ports = []
        class Serial(FixedSerial):
            def __init__(self, *, port=None):
                counts['serial_constructors']+=1
                super().__init__(port=port, fault=args.fault)
                self.expected_port = active_port
                if change=='rom-identity':self.registers[0x60007044]^=1
                ports.append(self)
            def open(self):
                counts['open_calls']+=1
                return super().open()
        module = types.ModuleType('serial')
        module.Serial = Serial
        module.__file__ = 'FIXED_OFFLINE_SERIAL_DOUBLE'
        # A trusted fixed bootstrap supplies the module only for this child. The
        # actual candidate still late-imports serial and calls Serial(port=None).
        class Importer:
            def find_spec(self, fullname, path=None, target=None):
                if fullname=='serial':
                    import importlib.util
                    counts['serial_imports']+=1
                    return importlib.util.spec_from_loader(fullname,self)
                if fullname.startswith('serial.'):
                    raise ValueError('unexpected real serial submodule import')
            def create_module(self, spec):return module
            def exec_module(self, module):pass
        if 'serial' in sys.modules:
            raise ValueError('fixture refuses preloaded serial module')
        importer=Importer();sys.meta_path.insert(0,importer)
        argv=['--package',str(args.package),'--manifest-sha256',args.manifest_sha256,'--binding',str(path)]
        if args.verify_source:argv+=['--verify-source',str(args.verify_source),'--verify-source-sha256',args.verify_source_sha256]
        try:
            return candidate.main(argv,_proof=proof)
        finally:
            sys.meta_path.remove(importer)
            counts['serial_module_file']=getattr(sys.modules.get('serial'),'__file__',None)
            counts['still_open']=[p.is_open for p in ports]
            counts['constructor_module']='fixed fake behind late serial import; not pyserial'
            (root/(name+'-constructor.json')).write_text(json.dumps(counts,indent=2)+'\n')
    except Exception as exc:
        print(f'{type(exc).__name__}: {exc}',file=sys.stderr)
        return 2


if __name__=='__main__':sys.exit(main())
