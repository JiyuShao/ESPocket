import json,os,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parents[1]));import adapter
class FakePort:
 def __init__(self):self.is_open=False;self.dtr=False;self.rts=False;self.writes=[];self.lines=[]
 def open(self):self.is_open=True
 def close(self):self.is_open=False
 def fileno(self):return 42
 def write(self,b):self.writes.append(b);return len(b)
 def read(self,n):return b''
 def readline(self,n):return self.lines.pop(0) if self.lines else b''
 def setDTR(self,v):self.dtr=v
 def setRTS(self,v):self.rts=v
 @property
 def in_waiting(self):return 0
class C:
 def before(self,*a):pass
 def after(self,*a):pass
 def track(self,*a):pass
class T(unittest.TestCase):
 def test_gate_denies_null(self):
  with self.assertRaises(adapter.Refused):adapter.require_live_binding({'device_go':False},{},'x',{})
 def test_port_open_records_fixed_attrs(self):
  p=FakePort();events=[];cap=adapter.Capture(open('/tmp/rx','wb'),open('/tmp/tx','wb'),open('/tmp/events','wb'),C()); io=adapter.PortIO(p,cap,adapter.Clock(now=lambda:0,sleep=lambda x:None));io.open();self.assertTrue(p.is_open);self.assertEqual(io.fd,42);io.close()
 def test_hello_nonce_correlates(self):
  p=FakePort();clock=adapter.Clock(now=lambda:0,sleep=lambda x:None);events=[];cap=adapter.Capture(open('/tmp/rx2','wb'),open('/tmp/tx2','wb'),open('/tmp/e2','wb'),C());io=adapter.PortIO(p,cap,clock);io.open();rid=clock;hello=adapter.Hello(io,clock);seed=hello.seed+1;p.lines=[b'@ESPTEST '+json.dumps({'version':1,'request_id':seed,'ok':True,'image_identity':'dfe600f18','capabilities':['hello','snapshot','release']}).encode()+b'\n'];self.assertEqual(hello.once('dfe600f18')['request_id'],seed)
 def test_rtc_exit_refuses_bad_readback(self):
  class R:
   def write_reg(self,*a):return True
   def read_reg(self,*a):return -2
  p=FakePort();events=[];clock=adapter.Clock(now=lambda:0,sleep=lambda x:None);cap=adapter.Capture(open('/tmp/rx3','wb'),open('/tmp/tx3','wb'),open('/tmp/e3','wb'),C());io=adapter.PortIO(p,cap,clock);io.open()
  with self.assertRaises(adapter.Refused):adapter.checked_rtc_exit(R(),io,clock,events.append)
  self.assertFalse(any(x.get('step')=='rts' for x in events))
 def test_rpc_register_header_value_and_status(self):
  # Source contract: loader.command returns header val; data contains two status bytes.
  class R(adapter.RPC):
   def __init__(self):pass
   def command(self,*a,**k):return (0x12345678,b'\0\0',b'')
  r=R();self.assertEqual(r.read_reg(0x60002018,1),0x12345678)
  class Bad(R):
   def command(self,*a,**k):return (0,b'\x00\x01',b'')
  with self.assertRaises(adapter.Refused):Bad().read_reg(1,1)
 def test_cleanup_unknown(self):
  r=adapter.cleanup_report({},None,[],True,True,True);self.assertEqual(r['status'],'FAIL');self.assertFalse(r['restore_ok']);self.assertEqual(r['final_settings'],'UNKNOWN')
if __name__=='__main__':unittest.main(verbosity=2)
