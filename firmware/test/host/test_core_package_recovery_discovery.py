"""Protected reboot recovery composed with complete Core discovery/package TUs.

Only System's registration boundary and host Storage/crypto are collaborators.
Each native attempt and the skip-recovery negative control remain in /tmp for
inspection, including failed runs. This is not System::init/Runtime or RSA proof.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
import zipfile

try:
    from . import test_runtime_package_admission as fixture
except ImportError:
    import test_runtime_package_admission as fixture

ROOT = Path(__file__).resolve().parents[3]

IMPL = r'''
#pragma once
#include <filesystem>
#include <set>
#include "brookesia/system_core/app/package.hpp"
namespace esp_brookesia::system::core {
inline constexpr const char *APP_MANIFEST_FILE = "manifest.json";
struct System {
 std::vector<AppManifest> registered;
 std::function<void(const AppManifest&)> observe;
 std::expected<unsigned,std::string> install_runtime_app(const AppManifest&m) {
  observe(m); registered.push_back(m);return registered.size();
 }
 struct Impl {
  System& owner_;
  RuntimePackagePolicy package_policy_;
  std::string system_type_="espocket";
  std::set<std::string> manifest_id_to_app_;
  std::filesystem::path root;
  std::vector<std::filesystem::path> get_app_scan_roots(){return {root};}
  std::expected<void,std::string> install_unpacked_apps();
 };
};
}
'''

HARNESS = r'''
#include <cassert>
#include <iostream>
#include <boost/json/src.hpp>
#include "mbedtls/md.h"
#include "private/system/impl.hpp"
#include "private/app/package_validation.hpp"
#include "brookesia/system_core/package.hpp"
#include "brookesia/service_helper/system/storage.hpp"
namespace esp_brookesia::system::core {
std::expected<void,std::string> verify_app_package_release_bytes(
 const std::vector<uint8_t>&,const AppPackageReleaseVerifyOptions&){
 return std::unexpected("unused rejecting release verifier");
}
}
using namespace esp_brookesia::system::core;
using Storage=esp_brookesia::service::helper::Storage;
namespace fs=std::filesystem;
std::string read(const fs::path&p){auto r=Storage::fs_read_text(p.string(),0);assert(r);return *r;}
void require(std::expected<void,std::string> r){if(!r)std::cerr<<r.error()<<'\n';assert(r);}
void put(const fs::path&p,const std::string&text){require(Storage::fs_mkdir(p.parent_path().string(),0));require(Storage::fs_write_text(p.string(),text,0));}
void install(const fs::path&archive,const fs::path&parent,RuntimePackagePolicy&p,bool sealed=true){
 auto admitted=inspect_runtime_package(archive.string(),"espocket",p);assert(admitted);
 auto unpacked=unpack_app_package_to(archive.string(),parent.string(),"espocket");assert(unpacked);
 auto dir=parent/admitted->manifest.id;
 put(dir/".brookesia-package.bpk",read(archive));
 require(write_runtime_package_receipt(dir.string(),*admitted,p));
 require(commit_runtime_package_receipt(dir.string()));
 put(dir/"data/private","private-"+admitted->manifest.version);
 auto verified=validate_installed_runtime_package(dir.string(),"espocket",p,false);assert(verified);
 if(!sealed)return;
 assert(fs::exists(dir/".brookesia-verified.json"));
 // Independently check the real validation owner's authenticated seal.
 auto seal=boost::json::parse(read(dir/".brookesia-verified.json")).as_object();
 auto mac=std::string(seal.at("mac").as_string());seal.erase("mac");
 auto key=std::string(Storage::kv_values.at("seal_key").as_string());
 auto text=boost::json::serialize(seal);unsigned char bytes[32];
 assert(!host_hmac(reinterpret_cast<const unsigned char*>(key.data()),key.size(),reinterpret_cast<const unsigned char*>(text.data()),text.size(),bytes));
 constexpr char hex[]="0123456789abcdef";std::string expected;
 for(auto b:bytes){expected+=hex[b>>4];expected+=hex[b&15];}assert(mac==expected);
}
void interrupted_backup(const fs::path&attempt,const fs::path&root,RuntimePackagePolicy&p){
 install(attempt/"v1.bpk",root,p);
 auto current=root/"test.game",backup=root/".rollback/test.game";
 // Retain the original owner's authentic pre-interruption record as a snapshot.
 // Guarded rename invalidates the active source seal; hidden rollback validation
 // deliberately performs full receipt/content validation rather than seal reuse.
 auto seal=read(current/".brookesia-verified.json");
 require(Storage::fs_mkdir(backup.parent_path().string(),0));
 require(Storage::fs_rename(current.string(),backup.string(),0));
 put(backup/".brookesia-verified.json",seal);
 assert(validate_installed_runtime_package(backup.string(),"espocket",p,false));
}
// Remove faults execute the same complete recovery/discovery TUs as the original
// controls. The Storage collaborator fails one exact path before filesystem removal.
std::map<std::string,std::string> preserved_files(const fs::path&root){
 std::map<std::string,std::string> files;
 if(!fs::exists(root))return files;
 for(const auto&entry:fs::recursive_directory_iterator(root)){
  if(!entry.is_regular_file())continue;
  auto name=entry.path().filename().string();
  // The real write guard invalidates authentication metadata BEFORE the failed
  // mutation. Content/receipt/private data must survive; an old seal need not.
  if(name==".brookesia-verified.json" || name==".brookesia-verified.pending")continue;
  files.emplace(fs::relative(entry.path(),root).generic_string(),read(entry.path()));
 }
 return files;
}
int remove_failure_control(const fs::path&attempt,std::string mode){
 const bool retry=mode.ends_with("-retry");
 const auto kind=retry?mode.substr(0,mode.size()-6):mode;
 const bool restore=kind=="remove-restore";
 const bool committed=kind=="remove-committed" || kind=="remove-installing-committed";
 const bool orphan=kind=="remove-orphan";
 const bool installing=kind=="remove-installing" || kind=="remove-installing-committed";
 assert(restore || committed || orphan || installing);
 const auto root=attempt/"apps",current=root/"test.game",backup=root/".rollback/test.game";
 const auto stable=root/"stable.app",residual=root/".installing",hidden=root/".hidden/hidden.app";
 fs::create_directories(root);
 System owner;System::Impl impl{owner};impl.root=root;
 auto&p=impl.package_policy_;p.enforce=true;p.reuse_verified_installations=true;
 p.developer_enabled=[]{return true;};p.platform_baseline="protected-recovery-discovery";
 if(retry)Storage::kv_values=boost::json::parse(read(attempt/"kv.json")).as_object();
 require(initialize_runtime_package_validation(p,{root.string()}));
 if(!retry){
  detail::PackageMutationScope scope(p);
  if(restore || committed)interrupted_backup(attempt,root,p);
  if(committed)install(attempt/"v2.bpk",root,p);
  else if(restore || orphan){
   if(orphan)install(attempt/"stable.bpk",root,p);
   auto unpacked=unpack_app_package_to((attempt/"v2.bpk").string(),root.string(),"espocket");assert(unpacked);
   put(current/".brookesia-install.pending","{}");
   put(current/"data/private","uncommitted-private");
  }else install(attempt/"stable.bpk",root,p);
  put(residual/"candidate/manifest.json","{}");
  put(residual/"candidate/data/private","residual-private");
  install(attempt/"hidden.bpk",root/".hidden",p,false);
 }
 p.validation_state.reset();require(initialize_runtime_package_validation(p,{root.string()}));
 assert(esp_brookesia::service::storage_guard);
 assert(!Storage::fs_write_text((residual/"candidate/manifest.json").string(),"forbidden",0));
 const auto trusted=restore?backup:committed?current:stable;
 const auto trusted_before=preserved_files(trusted),hidden_before=preserved_files(hidden);
 const auto backup_before=preserved_files(backup),current_before=preserved_files(current);
 const auto residual_before=preserved_files(residual);
 assert(!trusted_before.empty() && !hidden_before.empty());
 const auto target=installing?residual:kind=="remove-committed"?backup:current;
 if(!retry)Storage::fail_remove_to=target.string();
 Storage::effects.clear();
 const auto expected_id=(restore || committed)?"test.game":"stable.app";
 const auto expected_version=committed?"2.0.0":"1.0.0";
 owner.observe=[&](const AppManifest&m){
  Storage::effects.push_back("register:"+m.id+":"+m.version);
  assert(retry); // All failed recovery paths abort this scan root before discovery.
  assert(!fs::exists(backup));assert(!fs::exists(residual));
  assert(m.id==expected_id && m.version==expected_version);
  assert(m.app_path==(root/m.id).string());
  assert(read(fs::path(m.app_path)/"data/private")=="private-"+m.version);
  assert(fs::exists(fs::path(m.app_path)/".brookesia-install.json"));
  assert(!fs::exists(fs::path(m.app_path)/".brookesia-install.pending"));
  if(orphan)assert(!fs::exists(current));
 };
 auto result=impl.install_unpacked_apps();
 auto has=[&](const std::string&e){return std::find(Storage::effects.begin(),Storage::effects.end(),e)!=Storage::effects.end();};
 if(!retry){
  assert(!result && result.error()=="injected remove failure");
  assert(owner.registered.empty());assert(has("remove-failed:"+target.string()));
  assert(!has("remove:"+target.string()));assert(fs::exists(target));
  assert(preserved_files(trusted)==trusted_before);
  assert(preserved_files(hidden)==hidden_before);
  assert(preserved_files(residual)==residual_before);
  assert(fs::exists(trusted/".brookesia-install.json"));
  assert(read(trusted/"data/private")=="private-"+std::string(restore?"1.0.0":expected_version));
  assert(validate_installed_runtime_package(trusted.string(),"espocket",p,false));
  if(restore || kind=="remove-committed"){
   assert(preserved_files(backup)==backup_before);
   assert(preserved_files(current)==current_before);
  }
  if(restore || orphan){
   assert(!validate_installed_runtime_package(current.string(),"espocket",p,false));
   assert(read(current/"data/private")=="uncommitted-private");
   assert(fs::exists(current/".brookesia-install.pending"));
  }
  if(kind=="remove-installing-committed"){
   // Earlier successful backup cleanup is committed before the later residual
   // failure; demanding the obsolete backup survive here would invent a contract.
   assert(!fs::exists(backup));assert(has("remove:"+backup.string()));
  }
  require(Storage::fs_write_text((attempt/"kv.json").string(),boost::json::serialize(Storage::kv_values),0));
 }else{
  if(!result)std::cerr<<result.error()<<'\n';assert(result);
  assert(owner.registered.size()==1);
  assert(has("remove:"+target.string()));
  assert(preserved_files(root/expected_id)==trusted_before);
  assert(preserved_files(hidden)==hidden_before);
  assert(!fs::exists(backup) && !fs::exists(residual));
  if(restore)assert(has("rename:"+backup.string()+"->"+current.string()));
 }
 boost::json::array effects;for(const auto&e:Storage::effects)effects.push_back(boost::json::value(e));
 std::cout<<boost::json::serialize(boost::json::object{{"mode",mode},{"registered",owner.registered.size()},
  {"outcome",retry?"recovered":"expected_remove_failure"},{"effects",effects}})<<'\n';
 esp_brookesia::service::storage_guard={};esp_brookesia::service::kv_guard={};
 return 0;
}

int main(int argc,char**argv){
 assert(argc==3);fs::path attempt=argv[1];std::string mode=argv[2];
 if(mode.starts_with("remove-"))return remove_failure_control(attempt,mode);
 const auto root=attempt/"apps",current=root/"test.game",backup=root/".rollback/test.game";
 fs::create_directories(root);
 System owner;System::Impl impl{owner};impl.root=root;
 auto &p=impl.package_policy_;p.enforce=true;p.reuse_verified_installations=true;
 p.developer_enabled=[]{return true;};p.platform_baseline="protected-recovery-discovery";
 if(mode=="retry")Storage::kv_values=boost::json::parse(read(attempt/"kv.json")).as_object();
 // Install the real guard before creating any interrupted transaction content.
 require(initialize_runtime_package_validation(p,{root.string()}));
 if(mode!="retry"){
  detail::PackageMutationScope scope(p);
  if(mode=="restore" || mode=="fault"){
   interrupted_backup(attempt,root,p);
   auto unpacked=unpack_app_package_to((attempt/"v2.bpk").string(),root.string(),"espocket");assert(unpacked);
   put(current/".brookesia-install.pending","{}");
  }else if(mode=="committed"){
   interrupted_backup(attempt,root,p);install(attempt/"v2.bpk",root,p);
  }else{
   assert(mode=="orphan");install(attempt/"stable.bpk",root,p);
   auto unpacked=unpack_app_package_to((attempt/"v2.bpk").string(),root.string(),"espocket");assert(unpacked);
   put(current/".brookesia-install.pending","{}");
  }
  put(root/".installing/candidate/manifest.json","{}");
  // A fully valid hidden package must never become a registration candidate.
  install(attempt/"hidden.bpk",root/".hidden",p,false);
 }
 // Same policy and guard owner, cold state simulating a reboot.
 p.validation_state.reset();require(initialize_runtime_package_validation(p,{root.string()}));
 assert(esp_brookesia::service::storage_guard);
 assert(!Storage::fs_write_text((root/".installing/candidate/manifest.json").string(),"forbidden",0));
 if(mode=="restore" || mode=="fault" || mode=="retry"){
  auto stale=validate_installed_runtime_package(current.string(),"espocket",p,false);
  assert(!stale);
  if(mode!="retry")assert(stale.error()=="package_receipt_missing" || stale.error()=="package_transaction_pending");
 }
 Storage::effects.clear();
 if(mode=="fault")Storage::fail_rename_to=current.string();
 owner.observe=[&](const AppManifest&m){
  Storage::effects.push_back("register:"+m.id+":"+m.version);
  assert(!fs::exists(backup));assert(!fs::exists(root/".installing"));
  assert(m.id==(mode=="orphan"?"stable.app":"test.game"));
  assert(m.version==(mode=="committed"?"2.0.0":"1.0.0"));
  assert(m.app_path==(root/m.id).string());
  assert(read(fs::path(m.app_path)/"data/private")=="private-"+m.version);
  assert(fs::exists(fs::path(m.app_path)/".brookesia-install.json"));
  assert(!fs::exists(fs::path(m.app_path)/".brookesia-install.pending"));
  if(mode=="orphan")assert(!fs::exists(current));
 };
 auto result=impl.install_unpacked_apps();
 if(mode=="fault"){
  assert(!result && result.error()=="injected rename failure");assert(owner.registered.empty());
  assert(read(backup/"data/private")=="private-1.0.0");
  assert(fs::exists(backup/".brookesia-install.json"));
  assert(!validate_installed_runtime_package(current.string(),"espocket",p,false));
  assert(fs::exists(root/".installing"));
  require(Storage::fs_write_text((attempt/"kv.json").string(),boost::json::serialize(Storage::kv_values),0));
 }else{
  if(!result)std::cerr<<result.error()<<'\n';assert(result);assert(owner.registered.size()==1);
  assert(!fs::exists(root/".installing"));
  auto has=[&](const std::string&effect){return std::find(Storage::effects.begin(),Storage::effects.end(),effect)!=Storage::effects.end();};
  if(mode=="restore" || mode=="retry")assert(has("rename:"+backup.string()+"->"+current.string()));
  if(mode=="committed")assert(has("remove:"+backup.string()));
  if(mode=="orphan")assert(has("remove:"+current.string()));
 }
 boost::json::array effects;for(const auto&e:Storage::effects)effects.push_back(boost::json::value(e));
 std::cout<<boost::json::serialize(boost::json::object{{"mode",mode},{"registered",owner.registered.size()},{"effects",effects}})<<'\n';
 esp_brookesia::service::storage_guard={};esp_brookesia::service::kv_guard={};
}
'''


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(path):
    return {str(p.relative_to(path)): digest(p) for p in sorted(path.rglob('*')) if p.is_file()}


def run(argv, directory, label, records, timeout=180):
    """Bound and reap the entire native process group, preserving original logs."""
    environment = {'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'LC_ALL': 'C',
                   'TMPDIR': tempfile.gettempdir()}
    stdout, stderr = directory/(label+'.stdout'), directory/(label+'.stderr')
    with stdout.open('wb') as out, stderr.open('wb') as err:
        process = subprocess.Popen(argv, cwd=directory, env=environment,
                                   stdout=out, stderr=err, start_new_session=True)
        timed_out = False
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGKILL)
            code = process.wait()
    record = {'argv': list(map(str, argv)), 'cwd': str(directory), 'environment': environment,
              'exit_code': code, 'timeout_seconds': timeout, 'timed_out': timed_out,
              'stdout': str(stdout), 'stdout_sha256': digest(stdout),
              'stderr': str(stderr), 'stderr_sha256': digest(stderr), 'reaped': True}
    records.append(record)
    (directory/'commands.json').write_text(json.dumps(records, indent=2)+'\n')
    return record


class ProtectedRecoveryDiscoveryTest(unittest.TestCase):
    def test_protected_recovery_precedes_discovery(self):
        sys.path.insert(0, str(ROOT/'scripts/firmware'))
        from prepare_patched_component import prepare
        attempt = Path(tempfile.mkdtemp(prefix='espocket-protected-recovery-discovery-'))
        self.addCleanup(lambda: print('Retained protected recovery evidence: '+str(attempt)))
        manifest = ROOT/'firmware/patches/espressif__brookesia_system_core/0.8.4/manifest.json'
        raw = ROOT/'firmware/managed_components/espressif__brookesia_system_core'
        shutil.copytree(raw, attempt/'raw')
        shutil.copytree(manifest.parent, attempt/'patches')
        core = prepare(attempt/'raw', attempt/'patches/manifest.json', attempt/'core')
        self.assertEqual(inventory(core), json.loads(manifest.read_text())['patched_files'])
        shutil.copy2(__file__, attempt/'test_source.py')
        shutil.copy2(fixture.__file__, attempt/'admission_collaborators.py')
        shutil.copy2(ROOT/'scripts/firmware/prepare_patched_component.py', attempt/'prepare_source.py')
        stubs = attempt/'stubs'
        def write(name, text):
            path=stubs/name;path.parent.mkdir(parents=True, exist_ok=True);path.write_text(text)
        write('brookesia/system_core/app/types.hpp', fixture.TYPES)
        write('brookesia/runtime_manager/types.hpp', '#pragma once\n#include "brookesia/system_core/app/types.hpp"\n')
        write('brookesia/system_core/macro_configs.h', '#pragma once\n#define BROOKESIA_SYSTEM_CORE_SYSTEM_ENABLE_DEBUG_LOG 0\n')
        write('private/utils.hpp', '#pragma once\n#define BROOKESIA_LOG_TRACE_GUARD(...)\n#define BROOKESIA_LOGD(...)\n#define BROOKESIA_LOGW(...)\n#define BROOKESIA_LOGI(...)\n')
        write('private/app/service_requirement.hpp', '#pragma once\nnamespace esp_brookesia::system::core::detail { inline std::expected<int,std::string> parse_service_version(const std::string&s){return s.empty()?std::expected<int,std::string>(std::unexpected("empty")):0;} }\n')
        write('private/system/impl.hpp', IMPL)
        write('brookesia/service_manager/common.hpp', fixture.CALL_CONTEXT)
        write('brookesia/service_storage.hpp', fixture.STORAGE_GUARD)
        storage = fixture.STORAGE.replace('static inline unsigned directory_scans=0,binary_reads=0;',
                                         'static inline std::vector<std::string> effects;\n static inline unsigned directory_scans=0,binary_reads=0;')
        storage = storage.replace('std::filesystem::remove_all(p,ec);', 'std::filesystem::remove_all(p,ec);if(!ec)effects.push_back("remove:"+p);')
        storage = storage.replace('std::filesystem::rename(a,b,ec);', 'std::filesystem::rename(a,b,ec);if(!ec)effects.push_back("rename:"+a+"->"+b);')
        remove_failure = 'if(p==fail_remove_to)return std::unexpected("injected remove failure");'
        self.assertEqual(storage.count(remove_failure), 1)
        storage = storage.replace(remove_failure, 'if(p==fail_remove_to){effects.push_back("remove-failed:"+p);return std::unexpected("injected remove failure");}')
        self.assertIn('effects.push_back("rename:', storage)
        write('brookesia/service_helper/system/storage.hpp', storage)
        if sys.platform == 'darwin':
            crypto = '#include <CommonCrypto/CommonDigest.h>\n#include <CommonCrypto/CommonHMAC.h>\ninline int host_hmac(const unsigned char*k,size_t kl,const unsigned char*p,size_t n,unsigned char*out){CCHmac(kCCHmacAlgSHA256,k,kl,p,n,out);return 0;}\ninline int host_sha256(const unsigned char*p,size_t n,unsigned char*out){return CC_SHA256(p,n,out)?0:-1;}\n'
            crypto_flags = []
        else:
            crypto = '#include <openssl/sha.h>\n#include <openssl/hmac.h>\ninline int host_hmac(const unsigned char*k,size_t kl,const unsigned char*p,size_t n,unsigned char*out){return HMAC(EVP_sha256(),k,kl,p,n,out,nullptr)?0:-1;}\ninline int host_sha256(const unsigned char*p,size_t n,unsigned char*out){return SHA256(p,n,out)?0:-1;}\n'
            crypto_flags = ['-lcrypto']
        write('mbedtls/md.h', '#pragma once\n'+crypto+'inline constexpr int MBEDTLS_MD_SHA256=1;\ninline const int*mbedtls_md_info_from_type(int){return &MBEDTLS_MD_SHA256;}\ninline int mbedtls_md(const int*,const unsigned char*p,size_t n,unsigned char*out){return host_sha256(p,n,out);}\ninline int mbedtls_md_hmac(const int*,const unsigned char*k,size_t kl,const unsigned char*p,size_t n,unsigned char*out){return host_hmac(k,kl,p,n,out);}\n')
        write('esp_random.h', '#pragma once\n#include <random>\ninline void esp_fill_random(void*p,size_t n){std::random_device r;auto bytes=static_cast<unsigned char*>(p);while(n--)*bytes++=static_cast<unsigned char>(r());}\n')
        harness = attempt/'harness.cpp';harness.write_text(HARNESS)
        seed = attempt/'seed';seed.mkdir()
        for name, identity, version in [('v1','test.game','1.0.0'), ('v2','test.game','2.0.0'),
                                        ('stable','stable.app','1.0.0'), ('hidden','hidden.app','1.0.0')]:
            with zipfile.ZipFile(seed/(name+'.bpk'), 'w', zipfile.ZIP_DEFLATED) as archive:
                archive.writestr('manifest.json', json.dumps({'package': {'id':identity,'version':version,'systems':['espocket']}, 'runtime':{'type':'JavaScript','entry':'app/app.js','resource_dir':'res'}}))
                archive.writestr('app/app.js', 'export function on_start() {}')
                archive.writestr('res/profile.json', json.dumps({'root':'root.json','screen_flows':[{'screen_flow':'main','layer':'AppDefault'}]}))
                archive.writestr('res/root.json','{}')
        boost = ROOT/'firmware/managed_components/espressif__esp-boost/src'
        records = []
        report = {'raw':inventory(attempt/'raw'), 'patches':inventory(attempt/'patches'),
                  'prepared':inventory(core), 'stubs':inventory(stubs), 'boost':inventory(boost),
                  'harness_sha256':digest(harness), 'commands':records,
                  'limits':['Registration seam, not full Runtime/System::init.', 'Unsigned developer packages; host SHA256/HMAC, not RSA or device proof.']}
        report_path=attempt/'report.json'
        def save():
            report_path.write_text(json.dumps(report, indent=2)+'\n')
        save()
        sources = [core/'src/app'/name for name in ('package_scan.cpp','package.cpp','package_validation.cpp')]
        binary = attempt/'production'
        command = [os.environ.get('CXX','clang++'),'-std=c++23','-DESP_PLATFORM','-DBOOST_NO_USER_CONFIG',
                   '-I'+str(stubs),'-I'+str(core/'include'),'-I'+str(core/'src'),'-I'+str(boost),
                   *map(str,sources),str(harness),'-lz',*crypto_flags,'-o',str(binary)]
        compiled=run(command,attempt,'compile-production',records);save()
        self.assertEqual(compiled['exit_code'],0,Path(compiled['stderr']).read_text()[-12000:])
        report['production_binary_sha256']=digest(binary);save()
        for mode in ('restore','fault','retry','committed','orphan'):
            case=attempt/mode
            shutil.copytree(attempt/'fault' if mode=='retry' else seed,case)
            result=run([str(binary),str(case),mode],attempt,'run-'+mode,records,30);save()
            self.assertEqual(result['exit_code'],0,mode+': '+Path(result['stderr']).read_text())
        # New controls preserve each failed filesystem/KV state and retry it in a
        # separate process with the same real Core methods and a cleared fault.
        remove_modes = ('remove-restore', 'remove-committed', 'remove-orphan',
                        'remove-installing', 'remove-installing-committed')
        report['remove_controls'] = []
        for mode in remove_modes:
            failed_case = attempt/mode
            shutil.copytree(seed, failed_case)
            result = run([str(binary), str(failed_case), mode], attempt, 'run-'+mode, records, 30)
            save()
            self.assertEqual(result['exit_code'], 0, mode+': '+Path(result['stderr']).read_text())
            observed = json.loads(Path(result['stdout']).read_text())
            self.assertEqual(observed['outcome'], 'expected_remove_failure')
            self.assertEqual(observed['registered'], 0)
            failed_inventory = inventory(failed_case)
            retry_case = attempt/(mode+'-retry')
            shutil.copytree(failed_case, retry_case)
            self.assertEqual(inventory(retry_case), failed_inventory)
            result = run([str(binary), str(retry_case), mode+'-retry'], attempt,
                         'run-'+mode+'-retry', records, 30)
            save()
            self.assertEqual(result['exit_code'], 0, mode+' retry: '+Path(result['stderr']).read_text())
            recovered = json.loads(Path(result['stdout']).read_text())
            self.assertEqual(recovered['outcome'], 'recovered')
            self.assertEqual(recovered['registered'], 1)
            self.assertEqual(inventory(failed_case), failed_inventory)
            report['remove_controls'].append({'mode': mode, 'failed_state': failed_inventory,
                                              'failure': observed, 'retry': recovered,
                                              'failed_attempt_preserved': True})
            save()
        # Only this isolated copy drops recovery; the three production TUs stay intact.
        mutant=attempt/'mutant';mutant.mkdir()
        scan=sources[0].read_text()
        needle='auto recovered = recover_runtime_package_updates(root, system_type_, package_policy_);'
        self.assertEqual(scan.count(needle),1)
        mutant_scan=mutant/'package_scan.cpp'
        mutant_scan.write_text(scan.replace(needle,'auto recovered = std::expected<void, std::string>{};'))
        mutant_binary=mutant/'skip-recovery'
        mutant_command=[str(mutant_scan) if arg==str(sources[0]) else str(mutant_binary) if arg==str(binary) else arg for arg in command]
        compiled=run(mutant_command,attempt,'compile-mutant',records);save()
        self.assertEqual(compiled['exit_code'],0,Path(compiled['stderr']).read_text()[-12000:])
        report['mutant_binary_sha256']=digest(mutant_binary)
        report['mutant_scan_sha256']=digest(mutant_scan);save()
        for mode in ('restore','fault','committed','orphan'):
            case=mutant/mode;shutil.copytree(seed,case)
            result=run([str(mutant_binary),str(case),mode],attempt,'mutant-'+mode,records,30);save()
            self.assertNotEqual(result['exit_code'],0,mode+' negative control survived')
            self.assertFalse(result['timed_out'],mode+' mutant timed out instead of failing an oracle')
            self.assertIn('Assertion',Path(result['stderr']).read_text(),mode+' did not fail an assertion')
        for mode in remove_modes:
            case = mutant/mode
            shutil.copytree(seed, case)
            result = run([str(mutant_binary), str(case), mode], attempt, 'mutant-'+mode, records, 30)
            save()
            self.assertNotEqual(result['exit_code'], 0, mode+' skip-recovery control survived')
            self.assertFalse(result['timed_out'])
            self.assertIn('Assertion', Path(result['stderr']).read_text())
        self.assertEqual(inventory(core),report['prepared'])
        report['result']='PASS: original recovery/discovery, remove failures/retries and skip-recovery controls';save()
