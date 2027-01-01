import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "updater", Path(__file__).with_name("update-profile-latest.py"))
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
