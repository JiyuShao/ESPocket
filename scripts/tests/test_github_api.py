import io
import errno
import json
from pathlib import Path
import socket
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.error import HTTPError, URLError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from github_api import GitHubAPI, GitHubAPIError, main


class Response:
    def __init__(self, value):
        self.value = value

    def read(self):
        return json.dumps(self.value).encode()


class FakeOpener:
    def __init__(self, responses=None, error=None):
        self.responses = list(responses or [])
        self.error = error
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append(request)
        if self.error:
            raise self.error
        return Response(self.responses.pop(0))


class GitHubAPITests(unittest.TestCase):
    def test_missing_token_is_classified_without_request(self):
        api = GitHubAPI("o", "r", token="", opener=FakeOpener())
        with self.assertRaisesRegex(GitHubAPIError, "GITHUB_API_TOKEN") as ctx:
            api.repository()
        self.assertEqual(ctx.exception.category, "authentication")

    def test_http_and_network_errors_are_classified(self):
        response = HTTPError("https://example", 403, "forbidden", {}, io.BytesIO(b"secret"))
        with self.assertRaises(GitHubAPIError) as ctx:
            GitHubAPI("o", "r", token="x", opener=FakeOpener(error=response)).repository()
        self.assertEqual((ctx.exception.category, ctx.exception.status), ("permission", 403))
        with self.assertRaises(GitHubAPIError) as ctx:
            GitHubAPI("o", "r", token="x", opener=FakeOpener(error=URLError("offline"))).repository()
        self.assertEqual(ctx.exception.category, "transport")

    def test_network_failure_categories_preserve_safe_cause_audit(self):
        fixtures = (
            (URLError(socket.gaierror(8, "resolver detail")), "dns"),
            (URLError(socket.timeout("socket detail")), "timeout"),
            (URLError(PermissionError(errno.EPERM, "permission detail")), "permission"),
            (URLError(OSError(errno.ECONNRESET, "transport detail")), "transport"),
        )
        for failure, category in fixtures:
            with self.subTest(category=category):
                with self.assertRaises(GitHubAPIError) as ctx:
                    GitHubAPI("o", "r", token="x", opener=FakeOpener(error=failure)).repository()
                self.assertEqual(ctx.exception.category, category)
                self.assertIs(ctx.exception.__cause__, failure)
                self.assertNotIn("detail", str(ctx.exception))

    def test_direct_os_failures_are_classified(self):
        for failure, category in (
            (socket.gaierror(8, "resolver detail"), "dns"),
            (TimeoutError("timeout detail"), "timeout"),
            (OSError(errno.ETIMEDOUT, "timeout detail"), "timeout"),
            (PermissionError(errno.EACCES, "permission detail"), "permission"),
            (OSError(errno.ECONNRESET, "transport detail"), "transport"),
        ):
            with self.subTest(category=category):
                with self.assertRaises(GitHubAPIError) as ctx:
                    GitHubAPI("o", "r", token="x", opener=FakeOpener(error=failure)).repository()
                self.assertEqual(ctx.exception.category, category)
                self.assertNotIn("detail", str(ctx.exception))

    def test_check_runs_and_ref_parsing(self):
        opener = FakeOpener([
            {"object": {"sha": "a" * 40}},
            {"total_count": 1, "check_runs": [{"name": "build", "conclusion": "success"}]},
        ])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        self.assertEqual(api.ref("refs/heads/main").sha, "a" * 40)
        self.assertEqual(api.check_runs("a" * 40)["total_count"], 1)

    def test_version_drift_is_rejected_before_write(self):
        opener = FakeOpener([
            {"object": {"sha": "b" * 40}},
            {"object": {"sha": "h" * 40}},
        ])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        with self.assertRaises(GitHubAPIError) as ctx:
            api.protected_pr(base="develop", head="feature", base_sha="a" * 40,
                             head_sha="h" * 40, batch="b1", title="t", body="body", write=True)
        self.assertEqual(ctx.exception.category, "version_drift")
        self.assertEqual(len(opener.requests), 2)

    def test_same_batch_is_reused_and_conflicts_are_rejected(self):
        marker = "<!-- espocket-batch:b1 -->"
        common = [{"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}}]
        existing = [{"number": 7, "body": marker, "state": "open", "merged": False, "draft": True,
                     "base": {"ref": "develop", "sha": "a" * 40},
                     "head": {"ref": "feature", "sha": "h" * 40},
                     "base": {"ref": "develop", "sha": "a" * 40,
                              "repo": {"full_name": "o/r"}},
                     "head": {"ref": "feature", "sha": "h" * 40,
                              "repo": {"full_name": "o/r"}}}]
        opener = FakeOpener(common + [existing] + common + [{"number": 7, "body": marker, "draft": True}])
        api = GitHubAPI("o", "r", token="x", opener=opener)
        result = api.protected_pr(base="develop", head="feature", base_sha="a" * 40,
                                  head_sha="h" * 40, batch="b1", title="t", body="body", write=True)
        self.assertEqual(result["number"], 7)
        self.assertEqual(opener.requests[-1].method, "PATCH")

    def test_explicit_draft_on_create_and_same_state_reuse(self):
        marker = "<!-- espocket-batch:draft-batch -->"
        common = [{"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}}]
        create_opener = FakeOpener([*common, [], *common, {"number": 8, "draft": True}])
        api = GitHubAPI("o", "r", token="x", opener=create_opener)
        api.protected_pr(base="develop", head="feature", base_sha="a" * 40,
                         head_sha="h" * 40, batch="draft-batch", title="t",
                         body="body", draft=True, write=True)
        create_payload = json.loads(create_opener.requests[-1].data)
        self.assertIs(create_payload["draft"], True)

        existing = [{"number": 8, "body": marker, "state": "open", "merged": False, "draft": True,
                     "base": {"ref": "develop", "sha": "a" * 40, "repo": {"full_name": "o/r"}},
                     "head": {"ref": "feature", "sha": "h" * 40, "repo": {"full_name": "o/r"}}}]
        reuse_opener = FakeOpener([*common, existing, *common, {"number": 8, "draft": True}])
        api = GitHubAPI("o", "r", token="x", opener=reuse_opener)
        api.protected_pr(base="develop", head="feature", base_sha="a" * 40,
                         head_sha="h" * 40, batch="draft-batch", title="t",
                         body="body", draft=True, write=True)
        reuse_payload = json.loads(reuse_opener.requests[-1].data)
        self.assertNotIn("draft", reuse_payload)

    def test_reuse_without_draft_preserves_existing_state(self):
        marker = "<!-- espocket-batch:preserve -->"
        common = [{"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}}]
        existing = [{"number": 9, "body": marker, "state": "open", "merged": False, "draft": True,
                     "base": {"ref": "develop", "sha": "a" * 40, "repo": {"full_name": "o/r"}},
                     "head": {"ref": "feature", "sha": "h" * 40, "repo": {"full_name": "o/r"}}}]
        opener = FakeOpener([{"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}},
                             existing, {"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}},
                             {"number": 9, "draft": True}])
        GitHubAPI("o", "r", token="x", opener=opener).protected_pr(
            base="develop", head="feature", base_sha="a" * 40, head_sha="h" * 40,
            batch="preserve", title="t", body="body", write=True)
        self.assertNotIn("draft", json.loads(opener.requests[-1].data))

        conflict_marker = "<!-- espocket-batch:b1 -->"
        conflict_opener = FakeOpener([*common, [{"number": 1, "body": conflict_marker}, {"number": 2, "body": conflict_marker}]])
        with self.assertRaisesRegex(GitHubAPIError, "multiple"):
            GitHubAPI("o", "r", token="x", opener=conflict_opener).protected_pr(
                base="develop", head="feature", base_sha="a" * 40, head_sha="h" * 40,
                batch="b1", title="t", body="body", write=True)

    def test_open_unmarked_same_head_is_conflict(self):
        opener = FakeOpener([
            {"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}},
            [{"number": 3, "state": "open", "body": "other", "base": {"ref": "develop"}, "head": {"ref": "feature"}}],
        ])
        with self.assertRaisesRegex(GitHubAPIError, "already uses"):
            GitHubAPI("o", "r", token="x", opener=opener).protected_pr(
                base="develop", head="feature", base_sha="a" * 40, head_sha="h" * 40,
                batch="b1", title="t", body="body", write=True)

    def test_batch_marker_is_exact(self):
        opener = FakeOpener([
            {"object": {"sha": "a" * 40}}, {"object": {"sha": "h" * 40}},
            [{"number": 3, "state": "open", "body": "<!-- espocket-batch:b10 -->",
              "base": {"ref": "develop"}, "head": {"ref": "feature"}}],
        ])
        with self.assertRaisesRegex(GitHubAPIError, "already uses"):
            GitHubAPI("o", "r", token="x", opener=opener).protected_pr(
                base="develop", head="feature", base_sha="a" * 40, head_sha="h" * 40,
                batch="b1", title="t", body="body", write=True)

    def test_main_publication_requires_release_gate_before_any_request(self):
        for base in ("main", "heads/main", "refs/heads/main"):
            with self.subTest(base=base):
                opener = FakeOpener()
                api = GitHubAPI("o", "r", token="fixture-only", opener=opener)
                with self.assertRaises(GitHubAPIError) as raised:
                    api.protected_pr(base=base, head="feature", base_sha="a" * 40,
                                     head_sha="h" * 40, batch="b1", title="t",
                                     body="body", write=True)
                self.assertEqual(raised.exception.category, "release_gate")
                self.assertEqual(opener.requests, [])

    def test_explicit_sha_is_required(self):
        api = GitHubAPI("o", "r", token="x", opener=FakeOpener())
        with self.assertRaises(ValueError):
            api.protected_pr(base="develop", head="feature", base_sha="", head_sha="h" * 40,
                             batch="b1", title="t", body="body")


class CheckRunPaginationTest(unittest.TestCase):
    @staticmethod
    def page(total, count, start=0):
        return {"total_count": total, "check_runs": [{"id": i} for i in range(start, start + count)]}

    def valid_cases(self):
        return {
            "empty": [self.page(0, 0)],
            "single": [self.page(1, 1)],
            "full_single": [self.page(100, 100)],
            "multi": [self.page(101, 100), self.page(101, 1, 100)],
        }

    def invalid_cases(self):
        cases = {
            "short_first_1_of_101": [self.page(101, 1)],
            "empty_first_0_of_101": [self.page(101, 0)],
            "empty_second_100_of_101": [self.page(101, 100), self.page(101, 0)],
            "growing_101_of_102": [self.page(101, 100), self.page(102, 1, 100)],
            "shrinking": [self.page(101, 100), self.page(100, 0)],
            "excess_records": [self.page(0, 1)],
            "missing_total": [{"check_runs": []}],
            "missing_second_total": [self.page(101, 100), {"check_runs": [{"id": 100}]}],
            "missing_runs": [{"total_count": 0}],
            "invalid_runs": [{"total_count": 0, "check_runs": {}}],
            "invalid_response": [[]],
        }
        for value in (None, True, False, -1, 1.0, "1", [], {}):
            cases[f"invalid_total_{value!r}"] = [self.page(value, 1)]
        return cases

    def test_complete_method_listings_preserve_records_and_page_order(self):
        for name, pages in self.valid_cases().items():
            with self.subTest(name=name):
                opener = FakeOpener(pages)
                result = GitHubAPI("o", "r", token="fixture-only", opener=opener).check_runs("a" * 40)
                expected = [run for page in pages for run in page["check_runs"]]
                self.assertEqual(result["check_runs"], expected)
                self.assertEqual(result["total_count"], len(expected))
                self.assertEqual(len(opener.requests), len(pages))
                for number, request in enumerate(opener.requests, 1):
                    self.assertTrue(request.full_url.endswith(f"per_page=100&page={number}"))

    def test_incomplete_or_inconsistent_method_listings_fail_closed(self):
        for name, pages in self.invalid_cases().items():
            with self.subTest(name=name):
                opener = FakeOpener(pages)
                with self.assertRaises(GitHubAPIError) as raised:
                    GitHubAPI("o", "r", token="fixture-only", opener=opener).check_runs("a" * 40)
                self.assertEqual(raised.exception.category, "protocol")
                self.assertEqual(len(opener.requests), len(pages))

    def test_pagination_safety_limit_is_bounded(self):
        opener = FakeOpener([self.page(10001, 100, page * 100) for page in range(100)])
        with self.assertRaisesRegex(GitHubAPIError, "pagination safety limit"):
            GitHubAPI("o", "r", token="fixture-only", opener=opener).check_runs("a" * 40)
        self.assertEqual(len(opener.requests), 100)

    def test_real_main_returns_errors_without_partial_json(self):
        # Exercise the public parser, production API constructor and error
        # handler; only HTTP transport and credentials are fixture replacements.
        for valid, cases in ((True, self.valid_cases()), (False, self.invalid_cases())):
            for name, pages in cases.items():
                with self.subTest(name=name):
                    opener = FakeOpener(pages)
                    stdout, stderr = io.StringIO(), io.StringIO()
                    with patch.dict("os.environ", {"GITHUB_API_TOKEN": "fixture-only"}, clear=True), \
                            patch("github_api.build_opener") as build, \
                            redirect_stdout(stdout), redirect_stderr(stderr):
                        build.return_value.open = opener
                        returned_code = main(["--owner", "o", "--repo", "r", "checks", "a" * 40])
                    self.assertEqual(returned_code, 0 if valid else 2)
                    self.assertEqual(len(opener.requests), len(pages))
                    if valid:
                        result = json.loads(stdout.getvalue())
                        self.assertEqual(result["total_count"], len(result["check_runs"]))
                        self.assertEqual(stderr.getvalue(), "")
                    else:
                        self.assertEqual(stdout.getvalue(), "")
                        self.assertIn("error[protocol]", stderr.getvalue())
                        self.assertNotIn("fixture-only", stderr.getvalue())


class DraftPolicyTest(unittest.TestCase):
    """Execute the public policy against a REST model with GitHub's capabilities.

    PATCH deliberately ignores unsupported draft fields, just as REST does;
    an implementation that only sends a draft payload fails these assertions.
    """
    def call(self, *, initial, requested=None, write=True, raced=False):
        state = {"pr": None if initial is None else self.pr(initial), "writes": []}
        def rest(request, timeout):
            method = request.method
            if method == "GET" and "/git/ref/heads/" in request.full_url:
                return Response({"object": {"sha": ("a" if request.full_url.endswith("develop") else "h") * 40}})
            if method == "GET":
                return Response([] if state["pr"] is None else [state["pr"].copy()])
            payload = json.loads(request.data)
            state["writes"].append((method, payload))
            if method == "POST":
                state["pr"] = self.pr(payload.get("draft", False))
            elif method == "PATCH":
                # Supported fields update metadata, never readiness.
                state["pr"].update({key: payload[key] for key in ("title", "body")})
                if raced:
                    state["pr"]["draft"] = not state["pr"]["draft"]
            else:
                raise AssertionError(method)
            return Response(state["pr"].copy())
        api = GitHubAPI("o", "r", token="test", opener=rest)
        return state, lambda: api.protected_pr(
            base="develop", head="feature", base_sha="a" * 40, head_sha="h" * 40,
            batch="policy", title="Updated title", body="Updated body",
            draft=requested, write=write)

    @staticmethod
    def pr(draft):
        return {"number": 1, "body": "<!-- espocket-batch:policy -->", "state": "open",
                "merged": False, "draft": draft,
                "base": {"ref": "develop", "sha": "a" * 40, "repo": {"full_name": "o/r"}},
                "head": {"ref": "feature", "sha": "h" * 40, "repo": {"full_name": "o/r"}}}

    def test_public_entry_creates_explicit_draft(self):
        state, run = self.call(initial=None, requested=True)
        self.assertIs(run()["draft"], True)
        self.assertIs(state["pr"]["draft"], True)
        self.assertEqual(state["writes"][0][0], "POST")

    def test_public_entry_preserves_both_existing_states(self):
        for initial in (False, True):
            for requested in (None, initial):
                with self.subTest(initial=initial, requested=requested):
                    state, run = self.call(initial=initial, requested=requested)
                    self.assertIs(run()["draft"], initial)
                    self.assertEqual(state["pr"]["title"], "Updated title")
                    self.assertNotIn("draft", state["writes"][0][1])

    def test_unsupported_transitions_fail_before_any_remote_write(self):
        for initial in (False, True):
            with self.subTest(initial=initial):
                state, run = self.call(initial=initial, requested=not initial)
                with self.assertRaises(GitHubAPIError) as raised:
                    run()
                self.assertEqual(raised.exception.category, "unsupported")
                self.assertEqual(state["writes"], [])
                self.assertIs(state["pr"]["draft"], initial)

    def test_read_only_plan_never_mutates(self):
        state, run = self.call(initial=None, requested=True, write=False)
        self.assertEqual(run()["planned"], "create")
        self.assertEqual(state["writes"], [])

    def test_readiness_race_is_reported_instead_of_success(self):
        state, run = self.call(initial=True, raced=True)
        with self.assertRaises(GitHubAPIError) as raised:
            run()
        self.assertEqual(raised.exception.category, "version_drift")


if __name__ == "__main__":
    unittest.main()
