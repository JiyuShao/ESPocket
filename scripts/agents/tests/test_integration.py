"""Integration admission tests execute real Git and child processes, without IDF or hardware."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

# In the isolated feature branch state.py is supplied by the coordinating line.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import integration as flow
from state import Store, WorkflowError, git


class IntegrationTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.root = self.directory / "repo"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.root)], check=True)
        git(self.root, "config", "user.name", "Test")
        git(self.root, "config", "user.email", "test@example.invalid")
        for name, text in {
            ".gitignore": ".agent-runtime/\n__pycache__/\n",
            "code/value.txt": "baseline\n", "scripts/check.py": "from pathlib import Path\nassert Path('code/value.txt').read_text().strip() in ('changed', 'other')\nprint('real host assertion ran')\n",
            "config.txt": "CONFIG_TEST=y\n", "profile.json": '{"kind":"host"}\n',
        }.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        git(self.root, "add", ".")
        git(self.root, "commit", "-qm", "baseline")
        self.baseline = git(self.root, "rev-parse", "HEAD")
        self.worker = self.directory / "worker"
        git(self.root, "worktree", "add", "-qb", "codex/worker", str(self.worker), self.baseline)
        (self.worker / "code/value.txt").write_text("changed\n")
        git(self.worker, "add", "code/value.txt")
        git(self.worker, "commit", "-qm", "change value")
        self.commit = git(self.worker, "rev-parse", "HEAD")
        self.store = Store(self.root)
        def native_evidence(identity):
            path = self.directory / (identity + ".native.json")
            path.write_text(json.dumps({"observed_at": "2026-10-22T06:00:00+00:00",
                                        "snapshot": {"thread": {"id": identity, "hostId": "local"}}}))
            return {"thread": {"id": identity, "hostId": "local"},
                    "observed_at": "2026-10-22T06:00:00+00:00", "evidence_path": str(path),
                    "evidence_sha256": flow.digest(path)}
        self.native_ids = {
            "developer": "00000000-0000-4000-8000-000000000001",
            "checker": "00000000-0000-4000-8000-000000000002",
            "reviewer": "00000000-0000-4000-8000-000000000003",
        }
        self.native_claims = {identity: native_evidence(self.native_ids[identity])
                              for identity in self.native_ids}
        self.argv = [sys.executable, "scripts/check.py"]
        self.claim = {
            "id": "claim-worker", "ticket": ".scratch/001/issues/01-work.md", "owner": "developer",
            "kind": "developer", "coordinator_generation": 1, "generation": 1, "token": "secret",
            "baseline": self.baseline, "worktree": str(self.worker), "branch": "codex/worker",
            "scopes": ["code"], "resources": {"workers": 1}, "status": "active",
            "check_commands": [self.argv], "acceptance_ref": "01-work.md#acceptance-criteria",
            "native_thread_id": self.native_ids["developer"],
            "native_evidence": self.native_claims["developer"],
        }
        with self.store.transaction() as db:
            self.store.put(db, "claim", self.claim["id"], self.claim)
            for identity in ("checker", "reviewer"):
                native = self.native_ids[identity]
                self.store.put(db, "claim", "identity-" + identity, {
                    "id": "identity-" + identity, "owner": identity, "kind": "review",
                    "status": "released", "native_thread_id": native,
                    "native_evidence": self.native_claims[identity],
                })
        self.metadata = {
            "checks": [{"argv": self.argv, "exit_code": 0, "environment": {"python": sys.version}, "limitations": ["Host only"]}],
            "limitations": ["Physical device not tested"], "resource_changes": "none",
            "migration": "none", "rollback": "restore baseline",
        }
        self.batch_metadata = {"configuration": ["config.txt"], "profiles": ["profile.json"],
            "data": {"mode": "preserve existing"}, "prerequisites": ["Deployment requires device ownership"],
            "limitations": ["No build or physical acceptance yet"],
            "closure": {
                "kind": "vertical-slice", "scope": ["code/value.txt"],
                "behavior": "The selected value reaches the product entry point",
                "automated_acceptance": ["Host assertion covers the selected entry point"],
                "failure_paths": ["Invalid input preserves the prior value"],
                "rollback": "Restore the previous candidate and preserve data",
                "human_boundary": ["Physical touch and LCD appearance remain manual"],
            }}

    def delivery(self):
        return flow.deliver(self.store, "main", 1, self.claim["id"], "secret", self.commit, self.metadata)

    def checked(self, delivery):
        return flow.check(self.store, "main", 1, "checker", [self.argv], ["Host only"], delivery_id=delivery["id"])

    def accepted(self):
        delivery = self.delivery()
        attempt = self.checked(delivery)
        review = flow.accept(self.store, "main", 1, delivery["id"], attempt["id"], "reviewer", "Checked actual assertion")
        self.assertEqual(self.store.get("review", review["id"]), review)
        return delivery, attempt

    def batch(self):
        delivery, _ = self.accepted()
        git(self.root, "merge", "--no-ff", "--no-edit", self.commit)
        combined = git(self.root, "rev-parse", "HEAD")
        attempt = flow.check(self.store, "main", 1, "integration-checker", [self.argv], ["Host only"],
                             worktree=self.root, commit=combined)
        self.assertEqual(attempt["status"], "passed", attempt)
        batch = flow.freeze(self.store, "main", 1, self.root, combined, [delivery["id"]], attempt["id"], self.batch_metadata)
        return batch, delivery, attempt

    def successor_fixture(self):
        delivery, _ = self.accepted()
        self.integration_claim()
        old = flow.integrate(self.store, "main", 1, "integration-claim", "secret", [delivery["id"]])
        with self.store.transaction() as db:
            claim = self.store.read(db, "claim", "integration-claim")
            claim.update(status="released", result="delivered", ended_at=flow.now())
            self.store.put(db, "claim", claim["id"], claim)
            self.store.event(db, "release", {"id": claim["id"], "result": "delivered"})
        failed = flow.check(self.store, "main", 1, "combined-checker",
                            [[sys.executable, "-c", "raise SystemExit(7)"], self.argv],
                            ["Actual old failure"], worktree=self.root, commit=old['commit'])
        newer = self.directory / 'new-combination'
        git(self.root, 'worktree', 'add', '-qb', 'feature/new-combination', str(newer), old['commit'])
        git(newer, 'commit', '--allow-empty', '-qm', 'explicit descendant')
        with self.store.transaction() as db:
            self.store.put(db, 'claim', 'new-writer', {**self.store.read(db, 'claim', 'integration-claim'),
                'id': 'new-writer', 'worktree': str(newer), 'branch': 'feature/new-combination', 'status': 'active'})
        current = flow.integrate(self.store, 'main', 1, 'new-writer', 'secret', [delivery['id']])
        with self.store.transaction() as db:
            claim = self.store.read(db, "claim", "new-writer")
            claim.update(status="released", result="delivered", ended_at=flow.now())
            self.store.put(db, "claim", claim["id"], claim)
            self.store.event(db, "release", {"id": claim["id"], "result": "delivered"})
        attempt = flow.check(self.store, 'main', 1, 'combined-checker', [self.argv], ['Host only'],
                             worktree=newer, commit=current['commit'])
        return old, current, attempt, failed, delivery

    def successor_cli(self, old, current, attempt, *extra):
        return subprocess.run([sys.executable, '-B', str(Path(flow.__file__)),
            '--root', str(self.root), '--owner', 'main', '--generation', '1',
            'reconcile-successor', '--predecessor', old['id'], '--current', current['id'],
            '--attempt', attempt['id'], '--reason', 'Explicit verified cross-worktree handoff',
            '--confirmed-stopped', *extra], capture_output=True, text=True)

    def test_explicit_cross_worktree_successor_real_cli_preserves_failure_and_parallel_frontier(self):
        old, current, attempt, failed, delivery = self.successor_fixture()
        with self.store.transaction() as db:
            self.assertEqual(flow.successor_edges(self.store, db)[0], {})
        result = self.successor_cli(old, current, attempt)
        self.assertEqual(result.returncode, 0, result.stderr)
        receipt = json.loads(result.stdout)
        self.assertEqual(self.store.get('check', failed['id']), failed)
        self.assertEqual(flow.digest(failed['record_path']), failed['record_sha256'])
        # The successor receipt is immutable, while its released worktree may
        # be advanced by a later owner. Historical replay must keep the edge
        # valid from the pinned commit/tree and check evidence.
        git(current['worktree'], 'commit', '--allow-empty', '-qm', 'legitimate later reuse')
        with self.store.transaction() as db:
            mapping = flow.successor_edges(self.store, db)[0]
            self.assertEqual(mapping.get(old['id']), current['id'])
            parallel = {**old, 'id': 'unrelated-frontier', 'worktree': str(self.directory / 'unrelated')}
            self.store.put(db, 'integration', parallel['id'], parallel)
            self.assertEqual(len(flow.successor_edges(self.store, db)[0]), 1)
        # Immutable receipt loss reopens the original obligation, never erases failure.
        Path(receipt['record_path']).write_text('{}')
        with self.store.transaction() as db:
            mapping = flow.successor_edges(self.store, db)[0]
            self.assertEqual(mapping, {})


    def test_successor_cli_rejects_unreleased_unknown_dirty_and_bad_check(self):
        old, current, attempt, failed, _ = self.successor_fixture()
        cases = [
            ('wrong-check', lambda db: None, failed),
            ('active-writer', lambda db: self.store.put(db, 'claim', 'new-writer', {**self.store.read(db, 'claim', 'new-writer'), 'status': 'active'}), attempt),
            ('not-delivered', lambda db: self.store.put(db, 'claim', 'new-writer', {**self.store.read(db, 'claim', 'new-writer'), 'result': 'cancelled'}), attempt),
            ('unknown-writer', lambda db: self.store.put(db, 'claim', 'new-writer', {**self.store.read(db, 'claim', 'new-writer'), 'status': 'unknown'}), attempt),
            ('unknown-operation', lambda db: self.store.put(db, 'operation', 'unknown-check', {'id': 'unknown-check', 'status': 'unknown', 'description': 'Independent check of ' + current['commit']}), attempt),
        ]
        for name, mutate, check in cases:
            with self.subTest(name=name):
                with self.store.transaction() as db:
                    writer = self.store.read(db, 'claim', 'new-writer')
                    mutate(db)
                result = self.successor_cli(old, current, check)
                self.assertNotEqual(result.returncode, 0, result.stdout)
                with self.store.transaction() as db:
                    self.store.put(db, 'claim', 'new-writer', writer)
                    db.execute("DELETE FROM objects WHERE kind='operation' AND id='unknown-check'")
        dirty = Path(current['worktree']) / 'untracked.txt'
        dirty.write_text('drift')
        self.assertNotEqual(self.successor_cli(old, current, attempt).returncode, 0)
        dirty.unlink()
        for index, fields in enumerate([
                {'target_kind': 'delivery', 'delivery_id': 'source-only'},
                {'source_worktree': str(self.root)}, {'target_id': 'unrelated-target'},
                {'tree': 'f' * 40}, {'cleanup_unknown': True}, {'error': 'unknown cleanup'},
                {'commands': [[sys.executable, '-c', 'pass']]}]):
            with self.subTest(check_fields=fields):
                identifier = 'wrong-combination-' + str(index)
                with self.store.transaction() as db:
                    payload = {k: v for k, v in attempt.items() if k not in ('record_path', 'record_sha256')}
                    wrong = self.store.save_record(db, 'check', identifier, {**payload, **fields, 'id': identifier})
                self.assertNotEqual(self.successor_cli(old, current, wrong).returncode, 0)
        unrelated = self.directory / 'unrelated-commit'
        git(self.root, 'worktree', 'add', '-qb', 'feature/unrelated', str(unrelated), self.baseline)
        git(unrelated, 'commit', '--allow-empty', '-qm', 'not an ancestor')
        with self.store.transaction() as db:
            payload = {k: v for k, v in old.items() if k not in ('record_path', 'record_sha256')}
            other = self.store.save_record(db, 'integration', 'nonancestor',
                {**payload, 'id': 'nonancestor', 'commit': git(unrelated, 'rev-parse', 'HEAD')})
        self.assertNotEqual(self.successor_cli(other, current, attempt).returncode, 0)
        self.assertEqual(self.successor_cli(old, current, attempt).returncode, 0)
        self.assertNotEqual(self.successor_cli(old, current, attempt).returncode, 0)  # duplicate successor
        self.assertNotEqual(self.successor_cli(current, old, attempt).returncode, 0)  # reverse/cycle
        Path(attempt['results'][0]['log_path']).write_text('tampered')
        with self.store.transaction() as db:
            self.assertTrue(flow.successor_edges(self.store, db)[1])

    def test_delivery_versions_and_immutable_overwrite(self):
        first, second = self.delivery(), self.delivery()
        self.assertEqual((first["revision"], second["revision"]), (1, 2))
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(first["files"], ["code/value.txt"])
        self.assertFalse(first["physical_validation"])
        with self.assertRaises(WorkflowError):
            with self.store.transaction() as db:
                self.store.save_record(db, "delivery", first["id"], first)

    def released_delivery_claim(self):
        ticket = self.root / self.claim["ticket"]
        ticket.parent.mkdir(parents=True, exist_ok=True)
        ticket.write_text("# Work\nScope: code\n")
        self.claim["ticket_sha256"] = flow.digest(ticket)
        with self.store.transaction() as db:
            self.store.put(db, "claim", self.claim["id"], self.claim)
        with self.store.transaction() as db:
            claim = self.store.read(db, "claim", self.claim["id"])
            claim.update(status="released", result="delivered", ended_at=flow.now())
            self.store.put(db, "claim", claim["id"], claim)
            self.store.event(db, "release", {"id": claim["id"], "result": "delivered"})
        return ticket

    def test_reconcile_released_delivery_preserves_claim_and_requires_real_review(self):
        ticket = self.released_delivery_claim()
        ticket.write_text(ticket.read_text() + "Resolution: commit awaiting review\n")
        before = self.store.get("claim", self.claim["id"])
        with self.assertRaisesRegex(WorkflowError, "inactive"):
            self.delivery()
        delivery = flow.reconcile_delivery(self.store, "main", 1, self.claim["id"], "secret",
            self.commit, self.metadata, "Recorded result before handoff; recovered fixed commit", flow.digest(ticket))
        self.assertEqual(self.store.get("claim", self.claim["id"]), before)
        self.assertEqual(delivery["ticket_sha256"], self.claim["ticket_sha256"])
        self.assertEqual(delivery["reconciliation"]["current_ticket_sha256"], flow.digest(ticket))
        self.assertEqual(delivery["status"], "submitted")
        self.assertFalse(delivery["physical_validation"])
        metadata = self.directory / "recovery-metadata.json"
        metadata.write_text(json.dumps(self.metadata))
        command = subprocess.run([sys.executable, str(Path(flow.__file__)), "--root", str(self.root),
            "--owner", "main", "--generation", "1", "reconcile-delivery", "--claim", self.claim["id"],
            "--token", "secret", "--commit", self.commit, "--metadata", str(metadata),
            "--reason", "Repeat after interrupted receipt", "--ticket-sha256", flow.digest(ticket)],
            capture_output=True, text=True)
        self.assertEqual(command.returncode, 0, command.stderr)
        repeated = json.loads(command.stdout)
        self.assertEqual(repeated["id"], delivery["id"])
        attempt = self.checked(delivery)
        self.assertEqual(attempt["status"], "passed")
        review = flow.accept(self.store, "main", 1, delivery["id"], attempt["id"], "reviewer", "Independent recheck")
        self.assertEqual(review["status"], "accepted")

    def test_reconcile_rejects_stale_identity_ticket_drift_and_replacement_worker(self):
        ticket = self.released_delivery_claim()
        args = (self.store, "main", 1, self.claim["id"], "secret", self.commit, self.metadata)
        for update in ({"token": "wrong"}, {"coordinator_generation": 0}, {"result": "cancelled"}):
            with self.subTest(update=update):
                with self.store.transaction() as db:
                    self.store.put(db, "claim", self.claim["id"], {**self.store.read(db, "claim", self.claim["id"]), **update})
                with self.assertRaises(WorkflowError):
                    flow.reconcile_delivery(*args, "Recover", flow.digest(ticket))
                with self.store.transaction() as db:
                    self.store.put(db, "claim", self.claim["id"], {**self.claim, "status": "released",
                        "result": "delivered", "ended_at": "2026-10-22T06:00:00+00:00"})
        with self.assertRaises(WorkflowError):
            flow.reconcile_delivery(*args, "Recover", "0" * 64)
        with self.assertRaises(WorkflowError):
            flow.reconcile_delivery(*args, "", flow.digest(ticket))
        with self.store.transaction() as db:
            self.store.put(db, "claim", "replacement", {**self.claim, "id": "replacement"})
        with self.assertRaisesRegex(WorkflowError, "active"):
            flow.reconcile_delivery(*args, "Recover", flow.digest(ticket))
        self.assertEqual(self.store.list("delivery"), [])

    def test_missing_owner_checks_rejected(self):
        for update in ({"checks": []}, {"checks": [{"argv": ["echo", "PASS"], "exit_code": 0}]}, {"rollback": ""}):
            with self.subTest(update=update), self.assertRaises((WorkflowError, ValueError)):
                flow.deliver(self.store, "main", 1, self.claim["id"], "secret", self.commit, {**self.metadata, **update})

    def test_literal_whole_repository_scope(self):
        flow.within_scope(["code/value.txt", "scripts/check.py"], ["."])
        with self.assertRaises(WorkflowError):
            flow.within_scope(["../outside"], ["."])

    def test_scope_escape_and_dirty_source_rejected(self):
        (self.worker / "outside.txt").write_text("escape")
        with self.assertRaisesRegex(WorkflowError, "clean"):
            self.delivery()
        git(self.worker, "add", "outside.txt")
        git(self.worker, "commit", "-qm", "outside scope")
        self.commit = git(self.worker, "rev-parse", "HEAD")
        with self.assertRaisesRegex(WorkflowError, "scope"):
            self.delivery()

    def test_fences_and_short_commit_rejected(self):
        with self.assertRaises(WorkflowError):
            flow.deliver(self.store, "main", 2, self.claim["id"], "secret", self.commit, self.metadata)
        with self.assertRaises(WorkflowError):
            flow.deliver(self.store, "main", 1, self.claim["id"], "old-token", self.commit, self.metadata)
        with self.assertRaises(WorkflowError):
            flow.deliver(self.store, "main", 1, self.claim["id"], "secret", self.commit[:8], self.metadata)

    def test_authoritative_ticket_edit_fences_handoff(self):
        ticket = self.root / self.claim["ticket"]
        ticket.parent.mkdir(parents=True, exist_ok=True)
        ticket.write_text("Status: ready-for-agent\nScope: code\n")
        with self.store.transaction() as db:
            claim = {**self.claim, "ticket_sha256": flow.digest(ticket)}
            self.store.put(db, "claim", claim["id"], claim)
            self.store.event(db, "release", {"id": claim["id"], "result": "delivered"})
        ticket.write_text("Status: ready-for-agent\nScope: another owner\n")
        with self.assertRaisesRegex(WorkflowError, "ticket changed"):
            self.delivery()

    def test_stale_nonreleased_claim_requires_reconciliation_before_recheck(self):
        delivery = self.delivery()
        with self.assertRaisesRegex(WorkflowError, "Reconcile"):
            flow.check(self.store, "main", 2, "checker", [self.argv], ["Host only"], delivery_id=delivery["id"])
        with self.store.transaction() as db:
            self.store.put(db, "claim", self.claim["id"], {**self.claim, "status": "released"})
        attempt = flow.check(self.store, "main", 2, "checker", [self.argv], ["Host only"], delivery_id=delivery["id"])
        self.assertEqual(attempt["status"], "passed")

    def test_actual_snapshot_check_and_independent_review(self):
        delivery, attempt = self.accepted()
        self.assertEqual(attempt["status"], "passed")
        self.assertNotEqual(Path(attempt["snapshot_worktree"]), self.worker)
        self.assertIn("real host assertion ran", Path(attempt["results"][0]["log_path"]).read_text())
        self.assertTrue(all(item["status"] == "released" for item in self.store.list("operation")))
        with self.assertRaises(WorkflowError):
            flow.check(self.store, "main", 1, "developer", [self.argv], ["Host only"], delivery_id=delivery["id"])
        with self.assertRaises(WorkflowError):
            flow.accept(self.store, "main", 1, delivery["id"], attempt["id"], "developer", "self accept")

    def test_checker_and_reviewer_aliases_cannot_reuse_author_native_identity(self):
        delivery = self.delivery()
        with self.store.transaction() as db:
            for identity in ("checker-alias", "reviewer-alias"):
                self.store.put(db, "claim", "identity-" + identity, {
                    "id": "identity-" + identity, "owner": identity, "kind": "review",
                    "status": "released", "native_thread_id": self.native_ids["developer"],
                    "native_evidence": self.native_claims["developer"],
                })
        with self.assertRaisesRegex(WorkflowError, "same native execution owner"):
            flow.check(self.store, "main", 1, "checker-alias", [self.argv],
                       ["Host only"], delivery_id=delivery["id"])
        attempt = self.checked(delivery)
        with self.assertRaisesRegex(WorkflowError, "same native execution owner"):
            flow.accept(self.store, "main", 1, delivery["id"], attempt["id"],
                        "reviewer-alias", "Alias must not satisfy independent review")

    def test_old_alias_attempts_are_rejected_but_new_independent_pass_is_accepted(self):
        delivery = self.delivery()
        passed = self.checked(delivery)
        with self.store.transaction() as db:
            for identifier, status, error in (
                    ("legacy-alias-pass", "passed", None),
                    ("legacy-alias-fail", "failed", "old alias failure")):
                record = {key: value for key, value in passed.items()
                          if key not in {"record_path", "record_sha256", "id"}}
                record.update(id=identifier, checker="unbound-author-alias", status=status, error=error)
                self.store.save_record(db, "check", identifier, record)
            self.store.put(db, "claim", "identity-unbound-author-alias", {
                "id": "identity-unbound-author-alias", "owner": "unbound-author-alias",
                "kind": "review", "status": "released",
            })
        for identifier in ("legacy-alias-pass", "legacy-alias-fail"):
            with self.subTest(identifier=identifier), self.assertRaisesRegex(
                    WorkflowError, "verified native reviewer identity"):
                flow.accept(self.store, "main", 1, delivery["id"], identifier,
                            "reviewer", "Old checker identity is not admissible")

        fresh = self.checked(delivery)
        review = flow.accept(self.store, "main", 1, delivery["id"], fresh["id"],
                             "reviewer", "Fresh independently bound checker")
        self.assertEqual(review["status"], "accepted")

    def test_later_alias_binding_cannot_validate_a_legacy_check(self):
        delivery = self.delivery()
        passed = self.checked(delivery)
        record = {key: value for key, value in passed.items()
                  if key not in {"record_path", "record_sha256", "id", "checker_provenance"}}
        record.update(id="legacy-late-binding", checker="late-checker")
        with self.store.transaction() as db:
            self.store.save_record(db, "check", record["id"], record)
            # This identity did not exist when the immutable attempt was executed.
            self.store.put(db, "claim", "identity-late-checker", {
                "id": "identity-late-checker", "owner": "late-checker", "kind": "review",
                "status": "released", "native_thread_id": self.native_ids["checker"],
                "native_evidence": self.native_claims["checker"],
            })
        with self.assertRaisesRegex(WorkflowError, "checker provenance"):
            flow.accept(self.store, "main", 1, delivery["id"], record["id"],
                        "reviewer", "A later binding cannot identify the historical executor")

    def test_later_alias_binding_cannot_relabel_an_executed_check(self):
        delivery = self.delivery()
        passed = self.checked(delivery)
        record = {key: value for key, value in passed.items()
                  if key not in {"record_path", "record_sha256", "id"}}
        record.update(id="relabeled-check", checker="late-checker")
        with self.store.transaction() as db:
            self.store.save_record(db, "check", record["id"], record)
            self.store.put(db, "claim", "identity-late-checker", {
                "id": "identity-late-checker", "owner": "late-checker", "kind": "review",
                "status": "released", "native_thread_id": self.native_ids["checker"],
                "native_evidence": self.native_claims["checker"],
            })
        with self.assertRaises(WorkflowError):
            flow.accept(self.store, "main", 1, delivery["id"], record["id"],
                        "reviewer", "A current alias cannot replace the execution claim")

    def refresh_checker_observation(self):
        previous = self.store.get("claim", "identity-checker")
        evidence = dict(previous["native_evidence"])
        evidence["observed_at"] = "2026-10-22T06:01:00+00:00"
        evidence["thread"] = {**evidence["thread"], "status": {"type": "active"}}
        path = self.directory / "checker-refreshed-same-native.json"
        path.write_text(json.dumps({"observed_at": evidence["observed_at"],
                                    "snapshot": {"thread": evidence["thread"]}}))
        evidence.update(evidence_path=str(path), evidence_sha256=flow.digest(path))
        with self.store.transaction() as db:
            refreshed = {**previous, "native_evidence": evidence}
            self.store.put(db, "claim", previous["id"], refreshed)
        return previous, refreshed

    def test_same_native_observation_refresh_preserves_executed_check(self):
        delivery = self.delivery()
        attempt = self.checked(delivery)
        self.assertEqual(attempt["status"], "passed")
        pinned = attempt["checker_provenance"]
        previous, refreshed = self.refresh_checker_observation()
        self.assertEqual(previous["native_thread_id"], refreshed["native_thread_id"])
        self.assertNotEqual(previous["native_evidence"], refreshed["native_evidence"])
        self.assertEqual(flow.digest(pinned["native_evidence"]["evidence_path"]),
                         pinned["native_evidence"]["evidence_sha256"])
        review = flow.accept(self.store, "main", 1, delivery["id"], attempt["id"],
                             "reviewer", "Same executor with a refreshed native observation")
        self.assertEqual(review["status"], "accepted")
        self.assertEqual(self.store.get("check", attempt["id"])["checker_provenance"], pinned)

    def test_same_native_refresh_during_execution_preserves_pinned_evidence(self):
        delivery = self.delivery()
        original = self.store.get("claim", "identity-checker")
        execute = flow.execute
        def refresh_after_execution(*args, **kwargs):
            result = execute(*args, **kwargs)
            self.refresh_checker_observation()
            return result
        with mock.patch.object(flow, "execute", side_effect=refresh_after_execution):
            attempt = self.checked(delivery)
        self.assertEqual(attempt["status"], "passed")
        self.assertEqual(attempt["checker_provenance"]["native_evidence"], original["native_evidence"])
        review = flow.accept(self.store, "main", 1, delivery["id"], attempt["id"],
                             "reviewer", "The same native refreshed while its check ran")
        self.assertEqual(review["status"], "accepted")

    def test_new_observation_cannot_hide_damaged_execution_evidence(self):
        for damage in ("tampered", "missing"):
            with self.subTest(damage=damage):
                delivery = self.delivery()
                attempt = self.checked(delivery)
                self.assertEqual(attempt["status"], "passed")
                previous, refreshed = self.refresh_checker_observation()
                historical = Path(attempt["checker_provenance"]["native_evidence"]["evidence_path"])
                original = historical.read_bytes()
                try:
                    if damage == "missing":
                        historical.unlink()
                    else:
                        historical.write_text("{broken historical evidence}")
                    self.assertEqual(flow._native_identity(refreshed), self.native_ids["checker"])
                    with self.assertRaisesRegex(WorkflowError, "checker provenance"):
                        flow.accept(self.store, "main", 1, delivery["id"], attempt["id"],
                                    "reviewer", "A new observation cannot repair historical evidence")
                finally:
                    historical.write_bytes(original)
                    with self.store.transaction() as db:
                        self.store.put(db, "claim", previous["id"], previous)

    def test_checker_rebinding_during_execution_cannot_rewrite_provenance(self):
        delivery = self.delivery()
        execute = flow.execute
        def rebind_after_execution(*args, **kwargs):
            result = execute(*args, **kwargs)
            with self.store.transaction() as db:
                claim = self.store.read(db, "claim", "identity-checker")
                claim.update(native_thread_id=self.native_ids["reviewer"],
                             native_evidence=self.native_claims["reviewer"])
                self.store.put(db, "claim", claim["id"], claim)
                self.store.event(db, "release", {"id": claim["id"], "result": "delivered"})
            return result
        with mock.patch.object(flow, "execute", side_effect=rebind_after_execution):
            attempt = self.checked(delivery)
        self.assertEqual(attempt["status"], "passed")
        with self.assertRaisesRegex(WorkflowError, "checker provenance"):
            flow.accept(self.store, "main", 1, delivery["id"], attempt["id"],
                        "reviewer", "A new native binding cannot identify the old executor")

    def test_fake_pass_cannot_replace_required_command(self):
        delivery = self.delivery()
        with self.assertRaisesRegex(WorkflowError, "task-package"):
            flow.check(self.store, "main", 1, "checker", [["echo", "PASS"]], ["Host only"], delivery_id=delivery["id"])
        with self.assertRaisesRegex(WorkflowError, "scripts/check.py"):
            flow.check(self.store, "main", 1, "checker", [["echo", "PASS"]], ["Host only"], worktree=self.worker, commit=self.commit)
        with self.assertRaisesRegex(WorkflowError, "scripts/check.py"):
            flow.check(self.store, "main", 1, "checker", [[sys.executable, "scripts/check.py", "--help"]], ["Host only"], worktree=self.worker, commit=self.commit)

    def test_real_failure_and_retry_are_distinct(self):
        delivery = self.delivery()
        failed = flow.check(self.store, "main", 1, "checker", [self.argv, [sys.executable, "-c", "raise SystemExit(7)"]],
                            ["Host only"], delivery_id=delivery["id"])
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["results"][1]["exit_code"], 7)
        with self.assertRaises(WorkflowError):
            flow.accept(self.store, "main", 1, delivery["id"], failed["id"], "reviewer", "failed")
        passed = self.checked(delivery)
        self.assertNotEqual(failed["id"], passed["id"])
        self.assertEqual(self.store.get("check", failed["id"])["status"], "failed")

    def test_check_input_drift_and_log_tampering(self):
        delivery = self.delivery()
        attempt = flow.check(self.store, "main", 1, "checker", [self.argv, [sys.executable, "-c", "from pathlib import Path; Path('code/value.txt').write_text('drift')"]],
                             ["Host only"], delivery_id=delivery["id"])
        self.assertEqual(attempt["status"], "failed")
        self.assertIn("clean", attempt["error"])
        good = self.checked(delivery)
        Path(good["results"][0]["log_path"]).write_text("PASS")
        with self.assertRaisesRegex(WorkflowError, "log"):
            flow.accept(self.store, "main", 1, delivery["id"], good["id"], "reviewer", "tampered")

    def test_timeout_is_retained_and_releases_operation(self):
        delivery = self.delivery()
        attempt = flow.check(self.store, "main", 1, "checker", [self.argv, [sys.executable, "-c", "import time; time.sleep(5)"]],
                             ["Host only"], delivery_id=delivery["id"], timeout=0.15)
        self.assertEqual(attempt["status"], "failed")
        self.assertTrue(attempt["results"][1]["timed_out"])
        self.assertTrue(all(item["status"] == "released" for item in self.store.list("operation")))

    def test_cleanup_unknown_fails_gate_and_retains_unknown_operation(self):
        delivery = self.delivery()
        real_execute = flow.execute

        def uncertain(*args, **kwargs):
            with mock.patch.object(flow.os, "killpg", side_effect=PermissionError("EPERM")):
                return real_execute(*args, **kwargs)

        with mock.patch.object(flow, "execute", side_effect=uncertain):
            attempt = flow.check(self.store, "main", 1, "checker", [self.argv], ["Host only"],
                                 delivery_id=delivery["id"])
        self.assertEqual(attempt["status"], "failed")
        self.assertTrue(attempt["cleanup_unknown"])
        self.assertIn("operation remains reserved", attempt["error"])
        operations = self.store.list("operation")
        self.assertEqual(len(operations), 1)
        self.assertEqual(operations[0]["status"], "unknown")
        with self.assertRaises(WorkflowError):
            flow.accept(self.store, "main", 1, delivery["id"], attempt["id"], "reviewer", "unsafe")

    def test_combined_check_not_inherited_from_branch(self):
        delivery, branch_check = self.accepted()
        with self.assertRaises(WorkflowError):
            flow.freeze(self.store, "main", 1, self.worker, self.commit, [delivery["id"]], branch_check["id"], self.batch_metadata)

    def test_freeze_exact_combination_and_profile_drift(self):
        batch, delivery, attempt = self.batch()
        self.assertEqual(batch["delivery_ids"], [delivery["id"]])
        self.assertEqual(batch["ticket_map"][delivery["id"]]["ticket"], self.claim["ticket"])
        self.assertEqual(batch["check_id"], attempt["id"])
        flow.verify_file_input(batch["profiles"][0])
        (self.root / "profile.json").write_text('{"kind":"changed"}')
        with self.assertRaisesRegex(WorkflowError, "drift"):
            flow.verify_file_input(batch["profiles"][0])

    def test_unmerged_delivery_cannot_freeze(self):
        delivery, _ = self.accepted()
        # The baseline fails the real host assertion, so execute an additional
        # command that still cannot turn it into a successful combination gate.
        attempt = flow.check(self.store, "main", 1, "checker", [self.argv], ["Host only"], worktree=self.root, commit=self.baseline)
        with self.assertRaisesRegex(WorkflowError, "ancestry"):
            flow.freeze(self.store, "main", 1, self.root, self.baseline, [delivery["id"]], attempt["id"], self.batch_metadata)

    def test_freeze_rejects_invalid_closed_slice_before_any_mutation(self):
        delivery, _ = self.accepted()
        git(self.root, "merge", "--no-ff", "--no-edit", self.commit)
        combined = git(self.root, "rev-parse", "HEAD")
        attempt = flow.check(self.store, "main", 1, "integration-checker", [self.argv], ["Host only"],
                             worktree=self.root, commit=combined)
        valid = self.batch_metadata["closure"]
        invalid = [None, [], {}, {**valid, "kind": "horizontal"}]
        for key in valid:
            invalid.append({name: value for name, value in valid.items() if name != key})
        for key in ("scope", "automated_acceptance", "failure_paths"):
            invalid.extend({**valid, key: value} for value in ([], "text", [" "], [1], ["ok", ""]))
        for key in ("behavior", "rollback"):
            invalid.extend({**valid, key: value} for value in (" ", [], 1))
        invalid.extend({**valid, "human_boundary": value} for value in (None, "text", [" "], [1]))
        with self.store.transaction() as db:
            before = list(db.iterdump())
        files = sorted(str(path) for path in self.store.runtime_dir.rglob("*"))
        for closure in invalid:
            with self.subTest(closure=closure), self.assertRaises(WorkflowError):
                flow.freeze(self.store, "main", 1, self.root, combined, [delivery["id"]], attempt["id"],
                            {**self.batch_metadata, "closure": closure})
            with self.store.transaction() as db:
                self.assertEqual(list(db.iterdump()), before)
            self.assertEqual(sorted(str(path) for path in self.store.runtime_dir.rglob("*")), files)
        with self.assertRaises(WorkflowError):
            flow.freeze(self.store, "main", 1, self.root, combined, [delivery["id"]], attempt["id"], None)

    def test_freeze_persists_normalized_closure_with_explicit_empty_human_boundary(self):
        expected = {**self.batch_metadata["closure"], "human_boundary": []}
        self.batch_metadata["closure"] = {
            key: (["  " + item + "  " for item in value] if isinstance(value, list)
                  else "  " + value + "  " if key != "kind" else value)
            for key, value in expected.items()}
        batch, _, _ = self.batch()
        self.assertEqual(batch["closure"], expected)
        with self.store.transaction() as db:
            self.assertEqual(flow.immutable(self.store, db, "batch", batch["id"])["closure"], expected)

    def test_build_rejects_reused_workspace_and_unfrozen_configuration(self):
        batch, _, _ = self.batch()
        workspace = self.directory / "already-used"
        workspace.mkdir()
        with self.assertRaisesRegex(WorkflowError, "nonexistent"):
            flow.build(self.store, "main", 1, batch["id"], workspace, self.root / "config.txt")
        with self.assertRaisesRegex(WorkflowError, "frozen configuration"):
            flow.build(self.store, "main", 1, batch["id"], self.directory / "new", self.root / "profile.json")

    def test_failed_builder_retained_without_candidate(self):
        batch, _, _ = self.batch()
        # This fixture intentionally has no firmware builder. An actual process
        # exits nonzero; no mocked PASS or physical evidence is synthesized.
        record = flow.build(self.store, "main", 1, batch["id"], self.directory / "build-new", self.root / "config.txt")
        self.assertEqual(record["status"], "failed")
        self.assertIsNone(record["candidate"])
        self.assertFalse(record["physical_validation"])
        self.assertTrue(Path(record["results"][0]["log_path"]).is_file())

    def test_failed_build_retains_declared_disk_peak_and_operation(self):
        batch, _, _ = self.batch()
        record = flow.build(self.store, "main", 1, batch["id"], self.directory / "peak-build",
                            self.root / "config.txt", disk_mb=2048, extra_disk_mb=4096)
        self.assertEqual(record["status"], "failed")
        self.assertNotEqual(record["results"][0]["exit_code"], 0)
        self.assertEqual(record["resources"]["disk_mb"], 2048)
        self.assertEqual(record["storage_admission"]["extra_peak_bytes"], 4096 * 1024 * 1024)
        with self.store.transaction() as db:
            operation = self.store.read(db, "operation", record["operation_id"])
            self.assertEqual(operation["status"], "released")
            self.assertEqual(operation["storage_admission"], record["storage_admission"])

    def test_memory_peak_rejects_invalid_api_values_before_reservation_or_spawn(self):
        for value in (None, True, False, -1, 0, 511, 512.0, "2048"):
            for action in ("check", "build"):
                with self.subTest(value=value, action=action), \
                        mock.patch.object(self.store, "reserve_operation") as reserve, \
                        mock.patch.object(flow, "execute") as execute, \
                        self.assertRaisesRegex(WorkflowError, "memory peak"):
                    if action == "check":
                        flow.check(self.store, "main", 1, "checker", [self.argv], ["Host only"],
                                   worktree=self.worker, commit=self.commit, memory_mb=value)
                    else:
                        flow.build(self.store, "main", 1, "unused", self.directory / "new",
                                   self.root / "config.txt", memory_mb=value)
                reserve.assert_not_called()
                execute.assert_not_called()

    def test_malformed_pristine_path_rejected_before_reservation_or_spawn(self):
        with mock.patch.object(self.store, "reserve_operation") as reserve, \
                mock.patch.object(flow, "execute") as execute, self.assertRaises(TypeError):
            flow.build(self.store, "main", 1, "unused", self.directory / "new",
                       self.root / "config.txt", managed_components=True)
        reserve.assert_not_called()
        execute.assert_not_called()

    def test_check_and_build_memory_capacity_refused_before_spawn_with_unknown_retained(self):
        batch, _, _ = self.batch()
        limit = 1_048_576  # Manual Store's memory ceiling, in MiB.
        for unknown in (False, True):
            with self.store.transaction() as db:
                if unknown:
                    self.store.put(db, "operation", "unknown-memory", {
                        "id": "unknown-memory", "status": "unknown", "resources": {"workers": 1, "memory_mb": 1}})
            for action in ("check", "build"):
                with self.subTest(unknown=unknown, action=action), \
                        mock.patch.object(flow, "execute") as execute, \
                        self.assertRaisesRegex(WorkflowError, "Capacity waiting: memory_mb"):
                    memory_mb = limit if unknown else limit + 1
                    if action == "check":
                        flow.check(self.store, "main", 1, "checker", [self.argv], ["Host only"],
                                   worktree=self.root, commit=batch["commit"], memory_mb=memory_mb)
                    else:
                        flow.build(self.store, "main", 1, batch["id"], self.directory / "new",
                                   self.root / "config.txt", memory_mb=memory_mb)
                execute.assert_not_called()
            if unknown:
                self.assertEqual(self.store.get("operation", "unknown-memory")["status"], "unknown")

    def test_real_cli_memory_peaks_use_one_operation_and_forward_pristine_input(self):
        batch, _, _ = self.batch()
        commands = self.directory / "commands.json"
        commands.write_text(json.dumps([self.argv]))
        pristine = self.directory / "pristine components"
        pristine.mkdir()
        prefix = [sys.executable, "-B", flow.__file__, "--root", str(self.root),
                  "--owner", "main", "--generation", "1"]
        actions = [
            ["check", "--checker", "checker", "--commands", str(commands), "--limitation", "Host only",
             "--worktree", str(self.root), "--commit", batch["commit"]],
            ["build", "--batch", batch["id"], "--workspace", str(self.directory / "new-build"),
             "--sdkconfig", str(self.root / "config.txt"), "--managed-components", str(pristine)],
        ]
        with self.store.transaction() as db:
            # Developer + six retained slots + exactly one new operation fit.
            self.store.put(db, "operation", "retained-workers", {
                "id": "retained-workers", "status": "unknown", "resources": {"workers": 6}})
        for action in actions:
            for value in (None, "2048"):
                with self.subTest(action=action[0], memory=value):
                    with self.store.transaction() as db:
                        before = {item["id"] for item in self.store.rows(db, "operation")}
                    result = subprocess.run(prefix + action + ([] if value is None else ["--memory-mb", value]),
                                            capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0 if action[0] == "check" else 1, result.stderr)
                    record = json.loads(result.stdout)
                    with self.store.transaction() as db:
                        added = [item for item in self.store.rows(db, "operation") if item["id"] not in before]
                    self.assertEqual(len(added), 1)
                    self.assertEqual(added[0]["id"], record["operation_id"])
                    self.assertEqual(added[0]["resources"]["workers"], 1)
                    self.assertEqual(added[0]["resources"]["memory_mb"], 512 if value is None else 2048)
                    self.assertEqual(added[0]["status"], "released")
                    if action[0] == "build":
                        argv = record["results"][0]["argv"]
                        self.assertEqual(argv.count("--managed-components"), 1)
                        self.assertEqual(argv[argv.index("--managed-components") + 1], str(pristine.resolve()))
                        self.assertIn("--patch-set", argv)
                        self.assertFalse(record["physical_validation"])
            for value in ("true", "-1", "511"):
                with self.subTest(action=action[0], invalid=value):
                    with self.store.transaction() as db:
                        before = list(db.iterdump())
                    result = subprocess.run(prefix + action + ["--memory-mb", value], capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    with self.store.transaction() as db:
                        self.assertEqual(list(db.iterdump()), before)

    def test_merge_uses_claimed_single_writer(self):
        delivery, _ = self.accepted()
        with self.store.transaction() as db:
            claim = {**self.claim, "id": "integration-claim", "owner": "integrator", "kind": "integration",
                "worktree": str(self.root), "branch": "main", "resources": {"workers": 1, "integration": 1}}
            self.store.put(db, "claim", claim["id"], claim)
            self.store.event(db, "release", {"id": claim["id"], "result": "delivered"})
        result = flow.integrate(self.store, "main", 1, claim["id"], "secret", [delivery["id"]])
        self.assertEqual(result["status"], "integrated")
        flow.ancestor(self.root, self.commit, result["commit"])
        self.assertEqual((self.root / "code/value.txt").read_text(), "changed\n")

    def test_delivery_record_tampering_rejected(self):
        delivery = self.delivery()
        Path(delivery["record_path"]).write_text('{"status":"PASS"}')
        with self.assertRaisesRegex(WorkflowError, "Immutable"):
            self.checked(delivery)

    def test_source_commit_drift_rejected(self):
        delivery = self.delivery()
        (self.worker / "code/value.txt").write_text("other")
        git(self.worker, "add", "code/value.txt")
        git(self.worker, "commit", "-qm", "next revision")
        with self.assertRaisesRegex(WorkflowError, "commit drift"):
            self.checked(delivery)

    def test_resource_wait_does_not_create_check_attempt(self):
        delivery = self.delivery()
        with self.store.transaction() as db:
            claim = self.store.read(db, "claim", self.claim["id"])
            self.store.put(db, "claim", claim["id"], {**claim, "resources": {"workers": 8}})
        with self.assertRaisesRegex(WorkflowError, "Capacity waiting: workers"):
            self.checked(delivery)
        self.assertEqual(self.store.list("check"), [])
        self.assertEqual(self.store.list("operation"), [])

    def test_merge_conflict_retained_for_owner(self):
        delivery, _ = self.accepted()
        (self.root / "code/value.txt").write_text("conflicting integration change")
        git(self.root, "add", "code/value.txt")
        git(self.root, "commit", "-qm", "conflict")
        with self.store.transaction() as db:
            claim = {**self.claim, "id": "integration-claim", "owner": "integrator", "kind": "integration",
                "worktree": str(self.root), "branch": "main", "resources": {"workers": 1, "integration": 1}}
            self.store.put(db, "claim", claim["id"], claim)
            self.store.event(db, "release", {"id": claim["id"], "result": "delivered"})
        result = flow.integrate(self.store, "main", 1, claim["id"], "secret", [delivery["id"]])
        self.assertEqual(result["status"], "needs-owner-resolution")
        self.assertIn("UU code/value.txt", git(self.root, "status", "--porcelain"))
        self.assertIn("Owner", result["next_step"])
        with self.assertRaises(WorkflowError):
            flow.integrate(self.store, "main", 1, claim["id"], "secret", [delivery["id"]])

    def integration_claim(self):
        ticket = self.root / self.claim["ticket"]
        ticket.parent.mkdir(parents=True, exist_ok=True)
        ticket.write_text("# Work\nStatus: ready-for-agent\nBlocked by: None.\n")
        integration_ticket = ticket.with_name("02-integration.md")
        integration_ticket.write_text("# Integration\nStatus: ready-for-agent\nBlocked by: None.\n")
        git(self.root, "add", ".scratch")
        git(self.root, "commit", "-qm", "issue fixtures")
        claim = {**self.claim, "id": "integration-claim", "owner": "integrator", "kind": "integration",
            "worktree": str(self.root), "branch": "main", "scopes": ["."],
            "ticket": integration_ticket.relative_to(self.root).as_posix(), "ticket_sha256": flow.digest(integration_ticket),
            "resources": {"workers": 1, "integration": 1}}
        with self.store.transaction() as db:
            self.store.put(db, "claim", self.claim["id"], {**self.claim, "ticket_sha256": flow.digest(ticket)})
            self.store.put(db, "claim", claim["id"], claim)
            self.store.event(db, "release", {"id": claim["id"], "result": "delivered"})
        return claim

    def paused_merge(self, delivery_ids):
        """A real Git hook waits on a file while other processes exercise SQLite."""
        started, release = self.directory / "merge-started", self.directory / "merge-release"
        hook = self.root / ".git/hooks/pre-merge-commit"
        hook.write_text("#!" + sys.executable + "\n" +
            "from pathlib import Path\nimport os,time\n" +
            "started=Path(os.environ['TEST_MERGE_STARTED']); release=Path(os.environ['TEST_MERGE_RELEASE'])\n" +
            "started.touch(); deadline=time.monotonic()+20\n" +
            "while not release.exists() and time.monotonic()<deadline: time.sleep(.025)\n" +
            "assert release.exists(), 'Test did not release merge hook'\n")
        hook.chmod(0o755)
        argv = [sys.executable, str(Path(flow.__file__)), "--root", str(self.root), "--owner", "main",
                "--generation", "1", "integrate", "--claim", "integration-claim", "--token", "secret"]
        for identifier in delivery_ids:
            argv += ["--delivery", identifier]
        env = {**os.environ, "TEST_MERGE_STARTED": str(started), "TEST_MERGE_RELEASE": str(release),
               "PYTHONDONTWRITEBYTECODE": "1"}
        process = subprocess.Popen(argv, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        deadline = time.monotonic() + 6
        while not started.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(.025)
        if not started.exists():
            release.touch()
            out, err = process.communicate(timeout=8)
            self.fail(f"Merge hook did not start: {out} {err}")
        return process, release, argv

    def test_slow_merge_allows_other_process_status_and_single_writer(self):
        delivery, _ = self.accepted()
        self.integration_claim()
        process, release, argv = self.paused_merge([delivery["id"]])
        try:
            state_directory = Path(sys.modules["state"].__file__).parent
            code = ("import sys; sys.path.insert(0," + repr(str(state_directory)) + ")\n"
                "from state import Store\n"
                "s=Store(" + repr(str(self.root)) + ")\n"
                "with s.transaction() as db: s.event(db,'concurrent-short-write',{})\n"
                "print(s.get('claim','integration-claim')['status'])\n")
            started = time.monotonic()
            observer = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=6)
            self.assertEqual(observer.returncode, 0, observer.stderr)
            self.assertLess(time.monotonic() - started, 6)
            self.assertEqual(observer.stdout.strip(), 'active')
            second_writer = subprocess.run(argv, capture_output=True, text=True, timeout=4)
            self.assertNotEqual(second_writer.returncode, 0)
            self.assertIn("writer lock", second_writer.stderr)
            self.assertIsNone(process.poll(), "First Git merge should still be paused")
        finally:
            release.touch()
            out, err = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 0, err)
        record = json.loads(out)
        self.assertEqual(record["status"], "integrated")

    def test_git_child_retains_writer_lock_when_manager_is_killed(self):
        delivery, _ = self.accepted()
        self.integration_claim()
        process, release, argv = self.paused_merge([delivery["id"]])
        try:
            process.kill()
            process.communicate(timeout=4)
            second = subprocess.run(argv, capture_output=True, text=True, timeout=4)
            self.assertNotEqual(second.returncode, 0)
            self.assertIn("writer lock", second.stderr)
        finally:
            release.touch()
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=4)
            deadline = time.monotonic() + 8
            while True:
                try:
                    with flow.integration_writer(self.store):
                        break
                except WorkflowError:
                    if time.monotonic() >= deadline:
                        self.fail("Git child did not release its inherited writer lock")
                    time.sleep(.025)
        self.assertEqual(self.store.get("claim", "integration-claim")["status"], "active")

    def test_lost_fence_during_merge_prevents_next_merge_and_retains_local_result(self):
        first, _ = self.accepted()
        second_worker = self.directory / "second-worker"
        git(self.root, "worktree", "add", "-qb", "codex/second", str(second_worker), self.commit)
        (second_worker / "code/second.txt").write_text("second change")
        git(second_worker, "add", "code/second.txt")
        git(second_worker, "commit", "-qm", "second change")
        second_commit = git(second_worker, "rev-parse", "HEAD")
        second_claim = {**self.claim, "id": "claim-second", "owner": "developer-2", "branch": "codex/second",
                        "worktree": str(second_worker), "ticket": ".scratch/001/issues/03-second.md"}
        with self.store.transaction() as db:
            self.store.put(db, "claim", second_claim["id"], second_claim)
        second = flow.deliver(self.store, "main", 1, second_claim["id"], "secret", second_commit, self.metadata)
        attempt = flow.check(self.store, "main", 1, "checker", [self.argv], ["Host only"], delivery_id=second["id"])
        flow.accept(self.store, "main", 1, second["id"], attempt["id"], "reviewer", "Independent actual check")
        self.integration_claim()
        process, release, _ = self.paused_merge([first["id"], second["id"]])
        try:
            with self.store.transaction() as db:
                claim = self.store.read(db, "claim", "integration-claim")
                self.store.put(db, "claim", claim["id"], {**claim, "coordinator_generation": 2})
        finally:
            release.touch()
            out, err = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 1, err)
        result = json.loads(out)
        self.assertEqual(result["status"], "fenced")
        self.assertFalse(result["journaled"])
        self.assertEqual(len(result["results"]), 1)
        self.assertTrue(Path(result["record_path"]).is_file())
        self.assertEqual(flow.digest(result["record_path"]), result["record_sha256"])
        self.assertEqual(self.store.list("integration"), [])
        with self.assertRaises(WorkflowError):
            flow.ancestor(self.root, second_commit, git(self.root, "rev-parse", "HEAD"))


class ExecuteCleanupTests(unittest.TestCase):
    """Cleanup errors must never replace command execution evidence."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)

    def run_execute(self, argv, timeout=5):
        return flow.execute(argv, self.directory, os.environ.copy(), self.directory / "command.log", timeout)

    def test_nonzero_exit_and_cleanup_permission_error_keep_terminal_metadata(self):
        with mock.patch.object(flow.os, "killpg", side_effect=PermissionError("EPERM")):
            result = self.run_execute([sys.executable, "-c", "raise SystemExit(7)"])
        self.assertEqual(result["exit_code"], 7)
        self.assertIn("EPERM", result["cleanup_error"])
        self.assertTrue(result["cleanup_unknown"])
        self.assertGreaterEqual(result["log_bytes"], 0)
        self.assertEqual(result["log_sha256"], flow.digest(result["log_path"]))
        self.assertTrue(result["ended_at"])

    def test_success_and_cleanup_failure_remain_success_with_separate_error(self):
        with mock.patch.object(flow.os, "killpg", side_effect=PermissionError("denied")):
            result = self.run_execute([sys.executable, "-c", "print('ok')"])
        self.assertEqual(result["exit_code"], 0)
        self.assertIn("denied", result["cleanup_error"])
        self.assertIn("ok", Path(result["log_path"]).read_text())
        self.assertTrue(result["log_sha256"])

    def test_timeout_cleanup_rejection_preserves_timeout_and_result(self):
        with mock.patch.object(flow.os, "killpg", side_effect=PermissionError("EPERM")):
            result = self.run_execute([sys.executable, "-c", "import time; time.sleep(.05)"], timeout=.001)
        self.assertTrue(result["timed_out"])
        self.assertIn("EPERM", result["cleanup_error"])
        self.assertIn("log_sha256", result)

    def test_interrupt_cleanup_rejection_restores_signal_handler(self):
        class Child:
            pid = 123
            returncode = -2

            def __init__(self):
                self.calls = 0

            def wait(self, timeout=None):
                self.calls += 1
                if self.calls == 1:
                    raise KeyboardInterrupt
                return self.returncode

        child = Child()
        previous = flow.signal.getsignal(flow.signal.SIGTERM)
        with mock.patch.object(flow.subprocess, "Popen", return_value=child), \
             mock.patch.object(flow.os, "killpg", side_effect=PermissionError("EPERM")):
            result = self.run_execute(["fake-command"])
        self.assertTrue(result["interrupted"])
        self.assertEqual(result["exit_code"], -2)
        self.assertIn("EPERM", result["cleanup_error"])
        self.assertIs(flow.signal.getsignal(flow.signal.SIGTERM), previous)
        self.assertTrue(result["ended_at"])

    def test_cleanup_rejection_with_unreaped_child_is_bounded_and_unknown(self):
        class StuckChild:
            pid = 456
            returncode = None

            def __init__(self):
                self.wait_timeouts = []

            def wait(self, timeout=None):
                self.wait_timeouts.append(timeout)
                raise subprocess.TimeoutExpired(["stuck"], timeout)

        started = time.monotonic()
        child = StuckChild()
        with mock.patch.object(flow.subprocess, "Popen", return_value=child), \
             mock.patch.object(flow.os, "killpg", side_effect=PermissionError("EPERM")):
            result = self.run_execute(["stuck-command"], timeout=.001)
        self.assertLess(time.monotonic() - started, 1)
        self.assertTrue(result["timed_out"])
        self.assertTrue(result["cleanup_unknown"])
        self.assertIn("final wait timeout", result["cleanup_error"])
        self.assertIsNone(result["exit_code"])
        self.assertTrue(child.wait_timeouts)
        self.assertTrue(all(timeout is not None and timeout > 0 for timeout in child.wait_timeouts))


class IgnoredDependencyCopyTests(unittest.TestCase):
    def _fixture(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(root, ignore_errors=True))
        source = root / "source"; target = root / "snapshot" / "dep"
        source.mkdir(parents=True)
        (source / "input.txt").write_text("locked\n")
        entries = [["input.txt", flow.digest(source / "input.txt"), (source / "input.txt").stat().st_size]]
        manifest = hashlib.sha256()
        for name, file_hash, size in entries:
            manifest.update(name.encode()); manifest.update(b"\0"); manifest.update(file_hash.encode()); manifest.update(b"\0")
        return source, target, {"files": entries, "manifest_sha256": manifest.hexdigest()}

    def test_copy_rechecks_source_and_target_after_copy(self):
        source, target, expected = self._fixture(); real_copy = flow.shutil.copytree
        def copy_then_mutate(src, dst, **kwargs):
            result = real_copy(src, dst, **kwargs); (source / "input.txt").write_text("tampered\n"); return result
        with mock.patch.object(flow.shutil, "copytree", side_effect=copy_then_mutate):
            with self.assertRaisesRegex(flow.WorkflowError, "changed while copying"):
                flow._copy_verified_tree(source, target, expected, "fixture")

    def test_copy_rejects_destination_hash_drift(self):
        source, target, expected = self._fixture(); real_copy = flow.shutil.copytree
        def copy_then_tamper(src, dst, **kwargs):
            result = real_copy(src, dst, **kwargs); (target / "input.txt").write_text("tampered\n"); return result
        with mock.patch.object(flow.shutil, "copytree", side_effect=copy_then_tamper):
            with self.assertRaisesRegex(flow.WorkflowError, "changed while copying"):
                flow._copy_verified_tree(source, target, expected, "fixture")

    def test_copy_rejects_unsafe_symlink_and_path_inventory(self):
        source, target, expected = self._fixture(); (source / "escape").symlink_to(source / "input.txt")
        with self.assertRaisesRegex(flow.WorkflowError, "Symlink"):
            flow._copy_verified_tree(source, target, expected, "fixture")


class CandidateTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        snapshot = {"schema_version": 1, "status": "prepared", "product_files": {"test": "bytes"}}
        fingerprint = hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        snapshot["input_fingerprint"] = fingerprint
        files = {"configuration/sdkconfig": b"CONFIG_TEST=y", "configuration/dependencies.lock": b"lock",
            "flasher_args.json": b'{"flash_files":{"0x10000":"app.bin"}}', "flash_args": b"0x10000 app.bin", "project_description.json": b'{"project_name":"test"}', "test.elf": b"ELF",
            "inputs/input-snapshot.json": json.dumps(snapshot).encode(), "inputs/sdkconfig.original": b"CONFIG_TEST=y", "app.bin": b"firmware bytes"}
        self.manifest = {"schema_version": 1, "status": "built_candidate", "image_kind": "product_candidate",
            "deployed": False, "physical_validation": False, "reliability_fixture": None,
            "patch_set": "production", "input_fingerprint": fingerprint,
            "extensions": {"profile": "standalone", "count": 0, "redistributable": True},
            "flash_files": {"0x10000": "app.bin"}, "artifacts": {}}
        for name, content in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            self.manifest["artifacts"][name] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
        self.write_manifest()

    def write_manifest(self):
        self.manifest['image_identity'] = hashlib.sha256(json.dumps(
            {key: self.manifest.get(key) for key in ('image_kind', 'input_fingerprint', 'patch_set', 'reliability_fixture')},
            sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))

    def test_artifacts_and_fingerprint_checked(self):
        candidate = flow.candidate_manifest(self.root)
        self.assertEqual(candidate["manifest_sha256"], flow.digest(self.root / "manifest.json"))
        (self.root / "app.bin").write_bytes(b"tampered")
        with self.assertRaisesRegex(WorkflowError, "identity"):
            flow.candidate_manifest(self.root)

    def test_candidate_rejects_missing_extensions_metadata(self):
        self.manifest.pop("extensions")
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "extensions metadata is required"):
            flow.candidate_manifest(self.root)

    def test_candidate_rejects_private_extensions(self):
        self.manifest["extensions"] = {"profile": "private", "count": 1, "redistributable": False}
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "blocked from upload"):
            flow.candidate_manifest(self.root)

    def test_candidate_directory_cannot_alias_an_old_archive(self):
        alias = self.root / "old-candidate"
        alias.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(WorkflowError, "symlink"):
            flow.candidate_manifest(alias)

    def test_escape_and_physical_promotion_rejected(self):
        self.manifest["artifacts"]["../escape.bin"] = {"bytes": 1, "sha256": "x"}
        self.write_manifest()
        with self.assertRaisesRegex(WorkflowError, "Unsafe"):
            flow.candidate_manifest(self.root)
        self.manifest["artifacts"].pop("../escape.bin")
        self.manifest["physical_validation"] = True
        self.write_manifest()
        with self.assertRaisesRegex(WorkflowError, "Image identity kind or lifecycle status mismatch"):
            flow.candidate_manifest(self.root)

    def test_fingerprint_cannot_be_inherited_or_relabelled(self):
        self.manifest["input_fingerprint"] = "0" * 64
        self.write_manifest()
        with self.assertRaisesRegex(WorkflowError, "fingerprint"):
            flow.candidate_manifest(self.root)

    def test_flash_map_must_match_actual_archived_arguments(self):
        self.manifest["flash_files"] = {"0x20000": "app.bin"}
        self.write_manifest()
        with self.assertRaisesRegex(WorkflowError, "flasher arguments"):
            flow.candidate_manifest(self.root)

    def test_product_and_test_image_identities_are_not_interchangeable(self):
        self.manifest["reliability_fixture"] = {"mode": "lifecycle", "test_only": True,
                                                   "persistent_preferences_modified": False}
        self.write_manifest()
        with self.assertRaisesRegex(WorkflowError, "Test Image cannot be used as Product Candidate evidence"):
            flow.candidate_manifest(self.root)
        self.manifest["image_kind"] = "test_image"
        self.manifest["status"] = "built_test_image"
        self.write_manifest()
        image = flow.test_image_manifest(self.root)
        self.assertEqual(image["identity_kind"], "test-image")
        self.manifest["reliability_fixture"] = None
        self.write_manifest()
        with self.assertRaisesRegex(WorkflowError, "Test Image"):
            flow.test_image_manifest(self.root)


if __name__ == "__main__":
    unittest.main()
