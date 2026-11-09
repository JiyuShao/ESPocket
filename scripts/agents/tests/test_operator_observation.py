import hashlib, json, subprocess, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from device import DeviceManager, Store
import operator_observation
import control


class OperatorObservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.store = Store(self.root)
        with self.store.transaction() as db:
            self.store.put(db, "control", "coordinator", {"owner":"main", "generation":1})
            self.store.put(db, "control", "budget", {"workers":4,"runtime_limit":4,"cpu":4,"memory_mb":4096,"disk_mb":4096,"builds":1,"integration":1})
        self.manager = DeviceManager(self.store, "main", 1)
        for name in ("candidate", "profile"):
            p=self.root/(name+".json"); p.write_text("{}\n")
        ref=lambda name: {"path":str(self.root/(name+".json")),"sha256":hashlib.sha256((self.root/(name+".json")).read_bytes()).hexdigest()}
        self.lease=self.manager.acquire({"device_id":"board-01","identity":{"usb_serial":"unit-a"},"port":"/dev/offline-a","purpose":"diagnostic","diagnostic_reason":"fixture","holder":"test","batch":"batch","expected_image":"image-a","candidate":ref("candidate"),"profile":ref("profile"),"recovery_conditions":{"final_image":"image-a"}})
        with self.store.transaction() as db:
            attempt=self.store.save_record(db,"device_attempt","old-attempt",{"id":"old-attempt","status":"FAIL","cleanup_ok":True,"ended_at":"2026-01-01T00:00:00+00:00","process_group":42,"command":["old"]})
            self.lease.update(state="recovery",attempts=[attempt["id"]],command={"attempt":"old-attempt","manager_pid":41,"pgid":42,"argv":["old"],"stage":"monitor"})
            self.store.put(db,"device","board-01",self.lease)

    def tearDown(self): self.temp.cleanup()

    def test_bridge_blocks_without_real_native_report_marker(self):
        source=self.root/"read-thread.json"; source.write_text(json.dumps({"thread":{"id":"12345678-1234-1234-1234-123456789abc","hostId":"local","cwd":str(self.root),"status":{"type":"notLoaded"}},"turns":[{"id":"turn-1","status":"completed","startedAt":2,"completedAt":3,"items":[{"type":"commandExecution","status":"completed","exitCode":0,"output":{"text":"cleanup_ok=true"}}]}]}))
        ps=self.root/"ps.raw"; ps.write_text("ps\n"); lsof=self.root/"lsof.raw"; lsof.write_text("")
        native=self.root/"native.json"; report=self.root/"report.json"
        before=self.store.list("device")
        args=type("Args",(),dict(root=str(self.root),device_id="board-01",generation=1,operation_id=self.lease["operation_id"],attempt_id="old-attempt",operator_thread_id="12345678-1234-1234-1234-123456789abc",read_thread=str(source),ps=str(ps),lsof=str(lsof),native=str(native),report=str(report),reason="observed historical execution",known_descendant=[]))
        args.phase = "prepare"
        prepared = operator_observation.build(args)
        self.assertEqual(prepared["phase"], "provisional")
        args.phase = "finalize"
        with self.assertRaises(Exception): operator_observation.build(args)
        self.assertFalse(native.exists()); self.assertTrue(report.exists())
        self.assertEqual(self.store.list("device"),before)

    def test_bridge_rejects_wrong_operation(self):
        with self.assertRaises(Exception):
            operator_observation.build(type("Args",(),dict(root=str(self.root),device_id="board-01",generation=1,operation_id="wrong",attempt_id="old-attempt",operator_thread_id="t",read_thread=str(self.root/"missing"),ps=str(self.root/"missing"),lsof=str(self.root/"missing"),native=str(self.root/"n"),report=str(self.root/"r"),reason="x",known_descendant=[])))

    def test_not_loaded_completed_turn_is_accepted_only_with_real_marker(self):
        report = self.root / "operator-report.json"; report.write_text("{\"execution_closure\":\"unknown\"}\n")
        sha = hashlib.sha256(report.read_bytes()).hexdigest()
        native = self.root / "native.json"
        native.write_text(json.dumps({"schemaVersion":1,"observed_at":"2026-11-08T00:00:00+00:00",
            "snapshot":{"thread":{"id":"operator","hostId":"local","status":{"type":"notLoaded"}},
            "turns":[{"id":"turn","status":"completed","startedAt":2,"items":[{"type":"commandExecution","status":"completed","exitCode":0,"output":{"text":"ESPOCKET_DEVICE_UNKNOWN_OBSERVATION_SHA256="+sha+"\n"}}]}]}}))
        result = control.completed_device_observer(str(native), sha, "operator", at="2026-11-08T00:01:00+00:00")
        self.assertEqual(result["thread"]["status"]["type"], "notLoaded")

if __name__ == "__main__": unittest.main()
