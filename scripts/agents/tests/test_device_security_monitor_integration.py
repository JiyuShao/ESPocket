import unittest,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from scripts.agents.device import DeviceManager
class I(unittest.TestCase):
 def test_success_report_is_accepted_by_report_gate(self):
  lease={'identity':'A0:F2:62:E3:0B:68','restore_ok':False}
  report={'status':'PASS','device_identity':'A0:F2:62:E3:0B:68','security_bytes':20,'spi_attach_count':0,'geometry_count':0,'rdid_count':0,'ram_load_count':0,'stub_load_count':0,'collector_count':0,'hello_count':0,'rtc_rts_count':0,'restore_ok':False,'final_settings':'UNKNOWN'}
  DeviceManager._report(lease,'security-monitor',report,recovery=True)
 def test_identity_mismatch_rejected(self):
  from scripts.agents.device import WorkflowError
  with self.assertRaisesRegex(WorkflowError,'Hardware identity mismatch'):
   DeviceManager._report({'identity':'expected','restore_ok':False},'security-monitor',{'status':'PASS','device_identity':'other'},recovery=True)
class EnvPropagation(unittest.TestCase):
 def test_runner_uses_lease_identity_environment(self):
  import os,tempfile,subprocess,json
  root=ROOT/'scripts/agents'
  with tempfile.TemporaryDirectory() as d:
   identity={'usb_serial':'A0:F2:62:E3:0B:68'}
   env={**os.environ,'ESPOCKET_SECURITY_MONITOR_FAKE':'1','ESPOCKET_DEVICE_IDENTITY':json.dumps(identity)}
   p=subprocess.run([sys.executable,str(root/'security_monitor_runner.py'),'--test-only','--report',str(Path(d)/'r.json')],env=env,capture_output=True)
   self.assertEqual(p.returncode,0,p.stderr); report=json.loads((Path(d)/'r.json').read_text());self.assertEqual(report['device_identity'],identity)
   from scripts.agents.device import WorkflowError
   with self.assertRaisesRegex(WorkflowError,'Test-only'):
    DeviceManager._report({'identity':identity},'security-monitor',report,recovery=True)


class StageAdmission(unittest.TestCase):
 def test_recovery_stage_allowlist_contains_security_monitor(self):
  import inspect
  from scripts.agents import device
  self.assertIn('security-monitor', device.STAGES)
  self.assertIn('security-monitor', inspect.getsource(device.DeviceManager.run))


class StoreRecovery(unittest.TestCase):
 def test_real_store_recovery_attempt_records_security_monitor_and_holds_unknown(self):
  import tempfile,hashlib,subprocess,os,json,time
  from pathlib import Path
  from scripts.agents import device
  with tempfile.TemporaryDirectory() as td:
   root=Path(td); subprocess.run(['git','init','-q',str(root)],check=True); store=device.Store(root)
   with store.transaction() as db:
    store.put(db,'control','coordinator',{'owner':'main','generation':1});store.put(db,'control','budget',dict(workers=2,runtime_limit=9,cpu=2,memory_mb=512,disk_mb=512,builds=1,integration=1))
   def ref(n):
    p=root/n;p.write_text('{}\n');return {'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
   req={'purpose':'diagnostic','diagnostic_reason':'security monitor test','device_id':'board-01','identity':{'usb_serial':'unit-a'},'port':'/dev/offline-a','holder':'h','batch':'b','expected_image':'image-a','candidate':ref('c'),'profile':ref('p'),'data_conditions':{'mode':'preserve','backup':'b','rollback':'r'},'recovery_conditions':{'final_image':'image-a'}}
   mgr=device.DeviceManager(store,'main',1);lease=mgr.acquire(req);rp=root/'report.json';report={'status':'PASS','device_identity':req['identity'],'security_bytes':20,'spi_attach_count':0,'geometry_count':0,'rdid_count':0,'ram_load_count':0,'stub_load_count':0,'collector_count':0,'hello_count':0,'rtc_rts_count':0,'restore_ok':False,'final_settings':'UNKNOWN'}
   code="import os,json; r="+repr(report)+"; r['device_identity']=json.loads(os.environ['ESPOCKET_DEVICE_IDENTITY']); assert os.environ['ESPOCKET_DEVICE_PORT']=="+repr(req['port'])+"; open(os.environ['ESPOCKET_DEVICE_REPORT'],'x').write(json.dumps(r))"
   from unittest import mock
   stamp=mock.patch.object(device,'_process_stamp',return_value='test-stamp');stamp.start();self.addCleanup(stamp.stop)
   group=mock.patch.object(device,'_group_alive',return_value=False);group.start();self.addCleanup(group.stop)
   out=mgr.run('board-01',lease['token'],lease['generation'],[sys.executable,'-c',code],stage='security-monitor',report_path=rp,port_check=lambda _:None,recovery=True,confirmed_stopped=True)
   self.assertEqual(out['status'],'RECORDED'); self.assertEqual(out['report']['security_bytes'],20)
   retained=store.get('device','board-01')
   self.assertEqual(retained['state'],'recovery');self.assertFalse(retained['restore_ok'])
   self.assertEqual(retained['operation_id'],lease['operation_id'])
   self.assertEqual(store.get('operation',lease['operation_id'])['status'],'active')

if __name__=='__main__':unittest.main(verbosity=2)
