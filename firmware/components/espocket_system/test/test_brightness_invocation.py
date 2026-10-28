"""Exercise real raw parsing, consent binding and adapter submission ordering."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[4]
class BrightnessInvocationTest(unittest.TestCase):
    def test_invocation_and_raw_protocol_arguments(self):
        component = ROOT / 'firmware/components/espocket_system'
        semantics = ROOT / 'firmware/components/espocket_semantics'
        boost = ROOT / 'firmware/managed_components/espressif__esp-boost/src'
        with tempfile.TemporaryDirectory(prefix='espocket-invocation-') as directory:
            temp = Path(directory)
            (temp/'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            binary = temp/'test'
            subprocess.run([os.environ.get('CXX','clang++'), '-std=c++23', '-pthread', '-DBOOST_NO_USER_CONFIG',
                '-I', str(component/'include'), '-I', str(semantics/'include'), '-I', str(boost),
                str(component/'src/brightness_invocation.cpp'), str(component/'src/brightness_tool.cpp'),
                str(semantics/'src/brightness.cpp'), str(component/'test/test_brightness_invocation.cpp'),
                str(temp/'boost.cpp'), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=15)
