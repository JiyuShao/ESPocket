"""Compile the real CPU interpreter, verify section placement and run a ROM fragment."""
from pathlib import Path
import subprocess,tempfile,sys,re,unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"scripts/firmware"))
from prepare_patched_component import prepare
COMPONENT="espressif__brookesia_emulation_nes"

def exercise(component, enabled=True, check=True):
 with tempfile.TemporaryDirectory(prefix='nes-cpu-') as d:
  p=Path(d);c=component/'src/nofrendo'
  (p/'sdkconfig.h').write_text('#define CONFIG_BROOKESIA_EMULATION_NES_CPU_IN_IRAM 1\n' if enabled else '')
  section_name="__TEXT,nes_hot" if sys.platform=="darwin" else ".text.nes_hot"
  (p/"esp_attr.h").write_text('#define IRAM_ATTR __attribute__((section("'+section_name+'")))\n')
  flags=['cc','-std=gnu11','-O2','-DESP_PLATFORM','-I'+str(p),'-I'+str(c),'-I'+str(c/'nes')]
  subprocess.run([*flags,'-S',str(c/'nes/cpu.c'),'-o',str(p/'cpu.s')],check=True,capture_output=True,text=True)
  asm=(p/'cpu.s').read_text();prefix=asm[:re.search(r'^_?nes6502_execute:',asm,re.M).start()];section=prefix[prefix.rfind('.section'):].splitlines()[0]
  if check: assert ('nes_hot' in section)==enabled, section
  (p/'main.c').write_text('''#include "nes.h"
static uint8 ram[65536];
uint8 mem_getbyte(uint32 a){return ram[(uint16)a];}
uint32 mem_getword(uint32 a){return mem_getbyte(a)|(mem_getbyte(a+1)<<8);}
void mem_putbyte(uint32 a,uint8 v){ram[(uint16)a]=v;}
int main(void){uint8 *pages[MEM_PAGECOUNT];for(int i=0;i<MEM_PAGECOUNT;i++)pages[i]=ram;
uint8 program[]={0xa9,0x05,0x18,0x69,0x07,0x85,0x20,0xe6,0x20,0xa2,0x03,0xca,0xd0,0xfd,0x4c,0x0e,0x80};
memcpy(ram+0x8000,program,sizeof(program));ram[0xfffc]=0;ram[0xfffd]=0x80;
nes6502_t *cpu=nes6502_init(pages);nes6502_reset();int used=nes6502_execute(80);
assert(used>=80&&used<=82);assert(ram[0x20]==13&&cpu->a_reg==12&&cpu->x_reg==0);assert(cpu->pc_reg==0x800e);return 0;}
''')
  subprocess.run([*flags,str(c/'nes/cpu.c'),str(p/'main.c'),'-o',str(p/'test')],check=True,capture_output=True,text=True)
  subprocess.run([str(p/'test')],check=True,capture_output=True,text=True)
class NesCpuPlacementTest(unittest.TestCase):
 def test_original_ignores_iram_choice(self):
  with self.assertRaisesRegex(AssertionError,"section"):exercise(ROOT/'firmware/managed_components'/COMPONENT)
 def test_patched_iram_and_flash_execute_same_cpu_program(self):
  with tempfile.TemporaryDirectory(prefix='nes-iram-patched-') as temp:
   component=prepare(ROOT/'firmware/managed_components'/COMPONENT,ROOT/'firmware/patches'/COMPONENT/'0.8.2/manifest.json',Path(temp)/'nes')
   exercise(component,True);exercise(component,False)
if __name__=='__main__':unittest.main()
