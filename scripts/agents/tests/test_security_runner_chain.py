import unittest,tempfile,json,sys
from unittest import mock
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent));import security_monitor_runner as r
class RPC:
 def __init__(self):self.syncs=0;self.ops=[]
 def sync(self):self.syncs+=1
 def command(self,op,**kw):self.ops.append((op,kw));return 0,b'X'*20,b''
class T(unittest.TestCase):
 def setUp(self):
  env=mock.patch.dict('os.environ',{'ESPOCKET_DEVICE_IDENTITY':json.dumps({'usb_serial':'offline-unit'})})
  env.start();self.addCleanup(env.stop)
 def test_one_sync_one_query_and_close(self):
  q=RPC(); closes=[]
  with tempfile.NamedTemporaryFile() as f:
   out=r.run(None,q,lambda:(closes.append(1) or True),f.name); self.assertEqual(out['security_bytes'],20);self.assertEqual(q.syncs,1);self.assertEqual(len(q.ops),1);self.assertEqual(q.ops[0][0],20);self.assertEqual(closes,[1])
 def test_query_exception_still_closes_and_zero_followups(self):
  q=RPC();q.command=lambda *a,**k: (_ for _ in ()).throw(RuntimeError('bad'))
  with tempfile.NamedTemporaryFile() as f:
   out=r.run(None,q,lambda:True,f.name);self.assertEqual(out['status'],'FAIL');self.assertIn(out['cleanup_status'],('CLOSED','HOLD'));self.assertEqual(out['stub_load_count'],0)
if __name__=='__main__':unittest.main(verbosity=2)
