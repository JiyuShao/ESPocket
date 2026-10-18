"""Kconfig n is omitted, so the ESP port must not fall back to external stacks."""
from pathlib import Path
import subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts/firmware'))
from prepare_patched_component import prepare
COMPONENT='espressif__brookesia_emulation_nes'

def exercise(component):
    header=component/'include/brookesia/emulation_nes/macro_configs.h'
    with tempfile.TemporaryDirectory(prefix='nes-config-') as temp:
        p=Path(temp)/'probe.cpp'
        p.write_text('#include "'+str(header)+'"\nstatic_assert(BROOKESIA_EMULATION_NES_WORKER_STACK_IN_EXT == EXPECTED_STACK);\nint main(){}\n')
        for flags,expected in [(['-DESP_PLATFORM'],0),(['-DESP_PLATFORM','-DCONFIG_BROOKESIA_EMULATION_NES_WORKER_STACK_IN_EXT=1'],1),([],1),(['-DESP_PLATFORM','-DBROOKESIA_EMULATION_NES_WORKER_STACK_IN_EXT=0'],0)]:
            subprocess.run(['c++','-std=c++17','-DBROOKESIA_EMULATION_NES_ENABLE_WORKER=1',*flags,'-DEXPECTED_STACK='+str(expected),'-fsyntax-only',str(p)],check=True,capture_output=True,text=True)

class NesWorkerConfigTest(unittest.TestCase):
    def test_original_silently_enables_psram_for_kconfig_n(self):
        with self.assertRaises(subprocess.CalledProcessError) as failure:exercise(ROOT/'firmware/managed_components'/COMPONENT)
        self.assertIn('static assertion failed',failure.exception.stderr)
    def test_patched_esp_n_y_portable_default_and_explicit_override(self):
        with tempfile.TemporaryDirectory(prefix='nes-config-patched-') as temp:
            exercise(prepare(ROOT/'firmware/managed_components'/COMPONENT,ROOT/'firmware/patches'/COMPONENT/'0.8.2/manifest.json',Path(temp)/'nes'))

if __name__=='__main__':unittest.main()
