"""Opt-in complete Product graph with actual BLE Profile/Endpoint/App owners.

Reuses the original full Product build/runner and all five original scenarios.
Only the extra crypto path provider is specialized: the original graph needs
mbedTLS, not the npm packager used by other Host tests.
"""
import os
import json
from pathlib import Path
import sys
import shutil
import hashlib
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(Path(__file__).parent))
import test_real_product_assembly_failure as original


class BleCompleteProductChainTest(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('ESPOCKET_BLE_COMPLETE_PRODUCT_RUN'),
                         'Requires separately admitted complete Product build budget')
    def test_complete_product_connected_home_launcher_restart(self):
        source=ROOT/'firmware/test/host/fixtures/ble_complete_product_chain'
        evidence=Path(os.environ['ESPOCKET_PRODUCT_ASSEMBLY_EVIDENCE_ROOT'])
        identity=hashlib.sha256(json.dumps(original.inventory(source),sort_keys=True).encode()).hexdigest()
        fixture=evidence/('ble-fixture-'+identity)
        if not fixture.exists():shutil.copytree(source,fixture)
        self.assertEqual(original.inventory(source),original.inventory(fixture))
        crypto=Path(os.environ['ESPOCKET_BLE_PRODUCT_CRYPTO']).resolve()
        lock=original.crypto_dependencies.load_lock(ROOT)
        original.crypto_dependencies.verify_files(crypto/'mbedtls',lock['crypto']['files'])
        old_provider=original.crypto_dependencies.verify_prepared
        old_fixture=os.environ.get('ESPOCKET_BLE_CHAIN_FIXTURE')
        try:
            original.crypto_dependencies.verify_prepared=lambda root:crypto
            os.environ['ESPOCKET_BLE_CHAIN_FIXTURE']=str(fixture)
            resume=os.environ.get('ESPOCKET_BLE_PRODUCT_RESUME_ATTEMPT')
            if resume:
                sys.path.insert(0,str(fixture))
                from replay import replay
                replay(self,original,Path(resume),fixture)
                return
            case=original.RealProductAssemblyFailureTest(
                'test_actual_product_assembly_unwinds_before_destruction')
            case.test_actual_product_assembly_unwinds_before_destruction()
            evidence=Path(os.environ['ESPOCKET_PRODUCT_ASSEMBLY_EVIDENCE_ROOT'])
            report=max(evidence.glob('espocket-real-product-assembly-*/report.json'),
                       key=lambda path:path.stat().st_mtime)
            result=json.loads(report.read_text())
            self.assertEqual(result['result'],'passed')
            normal=[command for command in result['commands']
                    if command['argv'][-1]=='normal']
            self.assertEqual(len(normal),1)
            output=Path(normal[0]['log']).read_text()
            self.assertIn('PASS BLE complete Product chain',output)
            self.assertIn('BLE_CHAIN distinct_Launcher',output)
        finally:
            original.crypto_dependencies.verify_files(crypto/'mbedtls',lock['crypto']['files'])
            original.crypto_dependencies.verify_prepared=old_provider
            if old_fixture is None:os.environ.pop('ESPOCKET_BLE_CHAIN_FIXTURE',None)
            else:os.environ['ESPOCKET_BLE_CHAIN_FIXTURE']=old_fixture
        original.crypto_dependencies.verify_files(crypto/'mbedtls',lock['crypto']['files'])


if __name__=='__main__':unittest.main()
