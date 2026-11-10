"""Exercise PR delivery failures, head fencing and real CLI exit semantics."""
import copy
import contextlib
import io
from unittest.mock import patch
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pr_checks
from github_api import GitHubAPIError


class API:
    owner, repo = "owner", "repo"

    def __init__(self, responses, runs=None):
        self.responses = list(responses)
        self.calls = []
        self.runs = runs or {"check_runs": []}

    def _request(self, method, path):
        self.calls.append((method, path))
        return self.responses.pop(0)

    def check_runs(self, head):
        self.calls.append(("checks", head))
        return self.runs


class PRChecksTests(unittest.TestCase):
    def setUp(self):
        self.head = "a" * 40
        self.clock = "2026-10-25T10:00:00Z"
        self.policy = {"required_checks": ["validate", "build"]}
        self.pr = {"number": 6, "state": "open", "draft": True, "changed_files": 1,
                   "mergeable": True, "mergeable_state": "clean",
                   "head": {"sha": self.head, "ref": "feature/test"},
                   "base": {"sha": "b" * 40, "ref": "develop", "repo": {"full_name": "owner/repo"}}}
        self.observation = {"schema_version": 1, "repository": "owner/repo", "observed_at": self.clock,
                            "pull_request": self.pr, "checks_head_sha": self.head, "statuses": [],
                            "files": ["firmware/main/app.cpp"],
                            "check_runs": [self.check_run(1, "validate"), self.check_run(2, "build")]}

    def check_run(self, identifier, name, conclusion="success", suite=None, status="completed"):
        return {"id": identifier, "name": name, "head_sha": "a" * 40,
                "status": status, "conclusion": conclusion,
                "check_suite": {"id": suite or identifier}, "app": {"id": 123},
                "details_url": "https://example.invalid/job/" + str(identifier)}

    def plan(self, **kwargs):
        return pr_checks.plan(self.observation, self.policy, expected_repository="owner/repo",
                              expected_number=6, at=self.clock, **kwargs)

    def disabled_policy(self):
        self.policy.update(cloud_ci="user_disabled", decision_id="user-decision-1",
                           reason="User disabled paid cloud execution")

    def test_disabled_cloud_never_passes_or_interprets_historical_failures(self):
        self.disabled_policy()
        for rows in ([], [self.check_run(1, "validate", "failure")],
                     [self.check_run(1, "validate", None, status="queued")]):
            self.observation["check_runs"] = rows
            before = copy.deepcopy(self.observation)
            self.assertEqual(self.plan()["actions"][0]["action"], "mark_pr_ready")
            self.pr["draft"] = False
            result = self.plan()
            self.assertEqual(result["state"], "user_disabled")
            self.assertFalse(result["ci_passed"])
            self.assertTrue(result["can_finish"])
            self.assertEqual(result["actions"], [])
            self.pr["draft"] = True
            self.assertEqual(self.observation, before)

    def test_disabled_cloud_keeps_policy_identity_freshness_and_lifecycle_guards(self):
        self.disabled_policy()
        original = copy.deepcopy(self.policy)
        for fields in ({"decision_id": ""}, {"reason": None}, {"required_checks": []},
                       {"required_suites": [{"workflow": "x", "events": []}]},
                       {"conditional_checks": [{"name": "build", "paths": 2}]},
                       {"accepted_conclusions": {"build": ["failure"]}}, {"cloud_ci": []}):
            self.policy = {**original, **fields}
            with self.assertRaises(ValueError):
                self.plan()
        self.policy = original
        for fields in ({"repository": "wrong/repo"}, {"checks_head_sha": "c" * 40},
                       {"observed_at": "2026-10-24T00:00:00Z"}):
            before = copy.deepcopy(self.observation)
            self.observation.update(fields)
            with self.assertRaises(ValueError):
                self.plan()
            self.observation = before
        self.pr = self.observation["pull_request"]
        self.assertEqual(self.plan(expected_head="c" * 40)["actions"][0]["action"], "refresh_pr_evidence")
        self.pr["state"] = "closed"
        self.assertEqual(self.plan()["actions"][0]["action"], "reconcile_pr_state")
        self.pr["state"] = "invalid"
        with self.assertRaises(ValueError):
            self.plan()

    def test_disabled_observer_reads_only_live_pr_identity_and_detects_drift(self):
        self.disabled_policy()
        api = API([self.pr, self.pr])
        snapshot = pr_checks.observe(api, 6, policy=self.policy)
        self.assertEqual(api.calls, [("GET", "repos/owner/repo/pulls/6")] * 2)
        self.assertEqual(snapshot["check_runs"], [])
        self.assertEqual(snapshot["checks_head_sha"], self.head)
        changed = copy.deepcopy(self.pr)
        changed["head"]["sha"] = "c" * 40
        with self.assertRaises(GitHubAPIError):
            pr_checks.observe(API([self.pr, changed]), 6, policy=self.policy)
        # The same empty evidence still fails under the normal strict policy.
        result = pr_checks.plan(snapshot, {"required_checks": ["validate"]},
            expected_repository="owner/repo", expected_number=6, at=snapshot["observed_at"])
        self.assertEqual(result["state"], "missing")
        self.assertFalse(result["ci_passed"])

    def test_observe_cli_loads_disabled_policy_and_fails_closed_on_bad_policy(self):
        self.disabled_policy()
        with tempfile.TemporaryDirectory() as tmp:
            policy_path = Path(tmp) / "policy.json"
            policy_path.write_text(json.dumps(self.policy))
            api = API([self.pr, self.pr])
            args = ["observe", "--owner", "owner", "--repo", "repo", "--pr", "6",
                    "--policy", str(policy_path)]
            output = io.StringIO()
            with patch.object(pr_checks, "GitHubAPI", return_value=api), contextlib.redirect_stdout(output):
                self.assertEqual(pr_checks.main(args), 0)
            snapshot = json.loads(output.getvalue())
            self.assertEqual(snapshot["checks_head_sha"], self.head)
            self.assertEqual(len(api.calls), 2)
            policy_path.write_text(json.dumps({"cloud_ci": "user_disabled"}))
            api.calls.clear()
            with patch.object(pr_checks, "GitHubAPI", return_value=api), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(pr_checks.main(args), 2)
            self.assertEqual(api.calls, [])

    def test_text_merge_gate_preserves_normal_ci_and_draft_policy_semantics(self):
        for mergeable, state in ((False, "dirty"), (None, "unknown"), (True, "unknown"), (None, None)):
            self.pr.update(mergeable=mergeable, mergeable_state=state)
            result = self.plan()
            self.assertTrue(result["ci_passed"])
            self.assertFalse(result["git_merge_passed"])
            self.assertFalse(result["can_finish"])
            self.assertNotIn("mark_pr_ready", [a["action"] for a in result["actions"]])
        self.pr.update(mergeable=True, mergeable_state="blocked")
        self.assertEqual(self.plan()["actions"][0]["action"], "mark_pr_ready")
        self.pr.update(mergeable=False, mergeable_state="dirty")
        self.observation["check_runs"][0]["conclusion"] = "failure"
        self.assertEqual(self.plan()["actions"][0]["action"], "inspect_failed_ci")
        self.assertFalse(self.plan()["ci_passed"])

    def test_base_and_ref_identity_are_fenced_and_changes_during_read_fail(self):
        result = self.plan(expected_base="c" * 40)
        self.assertEqual(result["state"], "base_changed")
        self.assertFalse(result["git_merge_passed"])
        self.disabled_policy()
        for side, field, value in (("base", "sha", "c" * 40), ("head", "sha", "c" * 40),
                                   ("base", "ref", "other"), ("head", "ref", "other")):
            changed = copy.deepcopy(self.pr)
            changed[side][field] = value
            with self.assertRaises(GitHubAPIError):
                pr_checks.observe(API([self.pr, changed]), 6, policy=self.policy)
        del self.pr["base"]["ref"]
        with self.assertRaisesRegex(ValueError, "ref evidence"):
            self.plan()

    def test_expected_refs_reject_same_sha_redirection_before_ready_or_merged(self):
        for side, wrong in (("base", "main"), ("head", "other-branch")):
            original = self.pr[side]["ref"]
            self.pr[side]["ref"] = wrong
            for disabled in (False, True):
                policy = copy.deepcopy(self.policy)
                if disabled:
                    policy.update(cloud_ci="user_disabled", decision_id="offline", reason="offline fixture")
                for state, draft in (("open", True), ("open", False), ("closed", False)):
                    self.pr.update(state=state, draft=draft, merged=state == "closed")
                    result = pr_checks.plan(self.observation, policy,
                        expected_repository="owner/repo", expected_number=6, at=self.clock,
                        expected_base_ref="develop", expected_head_ref="feature/test")
                    self.assertFalse(result["can_finish"])
                    self.assertFalse(result["git_merge_passed"])
                    self.assertEqual(result["actions"][0]["action"], "reconcile_pr_identity")
            self.pr[side]["ref"] = original

    def test_green_draft_requires_ready_action_before_delivery_can_finish(self):
        result = self.plan()
        self.assertTrue(result["ci_passed"])
        self.assertFalse(result["can_finish"])
        self.assertEqual(result["actions"][0]["action"], "mark_pr_ready")
        self.pr["draft"] = False
        result = self.plan()
        self.assertTrue(result["can_finish"])
        self.assertEqual(result["waiting"], [{"reason": "await_user_merge", "pr": 6}])

    def test_empty_or_missing_check_never_counts_as_green(self):
        self.observation["check_runs"] = []
        result = self.plan()
        self.assertEqual(result["state"], "missing")
        self.assertFalse(result["ci_passed"])
        self.assertEqual(result["actions"][0]["missing"], ["build", "validate"])

    def test_running_is_follow_work_not_success_or_failure(self):
        self.observation["check_runs"][0].update(status="in_progress", conclusion=None)
        result = self.plan()
        self.assertFalse(result["can_finish"])
        self.assertEqual(result["actions"][0]["action"], "follow_pr_ci")

    def test_green_push_does_not_hide_failed_pr_suite_with_same_job_name(self):
        self.observation["check_runs"].extend([
            self.check_run(3, "validate", "failure", suite=31), self.check_run(4, "validate", suite=41)])
        result = self.plan()
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["actions"][0]["checks"][0]["id"], 3)

    def test_rerun_replaces_only_its_own_suite_and_preserves_input(self):
        self.observation["check_runs"].extend([
            self.check_run(3, "validate", "failure", suite=31), self.check_run(4, "validate", suite=31)])
        before = copy.deepcopy(self.observation)
        self.assertTrue(self.plan()["ci_passed"])
        self.assertEqual(self.observation, before)

    def test_failed_retries_keep_fault_identity_until_head_changes(self):
        self.observation["check_runs"][0]["conclusion"] = "timed_out"
        a = self.plan()["actions"][0]["fault_id"]
        self.observation["check_runs"][0]["id"] = 9
        self.assertEqual(self.plan()["actions"][0]["fault_id"], a)

    def test_cancellation_timeout_and_action_required_require_diagnosis(self):
        for failure in ["failure", "cancelled", "timed_out", "action_required", "startup_failure"]:
            with self.subTest(failure=failure):
                self.observation["check_runs"][0]["conclusion"] = failure
                self.assertEqual(self.plan()["actions"][0]["action"], "inspect_failed_ci")

    def test_head_update_invalidates_former_green_candidate(self):
        result = self.plan(expected_head="c" * 40)
        self.assertEqual(result["state"], "head_changed")
        self.assertFalse(result["ci_passed"])
        self.observation["check_runs"][0]["head_sha"] = "c" * 40
        with self.assertRaisesRegex(ValueError, "another commit"):
            self.plan()

    def test_stale_wrong_repository_and_wrong_head_evidence_are_rejected(self):
        for mutate in [lambda: self.observation.update(observed_at="2026-10-24T10:00:00Z"),
                       lambda: self.observation.update(repository="wrong/repo"),
                       lambda: self.observation.update(checks_head_sha="c" * 40)]:
            before = copy.deepcopy(self.observation)
            mutate()
            with self.assertRaises(ValueError):
                self.plan()
            self.observation = before

    def test_skipped_and_neutral_need_explicit_per_context_policy(self):
        for conclusion in ["skipped", "neutral"]:
            self.observation["check_runs"][0]["conclusion"] = conclusion
            self.assertEqual(self.plan()["state"], "unknown")
            self.policy["accepted_conclusions"] = {"validate": ["success", conclusion]}
            self.assertTrue(self.plan()["ci_passed"])
            self.policy.pop("accepted_conclusions")
        self.policy["accepted_conclusions"] = {"validate": ["failure"]}
        with self.assertRaises(ValueError):
            self.plan()

    def test_legacy_commit_status_failure_and_pending_are_not_lost(self):
        self.observation["statuses"] = [{"id": 10, "context": "legacy", "state": "error"}]
        self.assertEqual(self.plan()["state"], "failed")
        self.observation["statuses"].append({"id": 11, "context": "legacy", "state": "pending"})
        self.assertEqual(self.plan()["state"], "pending")

    def test_docs_only_profile_does_not_require_untriggered_firmware_build(self):
        self.policy = {"required_checks": ["validate"],
                       "conditional_checks": [{"name": "build", "paths": ["firmware/**"]}]}
        self.observation["check_runs"] = [self.check_run(1, "validate")]
        self.assertEqual(self.plan()["state"], "missing")
        self.observation["files"] = ["docs/README.md"]
        self.assertTrue(self.plan()["ci_passed"])
        self.observation.pop("files")
        with self.assertRaises(ValueError):
            self.plan()

    def test_closed_pr_is_reconciled_not_implicitly_delivered(self):
        self.pr.update(state="closed", merged=False)
        self.assertEqual(self.plan()["actions"][0]["action"], "reconcile_pr_state")

    def test_live_observation_paginates_and_detects_midflight_head_change(self):
        runs = {"check_runs": self.observation["check_runs"], "total_count": 2}
        workflows = {"total_count": 0, "workflow_runs": []}
        api = API([self.pr, runs, workflows, [], [{"filename": "firmware/main/app.cpp"}], self.pr])
        snapshot = pr_checks.observe(api, 6)
        self.assertEqual(snapshot["checks_head_sha"], self.head)
        self.assertEqual(snapshot["files"], ["firmware/main/app.cpp"])
        self.assertIn("filter=all", api.calls[1][1])
        self.assertTrue(all(method in {"GET", "checks"} for method, path in api.calls))
        changed = copy.deepcopy(self.pr)
        changed["head"]["sha"] = "c" * 40
        api = API([self.pr, runs, workflows, [], [{"filename": "firmware/main/app.cpp"}], changed])
        with self.assertRaisesRegex(GitHubAPIError, "changed"):
            pr_checks.observe(api, 6)
        compare = {"status": "ahead", "ahead_by": 1, "behind_by": 0,
                   "total_commits": 1, "base_commit": {"sha": "b" * 40},
                   "merge_base_commit": {"sha": "b" * 40},
                   "commits": [{"sha": self.head}],
                   "files": [{"filename": "docs/README.md"}]}
        api = API([self.pr, runs, workflows, [], [{"filename": "firmware/main/app.cpp"}], self.pr, compare])
        snapshot = pr_checks.observe(api, 6, "b" * 40)
        self.assertEqual(snapshot["push_base_sha"], "b" * 40)
        self.assertEqual(snapshot["push_files"], ["docs/README.md"])
        self.assertIn("per_page=100", api.calls[-1][1])
        api = API([[{"id": i} for i in range(100)], [{"id": 100}]])
        self.assertEqual(len(pr_checks.pages(api, "path")), 101)

    def test_compare_rejects_non_ancestor_or_incomplete_file_proof(self):
        base = "b" * 40
        valid = {"status": "ahead", "ahead_by": 1, "behind_by": 0,
                 "total_commits": 1, "base_commit": {"sha": base},
                 "merge_base_commit": {"sha": base},
                 "commits": [{"sha": self.head}], "files": []}
        for field, value in (("status", "diverged"), ("behind_by", 1),
                             ("total_commits", 2), ("commits", [])):
            candidate = copy.deepcopy(valid)
            candidate[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                pr_checks.compare_files(API([candidate]), "repos/owner/repo", base, self.head)

        candidate = copy.deepcopy(valid)
        candidate["files"] = [{"filename": str(i)} for i in range(300)]
        with self.assertRaisesRegex(ValueError, "truncated"):
            pr_checks.compare_files(API([candidate]), "repos/owner/repo", base, self.head)

    def test_compare_accepts_real_schema_and_validates_identical_interval(self):
        import json
        real_path = Path(".agent-runtime/supervision/20261025-1527-real-compare.json")
        if real_path.exists():
            real = json.loads(real_path.read_text())["response"]
        else:
            real = {"status": "ahead", "ahead_by": 1, "behind_by": 0,
                    "total_commits": 1, "base_commit": {"sha": "b" * 40},
                    "merge_base_commit": {"sha": "b" * 40},
                    "commits": [{"sha": "a" * 40}], "files": [{"filename": "docs/README.md"}]}
        files = pr_checks.compare_files(API([real]), "repos/owner/repo", real["base_commit"]["sha"], real["commits"][-1]["sha"])
        self.assertEqual(len(files), len(real["files"]))
        base = "b" * 40
        identical = {"status": "identical", "ahead_by": 0, "behind_by": 0,
                     "total_commits": 0, "base_commit": {"sha": base},
                     "merge_base_commit": {"sha": base}, "commits": [], "files": []}
        self.assertEqual(pr_checks.compare_files(API([identical]), "repos/owner/repo", base, base), [])
        identical["files"] = [{"filename": "unexpected"}]
        with self.assertRaises(ValueError):
            pr_checks.compare_files(API([identical]), "repos/owner/repo", base, base)

    def compare_pages(self, total):
        base = "b" * 40
        shas = [f"{index + 1:040x}" for index in range(total)]
        if shas:
            shas[-1] = self.head
        metadata = {"status": "ahead" if total else "identical", "ahead_by": total,
                    "behind_by": 0, "total_commits": total,
                    "base_commit": {"sha": base}, "merge_base_commit": {"sha": base}}
        values = [{**copy.deepcopy(metadata), "commits": [{"sha": sha} for sha in shas[start:start + 100]]}
                  for start in range(0, max(total, 1), 100)]
        values[0]["files"] = [{"filename": "docs/README.md"}] if total else []
        return values

    def compare_transport(self, responses):
        # Exercise the production GitHub JSON transport and real compare logic.
        from urllib.error import URLError
        calls = []
        values = iter(responses)

        def opener(request, timeout):
            calls.append(request.full_url)
            value = next(values)
            if isinstance(value, URLError):
                raise value

            class Response:
                def read(self):
                    return json.dumps(value).encode()

            return Response()

        return pr_checks.GitHubAPI("owner", "repo", token="fixture", opener=opener), calls

    def test_compare_complete_pages_preserve_first_page_files_and_stop_at_total(self):
        for total in (1, 100, 101, 119, 127, 200, 10000):
            with self.subTest(total=total):
                values = self.compare_pages(total)
                api, calls = self.compare_transport(values)
                before = copy.deepcopy(values)
                self.assertEqual(pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head),
                                 ["docs/README.md"])
                self.assertEqual(len(calls), (total + 99) // 100)
                self.assertTrue(all(url.endswith(f"per_page=100&page={page}")
                                    for page, url in enumerate(calls, 1)))
                self.assertEqual(values, before)

    def test_observe_collects_complete_compare_through_real_transport(self):
        values = self.compare_pages(119)
        prefix = [self.pr, {"total_count": 1, "check_runs": [self.check_run(1, "validate")]},
                  {"total_count": 0, "workflow_runs": []}, [],
                  [{"filename": "docs/README.md"}], self.pr]
        api, calls = self.compare_transport(prefix + values)
        snapshot = pr_checks.observe(api, 6, "b" * 40)
        self.assertEqual(snapshot["push_base_sha"], "b" * 40)
        self.assertEqual(snapshot["push_files"], ["docs/README.md"])
        self.assertEqual(snapshot["checks_head_sha"], self.head)
        self.assertTrue(calls[-1].endswith("per_page=100&page=2"))
        values[-1]["commits"] = []
        api, _ = self.compare_transport(prefix + values)
        with self.assertRaises(ValueError):
            pr_checks.observe(api, 6, "b" * 40)

    def test_compare_later_page_metadata_drift_is_rejected(self):
        changes = (("status", "identical"), ("ahead_by", 102), ("behind_by", 1),
                   ("total_commits", 102), ("base_commit", {"sha": "c" * 40}),
                   ("merge_base_commit", {"sha": "c" * 40}))
        for field, value in changes:
            with self.subTest(field=field):
                values = self.compare_pages(101)
                values[1][field] = value
                api, calls = self.compare_transport(values)
                with self.assertRaises(ValueError):
                    pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)
                self.assertEqual(len(calls), 2)
        values = self.compare_pages(101)
        values[1].update(ahead_by=102, total_commits=102)
        api, _ = self.compare_transport(values)
        with self.assertRaisesRegex(ValueError, "changing"):
            pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)

    def test_compare_rejects_empty_short_oversized_and_missing_commit_pages(self):
        for page, batch in ((0, []), (0, [{"sha": "1" * 40}] * 99), (1, []),
                            (1, [{"sha": "1" * 40}] * 2), (1, None), (1, [None]),
                            (1, [{"sha": "invalid"}])):
            with self.subTest(page=page, batch=batch):
                values = self.compare_pages(101)
                values[page]["commits"] = batch
                api, _ = self.compare_transport(values)
                with self.assertRaises(ValueError):
                    pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)
        values = self.compare_pages(201)
        del values[1]
        api, calls = self.compare_transport(values)
        with self.assertRaises(ValueError):
            pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)
        self.assertEqual(len(calls), 2)

    def test_compare_rejects_duplicate_commits_wrong_last_head_and_page_exception(self):
        for duplicate_page in (0, 1):
            values = self.compare_pages(201)
            values[duplicate_page]["commits"][0] = copy.deepcopy(values[0]["commits"][1])
            api, _ = self.compare_transport(values)
            with self.subTest(duplicate_page=duplicate_page), self.assertRaisesRegex(ValueError, "duplicate"):
                pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)
        values = self.compare_pages(101)
        values[1]["commits"][-1]["sha"] = "c" * 40
        api, _ = self.compare_transport(values)
        with self.assertRaisesRegex(ValueError, "head SHA"):
            pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)
        from urllib.error import URLError
        api, calls = self.compare_transport([self.compare_pages(101)[0], URLError("offline")])
        with self.assertRaises(GitHubAPIError):
            pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)
        self.assertEqual(len(calls), 2)

    def test_compare_rejects_pagination_limit_and_preserves_files_cap(self):
        for total in (True, -1, "101", 10001):
            values = self.compare_pages(101)
            values[0].update(ahead_by=total, total_commits=total)
            api, calls = self.compare_transport(values)
            with self.subTest(total=total), self.assertRaises(ValueError):
                pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)
            self.assertEqual(len(calls), 1)
        values = self.compare_pages(101)
        values[0]["files"] = [{"filename": str(index)} for index in range(299)]
        api, _ = self.compare_transport(values)
        self.assertEqual(len(pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)), 299)
        values = self.compare_pages(101)
        values[0]["files"] = [{"filename": str(index)} for index in range(300)]
        api, _ = self.compare_transport(values)
        with self.assertRaisesRegex(ValueError, "truncated"):
            pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)
        for files in (None, [None], [{"filename": 1}]):
            values = self.compare_pages(101)
            values[0]["files"] = files
            api, _ = self.compare_transport(values)
            with self.subTest(files=files), self.assertRaises(ValueError):
                pr_checks.compare_files(api, "repos/owner/repo", "b" * 40, self.head)

    def test_incomplete_check_page_cannot_produce_green(self):
        api = API([{"total_count": 2, "check_runs": [self.check_run(1, "validate")]}])
        with self.assertRaisesRegex(ValueError, "incomplete"):
            pr_checks.check_runs(api, "repos/owner/repo", self.head)

    def test_missing_pr_event_cannot_be_hidden_by_green_push_or_another_app(self):
        self.policy["required_suites"] = [{"workflow": "host.yml", "events": ["push", "pull_request"],
                                          "checks": ["validate"]}]
        self.observation["workflow_runs"] = [{"id": 1, "head_sha": self.head,
             "path": "host.yml", "event": "push", "check_suite_id": 1,
             "status": "completed", "conclusion": "success"}]
        self.observation["check_runs"][0]["app"] = {"slug": "github-actions"}
        result = self.plan()
        self.assertEqual(result["actions"][0]["missing_suites"], [
            {"workflow": "host.yml", "event": "pull_request", "check": "validate"}])
        self.observation["workflow_runs"].append({"id": 2, "head_sha": self.head,
             "path": "host.yml", "event": "pull_request", "check_suite_id": 3,
             "pull_requests": [{"number": 6}], "status": "completed", "conclusion": "success"})
        self.observation["check_runs"].append(self.check_run(3, "validate"))
        self.assertEqual(self.plan()["state"], "missing")
        self.observation["check_runs"][-1]["app"] = {"slug": "github-actions"}
        self.assertTrue(self.plan()["ci_passed"])
        self.observation["workflow_runs"][-1].update(status="in_progress", conclusion=None)
        self.assertEqual(self.plan()["actions"][0]["action"], "follow_pr_ci")
        self.observation["workflow_runs"][-1].update(status="completed", conclusion="failure")
        self.assertEqual(self.plan()["actions"][0]["action"], "inspect_failed_ci")
        self.observation["workflow_runs"][-1]["pull_requests"] = [{"number": 5}]
        self.assertEqual(self.plan()["state"], "missing")

    def test_push_path_filter_uses_push_interval_files(self):
        self.policy = {
            "required_checks": ["validate"],
            "required_suites": [{
                "workflow": "firmware.yml", "events": ["push", "pull_request"],
                "checks": ["build"], "paths": ["firmware/**"]
            }],
        }
        self.observation["files"] = ["firmware/main/app.cpp"]
        self.observation["push_files"] = ["docs/README.md"]
        self.observation["workflow_runs"] = [{
            "id": 10, "head_sha": self.head, "path": "firmware.yml", "event": "push",
            "check_suite_id": 10, "status": "completed", "conclusion": "success"
        }]
        self.observation["check_runs"] = [self.check_run(1, "validate")]
        result = self.plan()
        self.assertEqual(result["state"], "missing")
        self.assertEqual(result["actions"][0]["missing_suites"], [
            {"workflow": "firmware.yml", "event": "pull_request", "check": "build"}
        ])

    def test_push_path_filter_rejects_missing_push_files_evidence(self):
        self.policy = {
            "required_checks": ["validate"],
            "required_suites": [{
                "workflow": "firmware.yml", "events": ["push"],
                "checks": ["build"], "paths": ["firmware/**"]
            }],
        }
        self.observation["files"] = ["firmware/main/app.cpp"]
        self.observation["workflow_runs"] = []
        self.observation.pop("push_files", None)
        with self.assertRaisesRegex(ValueError, "push changed-file evidence"):
            self.plan()

    def test_actions_failure_keeps_failed_step_and_checks_job_identity(self):
        run = self.check_run(1, "validate", "failure")
        run.update(app={"slug": "github-actions"},
                   details_url="https://github.com/owner/repo/actions/runs/10/job/20")
        job = {"id": 20, "run_id": 10, "head_sha": self.head,
               "check_run_url": "https://api.github.com/repos/owner/repo/check-runs/1",
               "steps": [{"name": "Host checks", "conclusion": "failure"}]}
        evidence = pr_checks.failure_evidence(API([run, [], job]), 1, self.head)
        self.assertEqual(evidence["job"]["steps"][0]["name"], "Host checks")
        job["head_sha"] = "c" * 40
        with self.assertRaises(GitHubAPIError):
            pr_checks.failure_evidence(API([run, [], job]), 1, self.head)

    def test_failure_evidence_is_head_fenced_before_annotation_fetch(self):
        run = self.check_run(1, "validate", "failure")
        api = API([run, [{"message": "retained failure"}]])
        evidence = pr_checks.failure_evidence(api, 1, self.head)
        self.assertEqual(evidence["annotations"][0]["message"], "retained failure")
        api = API([run])
        with self.assertRaises(GitHubAPIError):
            pr_checks.failure_evidence(api, 1, "c" * 40)
        self.assertEqual(len(api.calls), 1)

    def test_cli_preserves_action_and_invalid_evidence_exit_codes_without_writes(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            observation, policy = root / "observation.json", root / "policy.json"
            observation.write_text(json.dumps(self.observation))
            policy.write_text(json.dumps(self.policy))
            before = {p.name: p.read_bytes() for p in root.iterdir()}
            args = [sys.executable, "-B", pr_checks.__file__, "plan", "--observation", str(observation),
                    "--policy", str(policy), "--repository", "owner/repo", "--pr", "6", "--at", self.clock]
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
            self.assertTrue(json.loads(result.stdout)["offline_replay"])
            self.assertEqual(before, {p.name: p.read_bytes() for p in root.iterdir()})
            args[-1] = "2026-10-26T10:00:00Z"
            result = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
