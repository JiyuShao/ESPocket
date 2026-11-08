"""Real CLI routes and read-only journal queries against isolated Git fixtures."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts/agents"))
from scripts.agents.tests import test_execution_status as fixtures
from scripts.agents.tests import test_coordination as legacy_fixtures
from scripts.agents import state, overview as overview_module

RUN = ROOT / "scripts/agents/run.py"
OVERVIEW = ROOT / "scripts/agents/overview.py"
PRIMITIVE = ROOT / "scripts/agents/execution_status.py"


class EntrypointTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ExecutionStatusTests(methodName="runTest")
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.store = self.fixture.store

    def cli(self, *args, script=RUN, cwd=None, execution_mode=True):
        args = list(args)
        if script == RUN and "overview" in args and execution_mode:
            args.insert(args.index("overview") + 1, "--executions")
        if not any(arg == "--root" or arg.startswith("--root=") for arg in args):
            args = ["--root", str(self.root), *args]
        return subprocess.run([sys.executable, "-B", str(script), *args],
            cwd=cwd or self.root, capture_output=True, text=True, timeout=15)

    def routed(self, *args):
        return self.cli("--root", str(self.root), "execution-status", *args)

    def transition_args(self, target="planned", *, expected="NONE", generation="2"):
        args = ["transition", "--owner", "lead", "--generation", generation,
                "--execution", "task-one", "--to", target, "--expected", expected,
                "--limitation", "offline host fixture; no current live inference"]
        if target == "planned":
            args += ["--ticket", self.fixture.ticket, "--activity", "host"]
        elif target in {"ready", "running"}:
            args += ["--claim", "claim-test"]
        return args

    def snapshot(self):
        with closing(sqlite3.connect(self.store.db_path)) as db:
            rows = list(db.execute("SELECT * FROM objects ORDER BY kind,id"))
            events = list(db.execute("SELECT * FROM events ORDER BY seq"))
        files = {str(p): p.read_bytes() for p in self.root.rglob("*")
                 if p.is_file() and ".git" not in p.parts}
        return rows, events, files

    def assert_cli_error(self, result):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("error", json.loads(result.stdout))
        self.assertNotIn("Traceback", result.stderr)

    def test_real_route_appends_then_history_preserves_old_authorities(self):
        result = self.routed(*self.transition_args())
        self.assertEqual(result.returncode, 0, result.stderr)
        planned = json.loads(result.stdout)
        self.assertEqual(planned["status"], "planned")
        ready = self.routed(*self.transition_args("ready", expected=planned["id"]))
        self.assertEqual(ready.returncode, 0, ready.stderr)
        self.fixture.assert_preserved()
        before = self.snapshot()
        history = self.routed("history", "--execution", "task-one")
        self.assertEqual(history.returncode, 0, history.stderr)
        self.assertEqual([r["status"] for r in json.loads(history.stdout)], ["planned", "ready"])
        self.assertEqual(self.snapshot(), before)

    def test_route_passes_owner_fence_and_cas_errors_unchanged(self):
        planned = self.fixture.planned()
        before = self.snapshot()
        for args in [self.transition_args("ready", expected=planned["id"], generation="1"),
                     self.transition_args("ready", expected="stale-predecessor")]:
            routed = self.routed(*args)
            direct = self.cli("--root", str(self.root), *args, script=PRIMITIVE)
            self.assert_cli_error(routed)
            self.assertEqual((routed.returncode, routed.stdout), (direct.returncode, direct.stdout))
            self.assertEqual(self.snapshot(), before)

    def test_default_root_and_help_are_available_without_mutation(self):
        self.fixture.planned()
        before = self.snapshot()
        history = self.cli("execution-status", "history", "--execution", "task-one")
        self.assertEqual(history.returncode, 0, history.stderr)
        for args, script in [(('overview',), RUN), ((), OVERVIEW),
                             (('--help',), RUN), (('execution-status', '--help'), RUN),
                             (('overview', '--help'), RUN), (('--help',), OVERVIEW)]:
            result = self.cli(*args, script=script)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_default_root_is_tool_checkout_and_legacy_backend_remains_available(self):
        # Run exact current tools from an isolated checkout path so a default-root
        # check cannot open the real shared journal.
        tools = self.root / "scripts/agents"
        tools.mkdir(parents=True)
        for source in (ROOT / "scripts/agents").glob("*.py"):
            shutil.copyfile(source, tools / source.name)
        self.fixture.planned()
        for script, args in [(tools / "run.py", ["execution-status", "history", "--execution", "task-one"]),
                             (tools / "run.py", ["overview", "--executions"]),
                             (tools / "overview.py", [])]:
            before = self.snapshot()
            result = subprocess.run([sys.executable, "-B", str(script), *args], cwd=ROOT,
                capture_output=True, text=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.snapshot(), before)
        for command in ("integration", "device", "control"):
            help_result = subprocess.run([sys.executable, "-B", str(RUN), command, "--help"], capture_output=True, text=True, timeout=15)
            self.assertEqual(help_result.returncode, 0, help_result.stderr)
        old = legacy_fixtures.CoordinationTests(methodName="runTest")
        old.setUp()
        self.addCleanup(old.doCleanups)
        for suffix in (".md", ".html"):
            output = old.root / ("legacy-overview" + suffix)
            result = self.cli("--root", str(old.root), "overview", "--output", str(output), execution_mode=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)["path"], str(output.resolve()))
            self.assertTrue(output.is_file())
            self.assertIn("Matt", output.read_text())
        no_mode = self.cli("overview", "--execution", "missing", execution_mode=False)
        self.assertEqual(no_mode.returncode, 2)
        self.assertIn("--execution requires --executions", no_mode.stderr)
        incompatible = self.cli("overview", "--output", str(self.root / "must-not-write.html"))
        self.assertEqual(incompatible.returncode, 2)
        self.assertFalse((self.root / "must-not-write.html").exists())

    def test_overview_lists_latest_recorded_facts_without_live_inference(self):
        running = self.fixture.running()
        with self.store.transaction() as db:
            state.Store.put(db, "candidate", "old-candidate", {"status": "unverified"})
        # A second execution proves overview groups by execution, not by latest global event.
        fixtures.execution.transition(self.store, "lead", 2, "another-task", "planned",
            expected=None, ticket=self.fixture.ticket, activity="human", limitations=["Recorded only"])
        before = self.snapshot()
        result = self.cli("--root", str(self.root), "overview")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["read_only"])
        self.assertIn("not current live activity", payload["interpretation"])
        self.assertEqual(len(payload["executions"]), 2)
        record = next(item for item in payload["executions"] if item["execution_id"] == "task-one")
        self.assertEqual(record["record_id"], running["id"])
        self.assertEqual(record["recorded_status"], "running")
        self.assertEqual(record["ticket"], self.fixture.ticket)
        self.assertEqual(record["activity"], "host")
        self.assertEqual(record["observed_at"], running["observation"]["observed_at"])
        self.assertEqual(record["coordinator_owner"], "lead")
        self.assertEqual(record["coordinator_generation"], 2)
        self.assertEqual(record["admission"], running["admission"])
        self.assertEqual(record["limitations"], running["limitations"])
        self.assertFalse(set(record) & {"matt_status", "device_pass", "candidate", "live_status"})
        direct = self.cli("--root", str(self.root), "--execution", "task-one", script=OVERVIEW)
        self.assertEqual(direct.returncode, 0, direct.stderr)
        self.assertEqual(json.loads(direct.stdout)["executions"], [record])
        self.assertEqual(self.snapshot(), before)

    def test_empty_journal_and_unknown_execution_are_explicit_and_read_only(self):
        before = self.snapshot()
        empty = self.cli("overview")
        self.assertEqual(empty.returncode, 0, empty.stderr)
        self.assertEqual(json.loads(empty.stdout)["executions"], [])
        self.assert_cli_error(self.cli("overview", "--execution", "missing"))
        self.assertEqual(self.snapshot(), before)

    def test_absent_journal_queries_and_unsupported_commands_create_nothing(self):
        with tempfile.TemporaryDirectory(prefix="overview-no-journal-") as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            for args, script in [(('--root', str(root)), OVERVIEW),
                                 (('--root', str(root), 'overview'), RUN)]:
                self.assert_cli_error(self.cli(*args, script=script))
                self.assertFalse((root / ".agent-runtime").exists())
            for command in ('not-a-command',):
                rejected = self.cli('--root', str(root), command)
                self.assertEqual(rejected.returncode, 2)
                self.assertIn('invalid choice', rejected.stderr)
                self.assertFalse((root / '.agent-runtime').exists())
        before = self.snapshot()
        for args in [('--root', str(self.root), 'overview', '--root', str(self.root)),
                     ('overview', '--root', str(self.root), '--root', '/different')]:
            duplicate = self.cli(*args)
            self.assertEqual(duplicate.returncode, 2)
            self.assertIn('duplicate/conflicting roots', duplicate.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_abbreviated_root_preserves_read_only_dispatch(self):
        with tempfile.TemporaryDirectory(prefix="overview-abbreviated-root-") as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            for args in [("--roo", str(root), "overview", "--executions"),
                         ("overview", "--roo", str(root), "--executions")]:
                result = subprocess.run([sys.executable, "-B", str(RUN), *args],
                    capture_output=True, text=True, timeout=15)
                self.assert_cli_error(result)
                self.assertFalse((root / ".agent-runtime").exists())

    def test_root_after_route_matches_root_before_route(self):
        planned = self.fixture.planned()
        before = self.snapshot()
        for command in [('overview',), ('execution-status', 'history', '--execution', 'task-one')]:
            leading = self.cli('--root', str(self.root), *command)
            following = self.cli(command[0], '--root', str(self.root), *command[1:])
            self.assertEqual(leading.returncode, 0, leading.stderr)
            self.assertEqual(following.returncode, 0, following.stderr)
            first, second = json.loads(leading.stdout), json.loads(following.stdout)
            if isinstance(first, dict):
                first.pop('queried_at'); second.pop('queried_at')
            self.assertEqual(first, second)
        self.assertEqual(self.snapshot(), before)

    def test_corrupt_immutable_file_and_chain_fail_without_repair(self):
        running = self.fixture.running()
        path = Path(running['record_path'])
        path.write_text('{}')
        before = self.snapshot()
        self.assert_cli_error(self.cli('overview'))
        self.assertEqual(self.snapshot(), before)
        # A valid file/index with a broken predecessor must also fail history validation.
        with self.store.transaction() as db:
            row = self.store.read(db, 'execution', running['id'])
            row['previous'] = 'execution-not-predecessor'
            payload = {k: v for k, v in row.items() if k not in {'record_path', 'record_sha256'}}
            raw = (state.canonical_json(payload) + '\n').encode()
            path.write_bytes(raw)
            row['record_sha256'] = hashlib.sha256(raw).hexdigest()
            self.store.put(db, 'execution', row['id'], row)
        before = self.snapshot()
        self.assert_cli_error(self.cli('overview', '--execution', 'task-one'))
        self.assertEqual(self.snapshot(), before)

    def test_malformed_index_and_unknown_status_report_errors_without_repair(self):
        planned = self.fixture.planned()
        with self.store.transaction() as db:
            row = self.store.read(db, 'execution', planned['id'])
            row['status'] = 'physical-pass'
            payload = {k: v for k, v in row.items() if k not in {'record_path', 'record_sha256'}}
            raw = (state.canonical_json(payload) + '\n').encode()
            Path(row['record_path']).write_bytes(raw)
            row['record_sha256'] = hashlib.sha256(raw).hexdigest()
            self.store.put(db, 'execution', row['id'], row)
        before = self.snapshot()
        self.assert_cli_error(self.cli('overview'))
        self.assertEqual(self.snapshot(), before)
        for update in ({"status": None}, {"revision": "invalid"}, {"limitations": None}, {"ticket": None}):
            with self.store.transaction() as db:
                malformed = {**payload, **update}
                raw = (state.canonical_json(malformed) + '\n').encode()
                Path(row['record_path']).write_bytes(raw)
                self.store.put(db, 'execution', row['id'], {**malformed,
                    'record_path': row['record_path'], 'record_sha256': hashlib.sha256(raw).hexdigest()})
            before = self.snapshot()
            self.assert_cli_error(self.cli('overview'))
            self.assertEqual(self.snapshot(), before)
        with self.store.transaction() as db:
            db.execute("UPDATE objects SET payload='not JSON' WHERE kind='execution'")
        before = self.snapshot()
        self.assert_cli_error(self.cli('overview'))
        self.assertEqual(self.snapshot(), before)

    def test_history_and_overview_reject_alias_and_counterfeit_index_without_repair(self):
        for alias_key in (True, False):
            with self.subTest(alias_key=alias_key):
                # Each corrupt fixture is retained unchanged by every public query route.
                self.setUp()
                planned = self.fixture.planned()
                with self.store.transaction() as db:
                    counterfeit = dict(self.store.read(db, "execution", planned["id"]))
                    counterfeit.update(execution_id="forged-alias", status="succeeded")
                    self.store.put(db, "execution", "execution-corrupt-alias" if alias_key else planned["id"], counterfeit)
                before = self.snapshot()
                for args, script in [(("execution-status", "history", "--execution", "forged-alias"), RUN),
                                     (("overview", "--execution", "forged-alias"), RUN),
                                     (("overview",), RUN), (("--execution", "forged-alias"), OVERVIEW)]:
                    self.assert_cli_error(self.cli(*args, script=script))
                    self.assertEqual(self.snapshot(), before)
                self.assertEqual(json.loads(Path(planned["record_path"]).read_text())["status"], "planned")

    def test_overview_uses_one_database_snapshot_across_execution_histories(self):
        self.fixture.planned()
        another = fixtures.execution.transition(self.store, "lead", 2, "another-task", "planned",
            expected=None, ticket=self.fixture.ticket, activity="human", limitations=["Recorded only"])
        with closing(sqlite3.connect(self.store.db_path)) as db:
            db.execute("PRAGMA journal_mode=WAL")
        original = fixtures.execution.history
        calls = []
        def concurrent_history(journal, identifier):
            if not calls:
                fixtures.execution.transition(self.store, "lead", 2, "another-task", "blocked",
                    expected=another["id"], reason="External concurrent update", responsible="operator",
                    next_action="Reconcile", recovery_conditions="New evidence", limitations=["Recorded only"])
            calls.append(identifier)
            return original(journal, identifier)
        with mock.patch.object(overview_module.execution_status, "history", side_effect=concurrent_history):
            result = overview_module.execution_projection(self.root)
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(row["recorded_status"] == "planned" for row in result["executions"]))
        self.assertEqual(original(self.store, "another-task")[-1]["status"], "blocked")

    def test_linked_worktree_resolves_existing_primary_journal_read_only(self):
        self.fixture.planned()
        subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=Fixture',
                        '-c', 'user.email=fixture@example.invalid', 'commit', '--allow-empty', '-qm', 'fixture'], check=True)
        linked = self.root / 'linked'
        subprocess.run(['git', '-C', str(self.root), 'worktree', 'add', '--detach', '-q', str(linked)], check=True)
        before = self.snapshot()
        result = self.cli('--root', str(linked), 'overview')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['root'], str(self.root.resolve()))
        self.assertFalse((linked / '.agent-runtime').exists())
        self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
