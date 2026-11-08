"""Fresh serial native assembly of the caller's Product and maintained inputs.

The frozen descriptor supplies verified read-only dependency bytes, never objects.
Every native object and archive is rebuilt; final compiler dependency records bind
all resolved included bytes to each fresh object. This is a bounded host fixture.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

from inputs import prepare_inputs

ROOT = Path(__file__).resolve().parents[5]
FIXTURE = Path(__file__).resolve().parent
ASSEMBLY = ROOT / 'firmware/test/host/fixtures/real_product_assembly_failure'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


class Build:
    def __init__(self, output, descriptor):
        self.output = Path(output).resolve()
        if self.output.exists() and any(self.output.iterdir()):
            raise ValueError('Fresh empty build output required; stale reuse is forbidden')
        self.output.mkdir(parents=True, exist_ok=True)
        self.commands = []
        self.descriptor_path = Path(descriptor).resolve()
        self.descriptor = json.loads(self.descriptor_path.read_text())
        self.cwd = self.output
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CMAKE_BUILD_PARALLEL_LEVEL='1',
                        ESPOCKET_PRODUCT_MANAGED_PGID=str(os.getpgrp()))
        ninja = shutil.which('ninja')
        if not ninja:
            cache = Path(self.descriptor['build']) / 'CMakeCache.txt'
            ninja = next((line.split('=', 1)[1] for line in cache.read_text().splitlines()
                          if line.startswith('CMAKE_MAKE_PROGRAM:FILEPATH=')), None)
        if not ninja or not Path(ninja).is_file():
            raise ValueError('A native Ninja executable is required')
        self.ninja = str(Path(ninja).resolve())
        write(self.output / 'tools.json', dict(ninja=self.ninja, ninja_sha256=sha(self.ninja)))

    def run(self, argv, cwd=None, expected=0):
        number = len(self.commands)
        out = self.output / f'{number:03}.stdout'
        err = self.output / f'{number:03}.stderr'
        with out.open('wb') as stdout, err.open('wb') as stderr:
            child = subprocess.Popen(list(map(str, argv)), cwd=cwd or self.cwd, env=self.env,
                                     stdout=stdout, stderr=stderr)
            raw = child.wait()
        self.commands.append(dict(argv=list(map(str, argv)), cwd=str(cwd or self.cwd),
                                  pid=child.pid, raw_exit_code=raw, waited=True,
                                  environment={k: self.env[k] for k in ('PYTHONDONTWRITEBYTECODE', 'CMAKE_BUILD_PARALLEL_LEVEL', 'ESPOCKET_PRODUCT_MANAGED_PGID')},
                                  stdout=str(out), stderr=str(err),
                                  stdout_sha256=sha(out), stderr_sha256=sha(err)))
        write(self.output / 'commands.json', self.commands)
        if expected is not None and raw != expected:
            raise RuntimeError(f'Command {number} raw {raw}; {err}\n{err.read_text()[-7000:]}\n{out.read_text()[-7000:]}')
        return raw, out.read_text(), err.read_text()

    def verify_references(self):
        for item in self.descriptor['verified_references']:
            if sha(item['path']) != item['sha256']:
                raise RuntimeError('Readonly dependency drift: ' + item['path'])

    def object_bindings(self, build):
        _, stdout, _ = self.run([self.ninja, '-C', build, '-t', 'deps'])
        dependencies, current = {}, None
        for line in stdout.splitlines():
            if line and not line.startswith(' '):
                current = line.split(': #deps ', 1)[0]
                dependencies[current] = []
            elif line.startswith('    ') and current:
                dependencies[current].append(line.strip())
        bindings, inputs, input_ids = [], {}, {}
        for entry in json.loads((build / 'compile_commands.json').read_text()):
            obj = build / entry['output']
            if not obj.is_file():
                if Path(self.descriptor['base']) / 'crypto' not in Path(entry['file']).parents:
                    raise ValueError('Current assembly object was not compiled: ' + entry['file'])
                continue  # EXCLUDE_FROM_ALL crypto targets are not linked.
            deps = dependencies.get(obj.relative_to(build).as_posix())
            if not deps or str(Path(entry['file'])) not in deps:
                raise ValueError('Missing compiler source/dependency binding: ' + entry['output'])
            bound = []
            for name in deps:
                path = Path(name)
                if not path.is_absolute():
                    path = build / path
                key = str(path)
                if key not in inputs:
                    input_ids[key] = len(input_ids)
                    inputs[key] = dict(resolved=str(path.resolve()), sha256=sha(path))
                bound.append(input_ids[key])
            bindings.append(dict(source=entry['file'], source_sha256=sha(entry['file']),
                                 object=str(obj), object_sha256=sha(obj), argv=shlex.split(entry['command']),
                                 cwd=entry['directory'], dependencies=bound, decision='fresh-compiled'))
        write(self.output / 'compiler-inputs.json', [dict(path=name, **value) for name, value in inputs.items()])
        write(self.output / 'object-bindings.json', bindings)
        return bindings, inputs

    def build(self):
        self.verify_references()
        tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
        snapshot = {name: sha(ROOT / name) for name in tracked if name and (ROOT / name).is_file()}
        write(self.output / 'source-snapshot.json', snapshot)
        spec = importlib.util.spec_from_file_location('preparing_exact_patches', ROOT / 'scripts/firmware/prepare_patched_component.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.inputs = self.output / 'inputs'
        receipts = prepare_inputs(ROOT, self.descriptor, self.inputs, module.apply_exact_patch)
        write(self.output / 'current-inputs.json', receipts)
        assembly = self.output / 'assembly'
        assembly.mkdir()
        for path in ASSEMBLY.iterdir():
            if path.name not in ('CMakeLists.txt', 'lifecycle.cpp', 'hardware.cpp', '__pycache__'):
                (assembly / path.name).symlink_to(path, target_is_directory=path.is_dir())
        (assembly / 'CMakeLists.txt').write_text(
            'cmake_minimum_required(VERSION 3.20)\nproject(settings_preparing C CXX)\n'
            'include(' + json.dumps(str(ASSEMBLY / 'CMakeLists.txt')) + ')\n'
            'target_include_directories(native_proof PRIVATE ' + json.dumps(str(ROOT / 'firmware/components/espocket_settings/src')) + ')\n'
            'get_target_property(preparing_definitions actual_product COMPILE_DEFINITIONS)\n'
            'target_compile_definitions(native_proof PRIVATE ${preparing_definitions})\n')
        for name in ('lifecycle.cpp', 'hardware.cpp'):
            (assembly / name).symlink_to(FIXTURE / name)
        build = self.output / 'native'
        overlay = build / 'crypto-overlay/mbedtls'
        overlay.mkdir(parents=True)
        (overlay.parent / 'sdkconfig.h').write_text('#pragma once\n')
        crypto = Path(self.descriptor['base']) / 'crypto'
        crypto_spec = importlib.util.spec_from_file_location('preparing_crypto_inputs', ROOT / 'scripts/firmware/prepare_host_crypto_dependencies.py')
        crypto_module = importlib.util.module_from_spec(crypto_spec)
        crypto_spec.loader.exec_module(crypto_module)
        crypto_lock = crypto_module.load_lock(ROOT)
        crypto_module.verify_files(crypto, crypto_lock['crypto']['files'])
        write(self.output / 'crypto-inputs.json', crypto_lock['crypto'])
        verified = {item['path'] for item in self.descriptor['verified_references']}
        for header in (crypto / 'tf-psa-crypto/drivers/builtin/include/mbedtls/private').glob('*.h'):
            if str(header) not in verified:
                raise ValueError('Unbound crypto header: ' + str(header))
            (overlay / header.name).symlink_to(header)
        self.run(['cmake', '-S', assembly, '-B', build, '-G', 'Ninja',
                  '-DREFERENCE_FIXTURE=' + str(ROOT / 'firmware/test/host/fixtures/real_owner_lifecycle'),
                  '-DPRODUCT_ROOT=' + str(ROOT), '-DINPUT_ROOT=' + str(self.inputs), '-DCRYPTO_ROOT=' + str(crypto),
                  '-DCMAKE_MAKE_PROGRAM=' + self.ninja, '-DCMAKE_BUILD_TYPE=Debug', '-DCMAKE_CXX_FLAGS_DEBUG=-O0 -g0', '-DCMAKE_C_FLAGS_DEBUG=-O0 -g0',
                  '-DCMAKE_C_FLAGS=-I' + str(overlay.parent),
                  '-DCMAKE_JOB_POOL_COMPILE=console', '-DCMAKE_JOB_POOL_LINK=console',
                  '-DCMAKE_TRY_COMPILE_PLATFORM_VARIABLES=CMAKE_JOB_POOL_COMPILE;CMAKE_JOB_POOL_LINK'])
        self.run(['cmake', '--build', build, '--target', 'native_proof', '--parallel', '1'])
        bindings, inputs = self.object_bindings(build)
        binary = build / 'native_proof'
        frozen_product = Path(self.descriptor['product'])
        previous = {}
        for entry in json.loads(Path(self.descriptor['compile_commands']).read_text()):
            source = Path(entry['file'])
            if frozen_product in source.parents:
                relative = source.relative_to(frozen_product).as_posix()
                relative = relative.replace('firmware/native_apps/settings/', 'firmware/components/espocket_settings/', 1)
                previous[relative] = sha(source)
        current_product = {Path(entry['source']).relative_to(ROOT).as_posix(): entry['source_sha256']
                           for entry in bindings if ROOT in Path(entry['source']).parents}
        write(self.output / 'product-source-accounting.json', dict(
            current=current_product, frozen=previous, added=sorted(current_product.keys() - previous.keys()),
            removed=sorted(previous.keys() - current_product.keys()),
            changed=sorted(name for name in current_product.keys() & previous.keys() if current_product[name] != previous[name]),
            decision='Every current assembly Product TU was compiled fresh; no frozen Product object was linked.'))
        self.verify_references()
        for entry in bindings:
            if sha(entry['object']) != entry['object_sha256']:
                raise ValueError('Fresh object changed after binding')
        for name, item in inputs.items():
            if sha(name) != item['sha256']:
                raise ValueError('Compiler input changed after binding: ' + name)
            if ROOT in Path(name).parents:
                relative = Path(name).relative_to(ROOT).as_posix()
                if snapshot.get(relative) != item['sha256']:
                    raise ValueError('Compiler input was not bound before compilation: ' + name)
        for name, value in snapshot.items():
            if sha(ROOT / name) != value:
                raise ValueError('Caller source changed during compilation: ' + name)
        _, link, _ = self.run([self.ninja, '-C', build, '-t', 'commands', 'native_proof'])
        write(self.output / 'build-identity.json', dict(
            source_root=str(ROOT), source_head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            source_tree=subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], cwd=ROOT, text=True).strip(),
            descriptor=str(self.descriptor_path), descriptor_sha256=sha(self.descriptor_path),
            object_bindings_sha256=sha(self.output / 'object-bindings.json'),
            compiler_inputs_sha256=sha(self.output / 'compiler-inputs.json'),
            source_snapshot_sha256=sha(self.output / 'source-snapshot.json'), current_inputs_sha256=sha(self.output / 'current-inputs.json'),
            fresh_objects=len(bindings), reused_objects=0,
            link_command=link.splitlines()[-1], link_cwd=str(build), binary_sha256=sha(binary),
            linked_archives=[dict(path=str(p), sha256=sha(p)) for p in sorted(build.rglob('*.a'))],
            limits=['Fresh native host assembly over named hardware/RTOS substitutes.',
                    'No SDK/production/device/physical LCD/250ms scheduling proof.']))
        return binary
