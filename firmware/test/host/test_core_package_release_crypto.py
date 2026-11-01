"""Real publisher RSA-PSS/Core admission, bounded host dependencies.

Uses three complete patched Core TUs and the pinned shipped mbedTLS/PSA branch.
Disk Storage/types/logging/service-version/random adapters come from the existing
package host fixture; its crypto stub and injected verifier are never used.
Standalone crypto defaults do not prove ESP hardware/OS/config equivalence,
installation/discovery/start/receipts, or physical acceptance.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
import prepare_host_crypto_dependencies as dependencies
from prepare_patched_component import prepare
try:
    from . import test_runtime_package_admission as platform
except ImportError:  # unittest discovery imports host modules directly.
    import test_runtime_package_admission as platform

HARNESS = r'''
#include <iostream>
#include <fstream>
#include <iterator>
#include <boost/json/src.hpp>
#include "brookesia/system_core/package.hpp"
extern "C" {
#include "psa/crypto.h"
#include "mbedtls/pk.h"
}
#ifndef MBEDTLS_PK_USE_PSA_RSA_DATA
#error production PSA RSA branch missing
#endif
int main(int argc,char**argv){
 using namespace esp_brookesia::system::core;
 const std::string root=argv[1];
 if(psa_crypto_init()!=PSA_SUCCESS){std::cerr<<"PSA initialization failed";return 2;}
 bool developer=false;
 RuntimePackagePolicy p{.enforce=true,.developer_enabled=[&]{return developer;},.public_key_pem_path=root+"/../test-sign/public.pem",.platform_baseline="proof"};
 boost::json::array cases;bool all=true;
 auto run=[&](const char*name,const char*file,bool expected,const char*error){
  std::ifstream f(root+"/"+file,std::ios::binary);std::vector<uint8_t>b((std::istreambuf_iterator<char>(f)),{});
  auto v=verify_app_package_release_bytes(b,{p.public_key_pem_path});
  auto a=inspect_runtime_package(root+"/"+file,"espocket",p);
  bool good=bool(a)==expected;
  if(expected)good=good&&bool(v)&&!a->requires_developer()&&!a->unsigned_exception&&!a->super_exception&&a->signing_key_identity==std::string("sha256:")+argv[2];
  else good=good&&!v&&a.error().find(error)!=std::string::npos;
  boost::json::object item{{"case",name},{"developer",developer},{"passed",good},{"verification_ok",bool(v)},{"admission_ok",bool(a)}};
  if(!v)item["verification_error"]=v.error();if(!a)item["admission_error"]=a.error();else {item["signing_key_identity"]=a->signing_key_identity;item["requires_developer"]=a->requires_developer();}
  cases.push_back(item);all=all&&good;
 };
 run("valid_signed_developer_false","valid.release.bpk",true,"");
 p.public_key_pem_path=root+"/wrong-public.pem";run("wrong_key","valid.release.bpk",false,"release_signature_invalid");
 p.public_key_pem_path=root+"/../test-sign/public.pem";
 run("bad_signature","bad-signature.bpk",false,"release_signature_invalid");
 run("member_tamper","member-tamper.bpk",false,"release_signature_invalid");
 run("unsigned_developer_false","unsigned.bpk",false,"unsigned_package_requires_developer_mode");
 developer=true;run("bad_signature_no_unsigned_fallback","bad-signature.bpk",false,"release_signature_invalid");
 run("member_tamper_no_unsigned_fallback","member-tamper.bpk",false,"release_signature_invalid");
 std::cout<<boost::json::serialize(boost::json::object{{"passed",all},{"count",cases.size()},{"cases",cases}})<<"\n";
 return all?0:1;
}
'''

SIGNER = r'''
const {packAppPackage,verifyPackage}=await import(process.argv[1]);
const {generateKeyPairSync}=await import('node:crypto');
const fs=await import('node:fs');
const root=process.argv[2];
const file=await packAppPackage({sourceDir:root+'/source',outputPath:root+'/fixtures/valid.bpk',mode:'production',signDir:root+'/test-sign'});
await verifyPackage(file,root+'/test-sign/public.pem');
const {publicKey}=generateKeyPairSync('rsa',{modulusLength:2048,publicKeyEncoding:{type:'spki',format:'pem'},privateKeyEncoding:{type:'pkcs8',format:'pem'}});
fs.writeFileSync(root+'/fixtures/wrong-public.pem',publicKey);
'''


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class PreparedCryptoContractTest(unittest.TestCase):
    def test_missing_cache_fails_with_preparation_command_without_network_or_install(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / dependencies.LOCK).parent.mkdir(parents=True)
            shutil.copyfile(ROOT / dependencies.LOCK, root / dependencies.LOCK)
            with patch.object(dependencies.urllib.request, 'urlopen') as network, \
                    patch.object(dependencies.subprocess, 'run') as install:
                with self.assertRaisesRegex(RuntimeError, 'prepare_host_dependencies.py'):
                    dependencies.verify_prepared(root)
                network.assert_not_called()
                install.assert_not_called()

    def test_changed_extra_and_redirected_cache_bytes_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            file = root / 'input.txt'
            file.write_text('locked input')
            expected = {'input.txt': digest(file)}
            dependencies.verify_files(root, expected)
            file.write_text('changed')
            with self.assertRaisesRegex(ValueError, 'changed='):
                dependencies.verify_files(root, expected)
            file.write_text('locked input')
            extra = root / 'extra.txt'
            extra.write_text('extra')
            with self.assertRaisesRegex(ValueError, 'extra='):
                dependencies.verify_files(root, expected)
            extra.unlink()
            file.unlink()
            with self.assertRaisesRegex(ValueError, 'missing=.*input.txt'):
                dependencies.verify_files(root, expected)
            file.symlink_to(ROOT / 'README.md')
            with self.assertRaisesRegex(ValueError, 'symlink'):
                dependencies.verify_files(root, expected)

    def test_pinned_npm_inventory_excludes_all_platform_optional_modules(self):
        lock = dependencies.load_lock(ROOT)['packager']
        self.assertEqual(lock['npm_omit'], ['optional'])
        npm = json.loads((ROOT / 'firmware/runtime_apps/hello/package-lock.json').read_text())
        optional = [name.removeprefix('node_modules/') + '/' for name, item in npm['packages'].items()
                    if item.get('optional')]
        self.assertTrue(optional, 'Fixture must retain its declared optional platform packages')
        for name in lock['installed_files']:
            self.assertFalse(any(name.startswith(prefix) for prefix in optional), name)
        self.assertTrue(lock['installed_files'])

    def test_local_sdk_copy_rejects_source_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            source.mkdir()
            (source / 'input.txt').write_text('changed')
            with self.assertRaisesRegex(ValueError, 'Pinned SDK crypto source mismatch'):
                dependencies._copy_sdk(source, root / 'copy', {'files': {'input.txt': '0' * 64}})
            self.assertFalse((root / 'copy').exists())


class CorePackageReleaseCryptoTest(unittest.TestCase):
    def test_real_publisher_signature_and_seven_admission_conditions(self):
        cached = dependencies.verify_prepared(ROOT)
        for tool in ('cmake', 'node', 'nm'):
            self.assertIsNotNone(shutil.which(tool), f'{tool} is required; see firmware/README.md host preparation')
        self.assertGreaterEqual(int(subprocess.check_output(['node', '--version'], text=True)[1:].split('.')[0]), 20)
        commands = []

        def run(argv, cwd, timeout=480):
            process = subprocess.Popen([str(arg) for arg in argv], cwd=cwd,
                                       env={**os.environ, 'CMAKE_BUILD_PARALLEL_LEVEL': '1'},
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       text=True, start_new_session=True)
            timed_out = False
            try:
                output, _ = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGKILL)
                output, _ = process.communicate()
            commands.append({'argv': [str(arg) for arg in argv], 'returncode': process.returncode,
                             'timed_out': timed_out,
                             'output_sha256': hashlib.sha256(output.encode()).hexdigest()})
            self.assertFalse(timed_out, f'Command timed out: {argv}\n{output}')
            self.assertEqual(process.returncode, 0, f'Command failed: {argv}\n{output}')
            return output

        with tempfile.TemporaryDirectory(prefix='espocket-core-rsa-') as directory:
            root = Path(directory)
            # TemporaryDirectory cleans ephemeral private keys on success and all failures.
            core = prepare(ROOT / 'firmware/managed_components/espressif__brookesia_system_core',
                           ROOT / 'firmware/patches/espressif__brookesia_system_core/0.8.4/manifest.json', root / 'core')
            adapters = root / 'adapters'

            def write(name, value):
                target = adapters / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(value)

            write('brookesia/system_core/app/types.hpp', platform.TYPES)
            write('brookesia/runtime_manager/types.hpp', '#pragma once\n#include "brookesia/system_core/app/types.hpp"\n')
            write('brookesia/system_core/macro_configs.h', '#pragma once\n#define BROOKESIA_SYSTEM_CORE_SYSTEM_ENABLE_DEBUG_LOG 0\n')
            write('private/utils.hpp', '#pragma once\n#define BROOKESIA_LOG_TRACE_GUARD(...)\n#define BROOKESIA_LOGD(...)\n#define BROOKESIA_LOGW(...)\n#define BROOKESIA_LOGI(...)\n')
            write('private/app/service_requirement.hpp', '#pragma once\nnamespace esp_brookesia::system::core::detail { inline std::expected<int,std::string> parse_service_version(const std::string&s){return s.empty()?std::expected<int,std::string>(std::unexpected("empty")):0;} }\n')
            write('brookesia/service_manager/common.hpp', platform.CALL_CONTEXT)
            write('brookesia/service_storage.hpp', platform.STORAGE_GUARD)
            write('brookesia/service_helper/system/storage.hpp', platform.STORAGE)
            write('esp_random.h', '#pragma once\n#include <random>\ninline void esp_fill_random(void*p,size_t n){std::random_device r;auto bytes=static_cast<unsigned char*>(p);while(n--)*bytes++=static_cast<unsigned char>(r());}\n')
            self.assertFalse((adapters / 'mbedtls').exists())
            crypto = cached / 'mbedtls'
            overlay = root / 'header-overlay'
            (overlay / 'mbedtls').mkdir(parents=True)
            aliases = {}
            for header in sorted((crypto / 'tf-psa-crypto/drivers/builtin/include/mbedtls/private').glob('*.h')):
                (overlay / 'mbedtls' / header.name).symlink_to(header)
                aliases[header.name] = digest(header)
            # ESP DS peripheral is absent on the host; no algorithm overrides.
            (overlay / 'sdkconfig.h').write_text('#pragma once\n')
            build = root / 'native-build'
            run(['cmake', '-S', crypto, '-B', build, '-DENABLE_PROGRAMS=OFF', '-DENABLE_TESTING=OFF',
                 '-DGEN_FILES=OFF', '-DDISABLE_PACKAGE_CONFIG_AND_INSTALL=ON', '-DCMAKE_BUILD_TYPE=Release',
                 '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON', '-DCMAKE_C_FLAGS=-I' + str(overlay),
                 '-DCMAKE_C_COMPILER=' + os.environ.get('CC', 'clang')], root)
            run(['cmake', '--build', build, '--target', 'tfpsacrypto', 'mbedx509', '--parallel', '1'], root)
            shutil.copytree(ROOT / 'firmware/runtime_apps/hello/src', root / 'source')
            fixtures = root / 'fixtures'
            fixtures.mkdir()
            module = cached / 'packager/node_modules/@brookesia/packager/dist/index.mjs'
            run(['node', '--input-type=module', '-e', SIGNER, module.as_uri(), root], root)
            valid = fixtures / 'valid.release.bpk'
            with zipfile.ZipFile(valid) as original:
                self.assertIn('app/main.js', original.namelist())
                for name in ('bad-signature', 'member-tamper', 'unsigned'):
                    with zipfile.ZipFile(fixtures / f'{name}.bpk', 'w', zipfile.ZIP_DEFLATED) as changed:
                        for info in original.infolist():
                            if name == 'unsigned' and info.filename.startswith('META-INF/'):
                                continue
                            data = original.read(info)
                            if name == 'bad-signature' and info.filename == 'META-INF/signature.sig':
                                data = bytes([data[0] ^ 1]) + data[1:]
                            if name == 'member-tamper' and info.filename == 'app/main.js':
                                data += b'\n// tampered\n'
                            changed.writestr(info.filename, data)  # Fresh CRC, actual signed-digest mismatch.
            harness = root / 'harness.cpp'
            harness.write_text(HARNESS)
            flags = [os.environ.get('CXX', 'clang++'), '-std=c++23', '-O1', '-DESP_PLATFORM=1',
                     '-DBROOKESIA_SYSTEM_CORE_HAVE_PACKAGE_RELEASE_VERIFY=1', '-DBOOST_NO_USER_CONFIG']
            flags += ['-I' + str(path) for path in (adapters, core / 'include', core / 'src',
                      ROOT / 'firmware/managed_components/espressif__esp-boost/src', crypto / 'include',
                      crypto / 'tf-psa-crypto/include', crypto / 'tf-psa-crypto/drivers/builtin/include', overlay)]
            tus = [core / name for name in ('src/app/package.cpp', 'src/app/package_validation.cpp',
                                          'src/package_release_verify.cpp')]
            libs = [build / name for name in ('library/libmbedx509.a', 'tf-psa-crypto/core/libtfpsacrypto.a',
                    'tf-psa-crypto/drivers/builtin/libbuiltin.a', 'tf-psa-crypto/drivers/everest/libeverest.a',
                    'tf-psa-crypto/drivers/p256-m/libp256m.a')]
            binary = root / 'core-rsa-proof'
            link_map = root / 'link.map'
            map_flag = '-Wl,-map,' if sys.platform == 'darwin' else '-Wl,-Map,'
            static_libs = libs if sys.platform == 'darwin' else ['-Wl,--start-group', *libs, '-Wl,--end-group']
            run([*flags, *tus, harness, *static_libs, '-lz', map_flag + str(link_map), '-o', binary], root)
            macro_text = run([*flags, '-dM', '-E', tus[-1]], root)
            macros = dict(re.findall(r'^#define (\w+)(?: (.*))?$', macro_text, re.MULTILINE))
            required = {'ESP_PLATFORM': '1', 'BROOKESIA_SYSTEM_CORE_HAVE_PACKAGE_RELEASE_VERIFY': '1',
                        'BROOKESIA_SYSTEM_CORE_IMPL_PACKAGE_RELEASE_VERIFY': '1',
                        'MBEDTLS_PK_USE_PSA_RSA_DATA': '', 'PSA_WANT_ALG_RSA_PSS': '1',
                        'PSA_WANT_KEY_TYPE_RSA_PUBLIC_KEY': '1', 'PSA_WANT_ALG_SHA_256': '1',
                        'MBEDTLS_VERSION_STRING': '"4.0.0"', 'TF_PSA_CRYPTO_VERSION_STRING': '"1.0.0"'}
            for name, value in required.items():
                self.assertEqual(macros.get(name), value, name)
            preprocessed = run([*flags, '-E', tus[-1]], root)
            self.assertRegex(preprocessed, r'mbedtls_pk_verify_ext\(\s*MBEDTLS_PK_SIGALG_RSA_PSS')
            symbols = run(['nm', '-g', binary], root)
            required_symbols = ('mbedtls_pk_verify_ext', 'psa_verify_hash', 'mbedtls_rsa_rsassa_pss_verify')
            for symbol in required_symbols:
                self.assertRegex(symbols, rf'(?m)^\S+\s+[Tt]\s+_?{symbol}$')
            self.assertNotRegex(symbols, r'\b_?(?:EVP_|RSA_verify|CC_SHA256|CCHmac)')
            closure = run(['otool', '-L', binary] if sys.platform == 'darwin' else ['ldd', binary], root)
            self.assertNotRegex(closure.lower(), r'lib(?:crypto|ssl)[.\-]')
            key_sha = digest(root / 'test-sign/public.pem')
            results = json.loads(run([binary, fixtures, key_sha], root))
            self.assertTrue(results['passed'])
            self.assertEqual(results['count'], 7)
            self.assertTrue(all(case['passed'] for case in results['cases']))
            self.assertEqual(results['cases'][0]['signing_key_identity'], 'sha256:' + key_sha)
            self.assertFalse(results['cases'][0]['requires_developer'])
            for case in results['cases'][1:]:
                self.assertFalse(case['verification_ok'])
                self.assertFalse(case['admission_ok'])
            for case in results['cases'][3::3]:
                self.assertIn('Content mismatch for app/main.js', case['verification_error'])
            self.assertEqual([case['developer'] for case in results['cases']], [False] * 5 + [True] * 2)
            dependencies.verify_prepared(ROOT)  # Builds/signing never mutate declared inputs.
            evidence = {'results': results, 'macros': required, 'symbols': required_symbols,
                        'closure': closure, 'whole_tus': {str(p.relative_to(core)): digest(p) for p in tus},
                        'lock_sha256': digest(ROOT / dependencies.LOCK), 'header_aliases': aliases,
                        'platform_adapter_source_sha256': digest(Path(platform.__file__)),
                        'adapters': {p.relative_to(adapters).as_posix(): digest(p)
                                     for p in sorted(adapters.rglob('*')) if p.is_file()},
                        'binary_sha256': digest(binary), 'link_map_sha256': digest(link_map),
                        'artifacts': {p.name: digest(p) for p in sorted(fixtures.iterdir())},
                        'commands': commands, 'boundary': 'host standalone config; no device/install/start proof'}
        self.assertFalse(root.exists(), 'Ephemeral build/key directory must be removed')
        evidence['temporary_build_and_keys_removed'] = True
        print('CORE_RSA_EVIDENCE ' + json.dumps(evidence, sort_keys=True))


if __name__ == '__main__':
    unittest.main()
