import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
B={'task_id':'stub-backup-once-20261107-f31185aa','device_id':'espocket-s3-a0f262e30b68','device_generation':12,'device_operation':'operation-2b02d9a639d747568943dd1ca4b20b57','token_sha256':'t'*64,'device_go':False}
R={'kind':'managed-security-monitor-v1','query_count':1,'close_count':1,'spi_attach_count':0,'geometry_count':0,'rdid_count':0,'ram_load_count':0,'stub_load_count':0,'collector_count':0,'hello_count':0,'rtc_rts_count':0}
class DeviceSecurityMonitorCLI(unittest.TestCase):
 def test_valid_descriptor_is_blocked_without_host_injection(self):
  with tempfile.TemporaryDirectory() as d:
   b=Path(d)/'b.json';r=Path(d)/'r.json';b.write_text(json.dumps(B));r.write_text(json.dumps(R))
   env={**__import__('os').environ,'ESPOCKET_SECURITY_MONITOR_FAKE':'1','ESPOCKET_DEVICE_IDENTITY':json.dumps({'usb_serial':'offline-unit'})}
   p=subprocess.run([sys.executable,'scripts/agents/security_monitor_runner.py','--report',str(Path(d)/'out.json'),'--test-only'],cwd=ROOT,text=True,capture_output=True,env=env)
   self.assertEqual(p.returncode,0,p.stderr);self.assertTrue(json.loads((Path(d)/'out.json').read_text())['test_only'])
 def test_followup_count_is_rejected(self):
  from scripts.agents.device import security_monitor_descriptor,WorkflowError
  bad=dict(R,rdid_count=1)
  with self.assertRaises(WorkflowError): security_monitor_descriptor(B,bad)
 def test_wrong_generation_is_rejected(self):
  from scripts.agents.device import security_monitor_descriptor,WorkflowError
  with self.assertRaises(WorkflowError): security_monitor_descriptor(dict(B,device_generation=11),R)
if __name__=='__main__': unittest.main(verbosity=2)
