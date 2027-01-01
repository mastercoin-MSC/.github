import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "updater", Path(__file__).with_name("org-maintenance.py"))
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)


def feed(*entries):
    body = "".join(
        "<entry><title>%s</title><link href=\"%s\"/><published>%s</published></entry>" % e
        for e in entries)
    return ("<feed xmlns=\"http://www.w3.org/2005/Atom\">" + body + "</feed>").encode()


A = ("First", "https://mastercoin.org/updates/001-first.html", "2026-12-31T00:00:00-05:00")
B = ("Second", "https://mastercoin.org/updates/002-second.html", "2027-01-01T00:00:00-05:00")
PAGE = f"before\n{u.START}\nold\n{u.END}\nafter\n"


class UpdaterTest(unittest.TestCase):
    def test_newest_by_publication_date(self):
        expected = "**Latest update:** [Second](https://mastercoin.org/updates/002-second.html)"
        self.assertEqual(u.latest_line(feed(B, A)), expected)
        self.assertEqual(u.latest_line(feed(A, B)), expected)

    def test_same_day_uses_higher_issue_number(self):
        b = (B[0], B[1], A[2])
        self.assertIn("Second", u.latest_line(feed(b, A)))

    def test_only_marked_line_changes_and_is_idempotent(self):
        line = u.latest_line(feed(A))
        result = u.rewrite(PAGE, line)
        self.assertEqual(result, f"before\n{u.START}\n{line}\n{u.END}\nafter\n")
        self.assertEqual(u.rewrite(result, line), result)

    def test_invalid_feed_and_markers_fail(self):
        for data in [feed(), feed(("Bad", "https://github.com/mastercoin-MSC/mastercoin-core", A[2]))]:
            with self.assertRaises(ValueError):
                u.latest_line(data)
        with self.assertRaises(ValueError):
            u.rewrite("no markers", "line")

    def test_title_is_escaped(self):
        a = ("A &amp; [B] &lt;C&gt;", A[1], A[2])
        self.assertIn("A &amp; ", u.latest_line(feed(a)))
        self.assertIn("&lt;C&gt;", u.latest_line(feed(a)))


import tempfile
import os
import subprocess
from unittest.mock import patch


class MaintenanceTest(unittest.TestCase):
    def test_links_and_relative_paths(self):
        tick = chr(96)
        text = (
            "[a](../README.md#top) ![b](image.png)\n"
            "[ref]: https://example.org/missing\n"
            "<img src=\"./logo.svg\">\n"
            + tick + "[ignored](code.md)" + tick + "\n"
            + tick * 3 + "\n[ignored](fenced.md)\n" + tick * 3 + "\n"
        )
        links = [x for _, x in u.extract_links(text)]
        self.assertEqual(set(links), {"../README.md#top", "image.png", "https://example.org/missing", "./logo.svg"})
        self.assertEqual(u.resolve("doc/a.md", "../README.md#top"), "README.md")
        self.assertEqual(u.resolve("doc/a.md", "/src/"), "src")
        self.assertIsNone(u.resolve("doc/a.md", "#top"))
        self.assertIsNone(u.resolve("doc/a.md", "mailto:a@example.org"))

    def test_only_404_and_410_are_dead_and_head_is_confirmed(self):
        c = u.LinkChecker()
        with patch.object(c, "request", side_effect=[404, 200]) as req:
            self.assertEqual(c.check("https://example.org/a"), 200)
            self.assertEqual(req.call_count, 2)
        with patch.object(c, "request", side_effect=[404, 404]):
            self.assertEqual(c.check("https://example.org/a"), 404)
        for status in (403, 429, 0):
            c = u.LinkChecker()
            with patch.object(c, "request", return_value=status) as req:
                self.assertEqual(c.check("https://example.org/a"), status)
                self.assertEqual(req.call_count, 1)

    def test_prereleases_and_upstream_versions(self):
        releases = [
            {"tag_name": "v24.0.0", "draft": False},
            {"tag_name": "v24.1.0rc1", "draft": False, "prerelease": True},
            {"tag_name": "v25.0.0", "draft": True},
        ]
        latest = u.latest_release(releases)
        self.assertEqual(latest, "v24.1.0rc1")
        self.assertTrue(u.older("v24.1.0rc1", "v24.1.0"))
        self.assertFalse(u.older("24.1", latest))
        text = "\n".join([
            "Compatible with Omni Core v0.12.0.1 and Bitcoin Core 24.1.",
            "RGB latest release **v0.12.0-rc.2**.",
            "Mastercoin Core v24.0.0",
        ])
        found = u.stale_versions(text, u.CORE, {u.CORE: latest})
        self.assertEqual([n for n, _ in found], [3])

    def test_status_claims(self):
        claims = u.status_claims("PR #12 is open. Draft PR #13. PR #14 is merged.")
        self.assertIn((None, 12, "open"), claims)
        self.assertIn((None, 13, "draft"), claims)
        self.assertIn((None, 14, "merged"), claims)
        self.assertEqual(u.status_claims("Do not ship while #12 is open."), [])
        merged = {"state": "closed", "pull_request": {"merged_at": "2027-01-01T00:00:00Z"}}
        self.assertEqual(u.status_mismatch("draft", merged), "merged")
        self.assertEqual(u.status_mismatch("closed", {"state": "open"}), "open")

    def test_git_drift_dead_references_and_blame(self):
        with tempfile.TemporaryDirectory() as td:
            def run(*args, date="2026-01-01T00:00:00+00:00"):
                env = dict(os.environ, GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date,
                           GIT_AUTHOR_NAME="test", GIT_AUTHOR_EMAIL="test@example.org",
                           GIT_COMMITTER_NAME="test", GIT_COMMITTER_EMAIL="test@example.org")
                subprocess.run(["git", "-C", td, *args], env=env, check=True, capture_output=True)
            root = Path(td)
            run("init", "-q")
            (root / "src").mkdir()
            (root / "src/a.rs").write_text("fn alpha() {}\n")
            (root / "src/old.rs").write_text("fn old() {}\n")
            t = chr(96)
            (root / "README.md").write_text(
                f"See {t}src/a.rs{t} and {t}src/old.rs{t}.\n"
                "As of 2026-01-01, this is current.\nTODO: add examples.\nPR #1 is open.\n")
            run("add", ".")
            run("commit", "-qm", "initial")
            (root / "src/a.rs").write_text("fn alpha() { }\n")
            (root / "src/old.rs").unlink()
            run("add", "-A")
            run("commit", "-qm", "change code", date="2026-02-01T00:00:00+00:00")
            r = u.Repo({"name": "example", "default_branch": "main"}, td)
            m = u.Maintenance(type("FakeGitHub", (), {"calls": 0})(), td)
            m.repos = {"example": r}
            m.metas = {"example": r.meta}
            m.item_cache[("example", 1)] = {"state": "closed", "html_url": "https://github.com/mastercoin-MSC/example/issues/1"}
            m.prefetch_status()
            m.check_repo(r)
            by = {f["category"]: f["text"] for f in m.findings}
            self.assertIn("src/a.rs", by["Code drift"])
            self.assertIn("2025-12-31", by["Code drift"])
            self.assertIn("2026-01-31", by["Code drift"])
            self.assertIn("src/old.rs", by["Dead references"])
            self.assertIn("Old dates", by)
            self.assertIn("Old TODOs", by)
            self.assertIn("Incorrect PR or issue status", by)

    def test_report_cap_and_ranking(self):
        m = u.Maintenance(None, "/tmp")
        for n in range(45):
            m.add("Code drift", "mastercoin-core", f"doc/mastercoin/A{n}.md", "drift")
        m.add("Code drift", "mastercoin-core", "README.md", "drift")
        body = m.report()
        checks = [l for l in body.splitlines() if l.startswith("- [ ]")]
        self.assertEqual(len(checks), 40)
        self.assertIn("mastercoin-core/README.md", checks[0])
        self.assertIn("**6 more findings:**", body)

    def test_profile_sections_are_idempotent(self):
        m = u.Maintenance(None, "/tmp")
        m.milestones[u.CORE] = [{"title": "One", "html_url": "https://github.com/x", "number": 1,
                                "due_on": None, "open_issues": 2, "closed_issues": 3}]
        m.issues[u.CORE] = [
            {"number": n, "title": f"Issue {n}", "html_url": f"https://github.com/x/{n}",
             "labels": [{"name": "good first issue"}]} for n in range(1, 11)]
        m.issues[u.CORE].append({"number": 99, "title": "Pull request", "html_url": "https://github.com/x/99",
                                 "labels": [{"name": "good first issue"}], "pull_request": {}})
        page = ("keep\n<!-- latest-update:start -->\nold\n<!-- latest-update:end -->\n"
                "<!-- milestones:start -->\n<!-- milestones:end -->\n"
                "<!-- good-first-issues:start -->\n<!-- good-first-issues:end -->\nkeep too\n")
        with tempfile.NamedTemporaryFile() as f:
            f.write(feed(A)); f.flush()
            result = m.profile(page, f.name)
            self.assertEqual(m.profile(result, f.name), result)
        self.assertIn("2 open, 3 closed; no due date", result)
        self.assertEqual(result.count("[Issue "), 8)
        self.assertNotIn("Pull request", result)
        self.assertTrue(result.startswith("keep\n") and result.endswith("keep too\n"))

    def test_rolling_issue_reopens_and_closes_without_comments(self):
        class Fake:
            def __init__(self):
                self.issues = []
            def pages(self, path):
                return self.issues
            def call(self, path, method="GET", data=None):
                if method == "POST":
                    issue = dict(data, number=1, state="open", html_url="https://github.com/x/1")
                    self.issues.append(issue)
                    return issue
                self.assert_patch = (method, path)
                assert method == "PATCH" and path.endswith("/issues/1")
                self.issues[0].update(data)
                return self.issues[0]
        gh = Fake()
        m = u.Maintenance(gh, "/tmp")
        m.add("Dead links", "mastercoin-core", "README.md", "dead")
        m.publish(m.report())
        m.publish(m.report())
        self.assertEqual(len(gh.issues), 1)
        findings = m.findings
        m.findings = []
        m.publish(m.report())
        self.assertEqual(gh.issues[0]["state"], "closed")
        m.findings = findings
        m.publish(m.report())
        self.assertEqual(len(gh.issues), 1)
        self.assertEqual(gh.issues[0]["state"], "open")

    def test_writes_outside_report_are_refused(self):
        with patch.dict(os.environ, {"GITHUB_TOKEN": "test"}):
            gh = u.GitHub(dry_run=False)
            for method, path in [
                ("POST", "/repos/mastercoin-MSC/mastercoin-core/issues"),
                ("POST", "/repos/mastercoin-MSC/.github/issues/1/comments"),
            ]:
                with self.assertRaises(RuntimeError):
                    gh.call(path, method, {})
            gh.dry_run = True
            with self.assertRaises(RuntimeError):
                gh.call("/repos/mastercoin-MSC/.github/issues", "POST", {})
