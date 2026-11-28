"""Actual unmodified Core/Runtime/QuickJS entry regression before shared D."""
import hashlib,json,os,re,subprocess,unittest
from pathlib import Path
class SharedStartupDeadlineRed(unittest.TestCase):
 def test_actual_runtime_entry_exceeds_shared_deadline(self):
  output=Path(os.environ['ESPOCKET_RUNTIME_DEADLINE_RED_OUTPUT'])
  binary=Path('/private/tmp/espocket-02304-interrupt-feasibility-20261103/probe')
  argv=[str(binary),str(output),'400','lifecycle','0','busy','none']
  result=subprocess.run(argv,capture_output=True,text=True,timeout=10)
  (output/'baseline-red-child.stdout').write_text(result.stdout);(output/'baseline-red-child.stderr').write_text(result.stderr)
  (output/'baseline-red-child-receipt.json').write_text(json.dumps(dict(argv=argv,raw=result.returncode,waited=True,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),limitation='Existing complete actual Core/Runtime/QuickJS proof, no handler budget0; Host Shell/file transport boundaries, no physical timing claim.'),indent=2)+'\n')
  self.assertEqual(result.returncode,0,result.stderr)
  row=next(line for line in result.stdout.splitlines() if line.startswith('RESULT '))
  values=dict(re.findall(r'(\w+)=([^ ]+)',row))
  self.assertEqual(values['state'],'6','Shared startup D=100ms must fail this actual400ms JS entry, not commit Running')
  self.assertLess(float(values['elapsed_ms']),250)
if __name__=='__main__':unittest.main(verbosity=2)
