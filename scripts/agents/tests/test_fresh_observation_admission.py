"""Recovery uses current process checks; self-declared observations cannot bypass them."""
from unittest import mock
import unittest

import test_device


device = test_device.device


class RecoveryAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_device.DeviceTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        self.lease = self.fixture.acquire()
        self.lease.update(state="recovery", command={"pgid": 2147483001})
        with self.fixture.store.transaction() as db:
            self.fixture.store.put(db, "device", self.lease["device_id"], self.lease)

    def prepare(self, confirmed=True):
        with self.fixture.store.transaction() as db:
            return self.fixture.manager._prepare_recovery(
                db, self.lease["device_id"], self.lease["token"], self.lease["generation"],
                confirmed_stopped=confirmed, stop_old=False)

    def assert_retained(self):
        self.assertEqual(self.fixture.store.get("device", self.lease["device_id"]), self.lease)
        self.assertEqual(self.fixture.store.get("operation", self.lease["operation_id"])["status"], "active")

    def test_confirmation_is_required_before_recovery(self):
        with self.assertRaisesRegex(device.WorkflowError, "Confirm old executors"):
            self.prepare(confirmed=False)
        self.assert_retained()

    def test_security_monitor_cannot_run_as_a_new_nonrecovery_command(self):
        with self.assertRaisesRegex(device.WorkflowError, "existing recovery lease"):
            self.fixture.manager.run(self.lease["device_id"], self.lease["token"], self.lease["generation"],
                                     ["must-not-run"], stage="security-monitor", report_path=self.fixture.root / "r.json")
        self.assert_retained()

    def test_live_group_is_rejected_without_sending_signals(self):
        with mock.patch.object(device, "_group_alive", return_value=True), \
                mock.patch.object(device, "_stop_group") as stop:
            with self.assertRaisesRegex(device.WorkflowError, "still active"):
                self.prepare()
            stop.assert_not_called()
        self.assert_retained()

    def test_unavailable_inspection_fails_closed_without_releasing_unknown(self):
        with mock.patch.object(device, "_group_alive", side_effect=device.WorkflowError("inspection unavailable")):
            with self.assertRaisesRegex(device.WorkflowError, "inspection unavailable"):
                self.prepare()
        self.assert_retained()

    def test_confirmed_absence_keeps_original_reservation_and_restore_target(self):
        with mock.patch.object(device, "_group_alive", return_value=False):
            recovered = self.prepare()
        for key in ("token", "generation", "operation_id", "recovery_conditions"):
            self.assertEqual(recovered[key], self.lease[key])
        self.assertEqual(recovered["state"], "recovery")
        self.assertFalse(recovered["restore_ok"])
        self.assert_retained()


if __name__ == "__main__":
    unittest.main()
