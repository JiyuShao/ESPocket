import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent)); import security_monitor as sm

B={'task_id':sm.TASK,'device_id':sm.DEVICE,'device_generation':12,'device_operation':sm.OP,'token_sha256':'t'*64,'device_go':False}
class Monitor(unittest.TestCase):
 def test_unknown_is_monitor_only_and_no_followups(self):
  calls=[]
  r=sm.run(B,lambda d:b'X'*20,lambda:(calls.append('close') or True))
  self.assertEqual(r['status'],'MONITOR_ONLY_HOLD'); self.assertEqual(r['security_bytes'],20)
  for k in ('spi_attach_count','geometry_count','rdid_count','ram_load_count','stub_load_count','collector_count','hello_count','rtc_rts_count'): self.assertEqual(r[k],0)
  self.assertEqual(calls,['close'])
 def test_close_failure_is_hold(self):
  with self.assertRaises(sm.Refused): sm.run(B,lambda d:b'X'*20,lambda:False)
 def test_short_query_is_rejected_but_closed(self):
  calls=[]
  with self.assertRaises(sm.Refused): sm.run(B,lambda d:b'X',lambda:(calls.append('close') or True))
  self.assertEqual(calls,['close'])
 def test_cli_refuses_without_managed_injection(self):
  import tempfile, json
  with tempfile.NamedTemporaryFile('w') as f:
   json.dump(B,f); f.flush()
   with self.assertRaises(sm.Refused): sm.main(['--binding',f.name,'--report','/tmp/no'])
if __name__=='__main__': unittest.main(verbosity=2)
