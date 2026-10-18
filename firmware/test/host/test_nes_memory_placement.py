"""Compile actual memory accessors and exercise handlers, mirrors and page edges."""
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare
COMPONENT = 'espressif__brookesia_emulation_nes'


def exercise(component, enabled=True):
    source = (component / 'src/nofrendo/nes/mem.c').read_text()
    methods = []
    for name in ('mem_getbyte', 'mem_putbyte', 'mem_getword'):
        match = re.search(r'^(?:NOFRENDO_IRAM_ATTR )?(?:uint8|uint32|void) ' + name + r'\(', source, re.M)
        start = match.start()
        end = source.index('\n}', start) + 2
        methods.append(source[start:end])
    code = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
using uint8=uint8_t;using uint32=uint32_t;
''' + ('#define NOFRENDO_IRAM_ATTR __attribute__((section("__TEXT,nes_hot")))\n' if sys.platform == 'darwin' and enabled else '#define NOFRENDO_IRAM_ATTR __attribute__((section(".text.nes_hot")))\n' if enabled else '#define NOFRENDO_IRAM_ATTR\n') + r'''
#define MEM_PAGESHIFT 11
#define MEM_PAGE_HAS_READ_HANDLER 1
#define MEM_PAGE_HAS_WRITE_HANDLER 2
#define MEM_PAGE_HAS_MEMORY 4
#define MESSAGE_DEBUG(...) ((void)0)
struct mem_read_handler_t{uint32 min_range,max_range;uint8(*handler)(uint32);};
struct mem_write_handler_t{uint32 min_range,max_range;void(*handler)(uint32,uint8);};
struct Memory{uint32 flags[32];uint8 *pages[32];mem_read_handler_t read_handlers[2];mem_write_handler_t write_handlers[2];}mem;
uint8 ram[65536];int reads=0,writes=0;
uint8 device_read(uint32 a){++reads;assert(a==0x4000);return 0x55;}
void device_write(uint32 a,uint8 v){++writes;assert(a==0x4000&&v==0x66);}
''' + '\n'.join(methods) + r'''
int main(){
 for(int i=0;i<32;++i){mem.flags[i]=MEM_PAGE_HAS_MEMORY;mem.pages[i]=ram;}
 mem.read_handlers[0]={0x4000,0x4000,device_read};
 mem.write_handlers[0]={0x4000,0x4000,device_write};
 mem.flags[8]|=MEM_PAGE_HAS_READ_HANDLER|MEM_PAGE_HAS_WRITE_HANDLER;
 mem_putbyte(0x1234,0xab);assert(mem_getbyte(0x1234)==0xab);
 ram[0x7ff]=0xcd;ram[0x800]=0xab;assert(mem_getword(0x7ff)==0xabcd);
 ram[0x4000]=0x11;assert(mem_getbyte(0x4000)==0x55&&reads==1);
 mem_putbyte(0x4000,0x66);assert(writes==1&&ram[0x4000]==0x11);
 mem.pages[1]=ram-0x800;ram[0]=0x33;assert(mem_getbyte(0x800)==0x33);
 mem_putbyte(0x800,0x77);assert(ram[0]==0x77);
 mem.flags[10]=0;assert(mem_getbyte(0x5000)==0xff);mem_putbyte(0x5000,0x66);assert(ram[0x5000]==0);
}
'''
    with tempfile.TemporaryDirectory(prefix='espocket-nes-memory-') as temp:
        p = Path(temp)
        (p / 'test.cpp').write_text(code)
        flags = [os.environ.get('CXX', 'clang++'), '-std=c++23', '-O1']
        subprocess.run([*flags, '-S', str(p / 'test.cpp'), '-o', str(p / 'test.s')], check=True, capture_output=True, text=True)
        asm = (p / 'test.s').read_text()
        for name in ('mem_getbyte', 'mem_putbyte', 'mem_getword'):
            match = re.search(r'^_?\w*' + name + r'\w*:', asm, re.M)
            prefix = asm[:match.start()]
            section = prefix[prefix.rfind('.section'):].splitlines()[0]
            assert ('nes_hot' in section) == enabled, f'{name} section: {section}'
        subprocess.run([*flags, str(p / 'test.cpp'), '-o', str(p / 'test')], check=True, capture_output=True, text=True)
        subprocess.run([str(p / 'test')], check=True, capture_output=True, text=True)


class NesMemoryPlacementTest(unittest.TestCase):
    def test_original_accessors_ignore_internal_instruction_ram(self):
        with self.assertRaisesRegex(AssertionError, 'section:'):
            exercise(ROOT / 'firmware/managed_components' / COMPONENT)

    def test_patched_flash_and_iram_preserve_memory_semantics(self):
        with tempfile.TemporaryDirectory(prefix='espocket-nes-memory-patched-') as temp:
            p = prepare(ROOT / 'firmware/managed_components' / COMPONENT,
                        ROOT / 'firmware/patches' / COMPONENT / '0.8.2/manifest.json',
                        Path(temp) / 'nes')
            exercise(p, True)
            exercise(p, False)


if __name__ == '__main__':
    unittest.main()
