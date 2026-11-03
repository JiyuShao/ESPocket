"""Build actual Settings/Product fixture; reuse mode only accepts a frozen dependency descriptor."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[5]
FIXTURE = Path(__file__).resolve().parent

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

class Build:
    def __init__(self, output, descriptor):
        self.output = Path(output)
        self.output.mkdir(parents=True, exist_ok=True)
        self.commands = []
        self.descriptor = json.loads(Path(descriptor).read_text())
        self.descriptor_path = Path(descriptor)
        self.cwd = Path(self.descriptor['build'])
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CMAKE_BUILD_PARALLEL_LEVEL='1')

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
                                  stdout=str(out), stderr=str(err),
                                  stdout_sha256=sha(out), stderr_sha256=sha(err)))
        (self.output/'commands.json').write_text(json.dumps(self.commands, indent=2)+'\n')
        if expected is not None and raw != expected:
            raise RuntimeError(f'Command {number} raw {raw}; {err}\n{err.read_text()[-5000:]}')
        return raw, out.read_text(), err.read_text()

    def build(self):
        # Every consumed external dependency is rehashed before the first compiler call.
        for item in self.descriptor['verified_references']:
            if sha(item['path']) != item['sha256']:
                raise RuntimeError('Readonly dependency drift: '+item['path'])
        compiled = json.loads(Path(self.descriptor['compile_commands']).read_text())
        product = Path(self.descriptor['product'])
        replacements = {}
        baseline = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        settings_changed = bool(subprocess.check_output(
            ['git','diff','cc7bb145dc92c309f98627b9c6806415711a004c','--','firmware/native_apps/settings'],cwd=ROOT))
        old_settings = product/'firmware/components/espocket_settings'
        native_settings = product/'firmware/native_apps/settings'
        current_settings = ROOT/'firmware/native_apps/settings'
        def map_source(original):
            for source in (old_settings, native_settings):
                if source in original.parents:
                    return current_settings/original.relative_to(source)
            return ROOT/original.relative_to(product)
        def map_argument(argument):
            for source in (old_settings, native_settings):
                argument = argument.replace(str(source), str(current_settings))
            return argument
        for entry in compiled:
            original = Path(entry['file'])
            if product in original.parents:
                current = map_source(original)
                if not any(source in original.parents for source in (old_settings, native_settings)):
                    if original.read_bytes() != current.read_bytes():
                        raise RuntimeError('Unrebuilt product source drift: '+str(current))
                elif not settings_changed and original.read_bytes()!=current.read_bytes():
                    raise RuntimeError('Uncommitted Settings drift')
            if settings_changed and any(source in original.parents for source in (old_settings, native_settings)):
                current = map_source(original)
                target = self.output/(current.stem+'.o')
                argv = shlex.split(entry['command'])
                argv = [map_argument(x) for x in argv]
                argv[argv.index('-o')+1] = str(target)
                argv[argv.index('-c')+1] = str(current)
                argv += ['-MMD','-MF',str(target.with_suffix('.d'))]
                self.run(argv)
                replacements[entry['output']] = str(target)
        for key, filename in [('compile','lifecycle.cpp'),('hardware','hardware.cpp')]:
            argv = [map_argument(x) for x in self.descriptor[key]];target=self.output/(Path(filename).stem+'.o')
            argv[argv.index('-o')+1]=str(target);argv[argv.index('-c')+1]=str(FIXTURE/filename)
            if '-MF' in argv:argv[argv.index('-MF')+1]=str(target.with_suffix('.d'))
            argv += ['-I'+str(ROOT/'firmware/native_apps/settings/src'),'-I'+str(ROOT/'firmware/native_apps/settings/include')]
            self.run(argv)
        link = list(self.descriptor['link']);binary=self.output/'proof'
        for i,value in enumerate(link):
            if value in replacements:link[i]=replacements[value]
            elif value.endswith('/probe.o'):link[i]=str(self.output/'lifecycle.o')
            elif value.endswith('/hardware.o'):link[i]=str(self.output/'hardware.o')
        link[link.index('-o')+1]=str(binary)
        self.run(link)
        (self.output/'build-identity.json').write_text(json.dumps(dict(
            source_head=baseline,descriptor=str(self.descriptor_path),descriptor_sha256=sha(self.descriptor_path),
            settings_tus_recompiled=len(replacements),binary_sha256=sha(binary),
            limitations=['Readonly unchanged native libraries reused, changed Settings TUs rebuilt.',
                         'Host hardware/RTOS substitutes, no physical LCD or production build proof.']),indent=2)+'\n')
        return binary
