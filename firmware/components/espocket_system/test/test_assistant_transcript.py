"""Verify bounded text-only persistence never restores live session authority."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[4]
class AssistantTranscriptTest(unittest.TestCase):
    def test_roundtrip_limits_and_authority_non_restoration(self):
        owner=ROOT/'firmware/components/espocket_system'
        with tempfile.TemporaryDirectory(prefix='assistant-transcript-') as directory:
            temp=Path(directory)
            (temp/'boost.cpp').write_text('#include <boost/json/src.hpp>\n')
            subprocess.run([os.environ.get('CXX','clang++'),'-std=c++23','-DBOOST_NO_USER_CONFIG',
                '-I',str(owner/'include'),'-I',str(ROOT/'firmware/managed_components/espressif__esp-boost/src'),
                str(owner/'src/assistant_transcript.cpp'),str(owner/'test/test_assistant_transcript.cpp'),
                str(temp/'boost.cpp'),'-o',str(temp/'test')],check=True)
            subprocess.run([str(temp/'test')],check=True,timeout=10)
