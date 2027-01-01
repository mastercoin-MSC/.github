#!/usr/bin/env python3
"""Daily, mechanical maintenance checks for the mastercoin-MSC organisation.

Only profile/README.md marked sections and the rolling Org maintenance issue are
written. All other documents are checked without changing them.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
import difflib
import html
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

ORG = "mastercoin-MSC"
CORE = "mastercoin-core"
REPORT_REPO = ".github"
TITLE = "Org maintenance"
FEED = "https://mastercoin.org/updates/feed.xml"
START = "<!-- latest-update:start -->"
END = "<!-- latest-update:end -->"
ATOM = "{http://www.w3.org/2005/Atom}"
POST = re.compile(r"https://mastercoin\.org/updates/(\d{3,})-[a-z0-9]+(?:-[a-z0-9]+)*\.html")
NOW = datetime.now(timezone.utc)
TICK = chr(96)
UA = "mastercoin-org-maintenance"


def escape_title(title):
    out = []
    for ch in " ".join(title.split()):
        if ch == "&":
            out.append("&amp;")
        elif ch == "<":
            out.append("&lt;")
        elif ch == ">":
            out.append("&gt;")
        elif ch in "\\[]*_":
            out.append("\\" + ch)
        elif ch == "@":
            out.append("&#64;")
        else:
            out.append(ch)
    return "".join(out)


def latest_line(data):
    root = ET.fromstring(data)
    if root.tag != ATOM + "feed":
        raise ValueError("Expected an Atom feed")
    candidates = []
    for entry in root.findall(ATOM + "entry"):
        title = (entry.findtext(ATOM + "title") or "").strip()
        published = (entry.findtext(ATOM + "published") or "").strip()
        links = [a.get("href", "") for a in entry.findall(ATOM + "link")
                 if a.get("rel", "alternate") == "alternate"]
        if not title or not published or len(links) != 1:
            raise ValueError("Feed entry is missing its title, publication date or link")
        match = POST.fullmatch(links[0])
        if not match:
            raise ValueError("Feed entry does not link to a mastercoin.org Updates post")
        date = datetime.fromisoformat(match_date(published))
        if date.tzinfo is None:
            raise ValueError("Feed entry date has no time zone")
        candidates.append(((date, int(match.group(1))), links[0], title))
    if not candidates:
        raise ValueError("Feed contains no posts")
    _, link, title = max(candidates, key=lambda item: item[0])
    return f"**Latest update:** [{escape_title(title)}]({link})"


def match_date(s):
    return s.replace("Z", "+00:00")


def dt(s):
    return datetime.fromisoformat(match_date(s))


def day(value):
    if isinstance(value, str):
        value = dt(value)
    if isinstance(value, (int, float)):
        value = datetime.fromtimestamp(value, timezone.utc)
    return value.astimezone(ZoneInfo("America/Indiana/Indianapolis")).strftime("%Y-%m-%d")


def age(value):
    if isinstance(value, str):
        value = dt(value)
    elif isinstance(value, (int, float)):
        value = datetime.fromtimestamp(value, timezone.utc)
    return (NOW - value).total_seconds() / 86400


def rewrite(readme, line, start_marker=START, end_marker=END):
    if readme.count(start_marker) != 1 or readme.count(end_marker) != 1:
        raise ValueError(f"Expected exactly one pair of markers: {start_marker}")
    start = readme.index(start_marker) + len(start_marker)
    end = readme.index(end_marker)
    if end < start:
        raise ValueError(f"Markers are out of order: {start_marker}")
    newline = "\r\n" if "\r\n" in readme else "\n"
    return readme[:start] + newline + line.replace("\r\n", "\n").replace("\n", newline) + newline + readme[end:]


def section(readme, name, line):
    return rewrite(readme, line, f"<!-- {name}:start -->", f"<!-- {name}:end -->")


def code(s):
    s = " ".join(str(s).split()).replace(TICK, "'").replace("<", "‹").replace(">", "›")
    return TICK + s + TICK


def label(s):
    # Prevent generated reports from notifying people or mentioning other issues.
    return escape_title(str(s)).replace("#", "&#35;")


class ApiError(Exception):
    def __init__(self, status, message):
        self.status = status
        self.message = message
        super().__init__(f"HTTP {status}: {message}")


class GitHub:
    def __init__(self, dry_run=True):
        self.dry_run = dry_run
        self.token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if not self.token and shutil.which("gh"):
            p = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
            if p.returncode == 0:
                self.token = p.stdout.strip()
        self.calls = 0

    def call(self, path, method="GET", data=None):
        base = f"/repos/{ORG}/{REPORT_REPO}/issues"
        if method != "GET":
            allowed = (method == "POST" and path == base) or (
                method == "PATCH" and re.fullmatch(re.escape(base) + r"/\d+", path))
            if self.dry_run or not allowed:
                raise RuntimeError(f"Refusing write: {method} {path}")
        self.calls += 1
        req = urllib.request.Request(
            "https://api.github.com" + path,
            data=json.dumps(data).encode() if data is not None else None,
            method=method,
            headers={"Accept": "application/vnd.github+json", "User-Agent": UA,
                     "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"})
        if self.token:
            req.add_unredirected_header("Authorization", "Bearer " + self.token)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("message", str(e.reason))
            except Exception:
                msg = str(e.reason)
            raise ApiError(e.code, msg) from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise ApiError(0, str(e)) from None

    def pages(self, path):
        out = []
        sep = "&" if "?" in path else "?"
        for n in range(1, 1000):
            rows = self.call(f"{path}{sep}per_page=100&page={n}")
            out.extend(rows)
            if len(rows) < 100:
                return out
        raise RuntimeError("Pagination limit exceeded: " + path)


def git(repo, *args, check=True, timeout=120):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    p = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=false", *args],
                       capture_output=True, timeout=timeout, env=env)
    if check and p.returncode:
        raise RuntimeError(p.stderr.decode("utf-8", "replace").strip()[-500:] or f"git {args[0]} failed")
    return p.stdout


def read_docs(path, files):
    """Read tracked Markdown and text documents."""
    wanted = [f for f in files if f.lower().endswith((".md", ".txt"))]
    result = {}
    for f in wanted:
        p = Path(path) / f
        if p.is_file() and not p.is_symlink():
            result[f] = p.read_bytes().decode("utf-8", "replace")
    return result


def inline_mask(line):
    return re.sub(r"(\x60+)(.+?)\1", lambda m: " " * len(m.group()), line)


def prose_lines(text):
    fence = None
    text = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)
    for n, line in enumerate(text.splitlines(), 1):
        m = re.match(r"^\s*(\x60{3,}|~{3,})", line)
        if m:
            marker = m.group(1)
            if fence is None:
                fence = marker
            elif marker[0] == fence[0] and len(marker) >= len(fence) and not line.strip()[len(marker):].strip():
                fence = None
            continue
        if fence is None:
            yield n, line


LINK = re.compile(r"""\]\(\s*(<[^>\n]+>|(?:[^()\s<>]|\([^()\s]*\))+)(?:\s+(?:"[^"]*"|'[^']*'|\([^)]*\)))?\s*\)""")
REF = re.compile(r"^\s{0,3}\[(?!\^)[^\]]+\]:\s*(<[^>]+>|\S+)")
HTML = re.compile(r"""<(?:a|img|source)\b[^>]*?\b(?:href|src)\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)
BARE = re.compile(r"""https?://[^\s<>"'\)\]\x60]+(?:\([^\s()]*\)[^\s<>"'\)\]\x60]*)*""", re.I)


def extract_links(text):
    links = []
    for n, line in prose_lines(text):
        line = inline_mask(line)
        found = [m.group(1).strip("<>") for m in LINK.finditer(line)]
        m = REF.match(line)
        if m:
            found.append(m.group(1).strip("<>"))
        found += [a or b for a, b in HTML.findall(line)]
        for m in BARE.finditer(line):
            u = m.group().rstrip(".,;:!?*_~")
            if u and not any(html.unescape(f) == html.unescape(u) for f in found):
                found.append(u)
        for u in dict.fromkeys(html.unescape(f) for f in found):
            links.append((n, u))
    return links


def resolve(doc, link):
    """Return a repository path for a relative link, or None for other links."""
    if not link or link.startswith(("#", "?")):
        return None
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", link) or link.startswith("//"):
        return None
    try:
        path = urllib.parse.unquote(urllib.parse.urlsplit(link).path)
    except ValueError:
        return None
    if not path:
        return None
    joined = path.lstrip("/") if path.startswith("/") else posixpath.join(posixpath.dirname(doc), path)
    normal = posixpath.normpath(joined)
    return "" if normal == "." else normal


VERSION = r"v?(\d+\.\d+(?:\.\d+){0,2})(?:[-.]?(alpha|beta|rc)(?:[.-]?(\d+))?)?"
TAG = re.compile(VERSION, re.I)


def parse_version(s):
    m = TAG.fullmatch(s.strip())
    if not m:
        return None
    nums = tuple(int(x) for x in m.group(1).split("."))
    nums += (0,) * (4 - len(nums))
    pre = (m.group(2) or "").lower()
    return nums, {"alpha": 0, "beta": 1, "rc": 2}.get(pre, 3), int(m.group(3) or 0)


def older(mention, latest):
    a, b = parse_version(mention), parse_version(latest)
    if a is None or b is None:
        return False
    m = TAG.fullmatch(mention)
    # A short series name such as "24.1" does not name a specific older release.
    if len(m.group(1).split(".")) == 2 and not m.group(2):
        count = 2
        if a[0][:count] == b[0][:count]:
            return False
    return a < b


def latest_release(releases, tags=()):
    choices = [r["tag_name"] for r in releases if not r.get("draft") and parse_version(r["tag_name"])]
    if not choices:
        choices = [t for t in tags if parse_version(t)]
    return max(choices, key=parse_version) if choices else None


NO_RELEASE = re.compile(
    r"\b(?:no (?:tagged |published |public )?releases?(?: have been| has been)?(?: yet| exist| exists| available)"
    r"|there (?:is|are) no (?:tagged |published |public )?releases?\b"
    r"|(?:mastercoin(?: core)?|this project) (?:has not|hasn't|is not|isn't)(?: yet)?(?: been)? released)\b", re.I)


def stale_versions(text, repo, releases):
    """Only compare mentions that identify the project, not upstream dependencies."""
    out = []
    own = releases.get(repo)
    targets = {CORE: releases.get(CORE)}
    if repo != CORE and own:
        targets[repo] = own
    for n, line in enumerate(text.splitlines(), 1):
        seen = set()

        def add(mention, target):
            latest = targets.get(target)
            if latest and older(mention, latest) and (mention, target) not in seen:
                seen.add((mention, target))
                out.append((n, f"{code(mention)} is older than {code(latest)} ({target})"))

        for target in targets:
            pattern = rf"(?:github\.com|raw\.githubusercontent\.com)/{re.escape(ORG)}/{re.escape(target)}/(?:releases/(?:tag|download)/|blob/|tree/)({VERSION})"
            for m in re.finditer(pattern, line, re.I):
                add(urllib.parse.unquote(m.group(1)), target)

        for target, latest in targets.items():
            if not latest:
                continue
            names = [re.escape(target)]
            if target == CORE:
                names += [r"Mastercoin", r"Mastercoin Core", r"Mastercoin-Qt", r"mastercoind"]
            project = "(?:" + "|".join(names) + ")"
            sep = r"[\s\x60*_:=\[\]()'\"-]*"
            word = r"(?:(?:release|version|tag|current|latest|stable)\b" + sep + ")"
            explicit = re.compile(
                rf"(?<![\w/.-])(?:{project}{sep}{word}*|(?:latest|current|stable|download)\s+(?:release|version|tag)\b{sep}(?:(?:is|of)\s+)?)({VERSION})(?![\w]|\.\d)",
                re.I)
            for m in explicit.finditer(line):
                before = line[max(0, m.start()-40):m.start()].lower()
                if re.search(r"(?:bitcoin|omni(?: core)?)[\s/]*$", before):
                    continue
                # Generic "latest release" applies to this document's own project.
                own_target = repo if own else CORE if repo == REPORT_REPO else None
                generic = re.match(r"(?:latest|current|stable|download)\s", m.group(), re.I)
                if generic and own_target != target:
                    continue
                if generic:
                    subject = re.split(r"[|;.]", before)[-1].strip(" *_" + TICK + ":-")
                    if subject and not re.search(r"(?:mastercoin(?: core)?|our|the|this project's|" + re.escape(target.lower()) + r")$", subject):
                        continue
                add(m.group(1), target)

            # Distinct prerelease identifiers, e.g. v24.0.0rc2.
            for m in re.finditer(rf"(?<![\w./-])({VERSION})(?![\w]|\.\d)", line, re.I):
                if not m.group(3):
                    continue
                before = line[max(0, m.start()-60):m.start()].lower()
                if re.search(r"(?:bitcoin|omni|python|rust|upstream)[^\n]{0,25}$", before):
                    continue
                v = parse_version(m.group(1))
                lv = parse_version(latest)
                if v and lv and v[0][0] == lv[0][0] and lv[0][0] > 0:
                    if target == repo or (repo == REPORT_REPO and target == CORE):
                        add(m.group(1), target)

        target = repo if own else CORE if repo == REPORT_REPO else None
        if target and targets.get(target) and NO_RELEASE.search(line):
            out.append((n, f"says there is no release; latest is {code(targets[target])}"))
    return out


class LinkChecker:
    def __init__(self, rate=5.0, timeout=8, budget=300):
        self.interval = 1 / rate
        self.timeout = timeout
        self.deadline = time.monotonic() + budget
        self.lock = threading.Lock()
        self.next = 0.0
        self.limited = set()

    def request(self, url, method):
        with self.lock:
            now = time.monotonic()
            start = max(now, self.next)
            self.next = start + self.interval
        if start > now:
            time.sleep(start - now)
        try:
            p = urllib.parse.urlsplit(url)
            safe = urllib.parse.urlunsplit((
                p.scheme, p.netloc.encode("idna").decode("ascii"),
                urllib.parse.quote(p.path, safe="/%:@!$&'()*+,;=-._~"),
                urllib.parse.quote(p.query, safe="/%?:@!$&'()*+,;=-._~"), ""))
            req = urllib.request.Request(safe, method=method, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return r.status
        except urllib.error.HTTPError as e:
            e.close()
            return e.code
        except Exception:
            return 0

    def check(self, url):
        host = urllib.parse.urlsplit(url).netloc.lower()
        if time.monotonic() > self.deadline:
            return "unchecked"
        if host in self.limited:
            return 429
        status = self.request(url, "HEAD")
        if status == 429:
            self.limited.add(host)
        elif status in (404, 405, 410, 501) and time.monotonic() <= self.deadline:
            # Some servers reject HEAD even though GET works. Confirm with GET.
            status = self.request(url, "GET")
            if status == 429:
                self.limited.add(host)
        return status

    def run(self, urls):
        urls = sorted(set(urls))
        with ThreadPoolExecutor(max_workers=8) as pool:
            return dict(zip(urls, pool.map(self.check, urls)))


def external(link):
    if link.startswith("//"):
        link = "https:" + link
    if not re.match(r"^https?://", link, re.I):
        return None
    if re.search(r"[{}<>$]|\.\.\.|\s|#ftnt[\w]*", link):
        return None
    try:
        p = urllib.parse.urlsplit(link)
        host = (p.hostname or "").lower()
    except ValueError:
        return None
    if not host or "." not in host and ":" not in host:
        return None
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith((".localhost", ".local", ".invalid", ".test", ".onion")):
        return None
    if p.username or p.password:
        return None
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))


EXTS = r"(?:md|txt|rs|py|sh|js|mjs|cjs|ts|tsx|jsx|json|ya?ml|toml|cpp|hpp|h|cc|c|go|html|css|sql|svg|proto|java|kt|rb|lock|conf|ini|patch|diff|dockerfile)"
FILE_END = re.compile(r"\." + EXTS + r"$", re.I)
HISTORICAL = re.compile(
    r"\b(?:removed|renamed|deleted|formerly|previously|no longer|used to|legacy|historical|"
    r"will (?:be )?(?:add|create)|to be (?:added|created)|planned|proposed|"
    r"create (?:a |an |the )?(?:new )?file|add (?:a |an )?new|does not exist|doesn't exist|not yet implemented)\b", re.I)


def occurrences(line):
    return re.findall(r"(?<!\x60)\x60([^\x60\n]+)\x60(?!\x60)", line)


STATUS_WORDS = r"open|draft|pending|merged|closed"
ISSUE_REF = r"(?:(?P<owner>[\w.-]+)/(?P<repo>[\w.-]+))?#(?P<num>\d+)"


def status_claims(line):
    """Yield (repo or None, number, claimed status) for direct status statements."""
    s = re.sub(r"\[([^\]]*)\]\(https://github\.com/" + ORG + r"/([\w.-]+)/(?:issues|pull)/(\d+)[^)]*\)",
               lambda m: f"{ORG}/{m.group(2)}#{m.group(3)}", line, flags=re.I)
    s = s.replace(TICK, "").replace("**", "")
    found = []
    ref = ISSUE_REF
    after = re.compile(
        r"(?<![\w/])" + ref + r"\s*(?:\)|:)?\s*"
        r"(?:(?:is|remains|was|are)\s+)?(?:(?:still|currently|now|already)\s+)*"
        r"(?:(?:a|an)\s+)?(?P<status>" + STATUS_WORDS + r")\b", re.I)
    before = re.compile(
        r"\b(?P<status>" + STATUS_WORDS + r")\s+(?:PR|pull request|issue)\s+"
        r"(?<![\w/])" + ref, re.I)
    paren = re.compile(
        r"(?<![\w/])" + ref + r"\s*\(\s*(?P<status>" + STATUS_WORDS + r")\s*\)", re.I)
    table = re.compile(
        r"(?<![\w/])" + ref + r"\s*\|\s*(?P<status>" + STATUS_WORDS + r")\b", re.I)

    for rx in (after, before, paren, table):
        for m in rx.finditer(s):
            d = m.groupdict()
            if rx is after:
                middle = s[m.start("num") + len(d["num"]):m.start("status")]
                # Require a connecting word, punctuation, or "still"/"currently".
                if not re.search(r"\b(?:is|remains|was|are|still|currently|now|already)\b|[:(]", middle, re.I):
                    continue
            prefix = s[max(0, m.start()-35):m.start()].lower()
            whole = m.group().lower()
            if re.search(r"\b(?:if|when|once|unless|until|whether|while|not|before|after|previously|formerly)\b(?:\s+\w+)?\s*$", prefix):
                continue
            if re.search(r"\bwas\b", whole):
                continue
            tail = s[m.end():m.end()+20].lower()
            if d["status"].lower() == "open" and re.match(r"\s+(?:questions?|problems?|source|to|for discussion)\b", tail):
                continue
            owner = d.get("owner")
            if owner and owner.lower() != ORG.lower():
                continue
            item = (d.get("repo"), int(d["num"]), d["status"].lower())
            if item not in found:
                found.append(item)
    return found


def status_mismatch(claim, item):
    state = item["state"]
    merged = bool(item.get("merged_at") or (item.get("pull_request") or {}).get("merged_at"))
    if claim in ("open", "draft", "pending"):
        if state != "open":
            return "merged" if merged else "closed"
        if claim == "draft":
            if item.get("pull_request") is not None and not item.get("draft", None) and item.get("draft") is False:
                return "open and not a draft"
            if not item.get("title", "").lower().startswith(("[draft]", "draft:", "wip:")):
                # The issues list does not always include draft status; require detail.
                return "check-draft"
        return None
    if state == "open":
        return "draft" if item.get("draft") else "open"
    if claim == "merged" and not merged:
        return "closed without merging"
    return None


MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
DATE = re.compile(
    rf"\b(?:(?P<iso>20\d\d-\d\d-\d\d)|(?P<d>\d{{1,2}})\s+(?P<mon>{MONTHS})\.?,?\s+(?P<y>20\d\d)|(?P<mon2>{MONTHS})\.?\s+(?P<d2>\d{{1,2}}),?\s+(?P<y2>20\d\d))\b", re.I)
ASOF = re.compile(r"\b(?:as of(?=\s+(?:20\d\d|\d{1,2}\s+|[A-Z][a-z]+\.?\s+(?:\d|20\d\d)|January|February|March|April|May|June|July|August|September|October|November|December))|last (?:updated|verified|checked|reviewed)|verified on|status on|status(?=\s*\())\b|(?:^|[>*|-]\s*)(?:\*\*)?(?:updated|date)(?:\*\*)?\s*:\s*", re.I)
TODO = re.compile(r"\b(?:TODO|TBD)\b|(?i:\bcoming soon\b)")


def parse_date(m):
    d = m.groupdict()
    try:
        if d["iso"]:
            return datetime.strptime(d["iso"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        if d["d"]:
            s = f'{d["d"]} {d["mon"][:3]} {d["y"]}'
        else:
            s = f'{d["d2"]} {d["mon2"][:3]} {d["y2"]}'
        return datetime.strptime(s.title(), "%d %b %Y").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def priority(repo, path, archived=False):
    name = posixpath.basename(path).upper()
    historical = (
        any(part in ("release-notes", "rereview", "reports", "archive", "historical") for part in path.split("/")[:-1])
        or path.startswith(("src/leveldb/", "src/secp256k1/", "src/minisketch/", "src/crc32c/", "src/univalue/"))
    )
    if historical:
        return 9 + (10 if archived else 0)
    if not path and repo == CORE:
        return 3
    if path.upper() in ("README.MD", "CONTRIBUTING.MD", ".GITHUB/CONTRIBUTING.MD", "DOCS/CONTRIBUTING.MD") or (repo == REPORT_REPO and path == "profile/README.md"):
        p = 0 if repo == CORE else 1 if repo == REPORT_REPO else 2
    elif repo == CORE and path in ("doc/mastercoin/MASTERCOIN-SPEC.md", "doc/mastercoin/REVIVAL-ROADMAP.md", "doc/mastercoin/RELEASE-READINESS.md", "doc/mastercoin/README.md"):
        p = 3
    elif repo == CORE and path.startswith("doc/mastercoin/"):
        p = 4 if "SPEC" in name else 5
    elif name in ("README.MD", "CONTRIBUTING.MD"):
        p = 6
    elif path.startswith("doc/release-notes/") or path.startswith("mastercoin-core/"):
        p = 9
    elif any(part in ("release-notes", "rereview", "reports", "archive", "historical") for part in path.split("/")[:-1]):
        p = 9
    elif path.startswith(("src/leveldb/", "src/secp256k1/", "src/minisketch/", "src/crc32c/", "src/univalue/")):
        p = 9
    else:
        p = 7
    if archived:
        p += 10
    return p


def primary_doc(repo, path):
    if path.upper() in ("README.MD", "CONTRIBUTING.MD", ".GITHUB/CONTRIBUTING.MD", "DOCS/CONTRIBUTING.MD"):
        return True
    if repo == REPORT_REPO and path == "profile/README.md":
        return True
    return repo == CORE and bool(re.fullmatch(r"doc/mastercoin/[^/]+\.md", path))


def doc_url(repo, branch, path, line=None):
    url = f"https://github.com/{ORG}/{urllib.parse.quote(repo)}/blob/{urllib.parse.quote(branch, safe='/')}/{urllib.parse.quote(path, safe='/')}"
    return url + (f"#L{line}" if line else "")


def is_good(issue):
    return "pull_request" not in issue and any(l["name"].lower() == "good first issue" for l in issue.get("labels", []))


class Repo:
    def __init__(self, meta, path):
        self.meta = meta
        self.name = meta["name"]
        self.path = Path(path)
        self.branch = meta["default_branch"]
        self.archived = bool(meta.get("archived"))
        raw = git(self.path, "ls-files", "-s", "-z")
        self.files = set()
        self.modes = {}
        for row in raw.split(b"\0"):
            if not row:
                continue
            info, name = row.split(b"\t", 1)
            name = name.decode("utf-8", "replace")
            self.files.add(name)
            self.modes[name] = info.split()[0].decode()
        self.paths = set(self.files)
        for f in self.files:
            p = posixpath.dirname(f)
            while p:
                self.paths.add(p)
                p = posixpath.dirname(p)
        self.top = {f.split("/")[0] for f in self.files}
        self.roots = {t for t in self.top if t not in self.files}
        self.base = defaultdict(list)
        for f in self.files:
            self.base[posixpath.basename(f)].append(f)
        self.links = {f for f, mode in self.modes.items() if mode in ("120000", "160000")}
        for path in self.paths - self.files:
            self.base[posixpath.basename(path)].append(path)

        self.docs = read_docs(self.path, sorted(self.files))
        self.history_loaded = False

    def suffix_exists(self, path):
        path = path.rstrip("/")
        return any(p == path or p.endswith("/" + path) for p in self.base.get(posixpath.basename(path), []))

    def exists(self, path):
        if path in self.paths or path == "":
            return True
        return any(path.startswith(l + "/") for l in self.links)

    def load_history(self):
        if self.history_loaded:
            return
        self.history_loaded = True
        self.last = {}       # path -> (timestamp, commit)
        self.parents = {}
        self.times = {}
        raw = git(self.path, "log", "--format=%x00%H%x09%P%x09%ct", "--name-only",
                  "--no-renames", "--diff-merges=first-parent", "HEAD", check=False, timeout=180)
        if not raw:
            raw = git(self.path, "log", "--format=%x00%H%x09%P%x09%ct", "--name-only",
                      "--no-renames", "HEAD", check=False, timeout=180)
        for chunk in raw.decode("utf-8", "replace").split("\0"):
            if not chunk.strip():
                continue
            head, _, rest = chunk.partition("\n")
            fields = head.split("\t")
            if len(fields) != 3:
                continue
            sha, parents, ts = fields
            ts = int(ts)
            self.parents[sha] = parents.split()
            self.times[sha] = ts
            for f in rest.splitlines():
                if f and f not in self.last:
                    self.last[f] = (ts, sha)
        self.dir_last = {}
        for f, value in self.last.items():
            p = posixpath.dirname(f)
            while p:
                if p not in self.dir_last or self.dir_last[p][0] < value[0]:
                    self.dir_last[p] = value
                p = posixpath.dirname(p)
        self.deleted_names = {posixpath.basename(f) for f in self.last if f not in self.files}
        self._ancestors = {}

    def changed_after(self, reference, doc_sha):
        """True if reference commit is not part of the doc commit's history."""
        if not reference or not doc_sha or reference == doc_sha:
            return False
        # Compare timestamps first; ancestry handles out-of-order commit dates.
        if self.times.get(reference, 0) <= self.times.get(doc_sha, 0):
            return False
        if doc_sha not in self._ancestors:
            seen = set()
            stack = [doc_sha]
            while stack:
                c = stack.pop()
                if c in seen:
                    continue
                seen.add(c)
                stack.extend(self.parents.get(c, ()))
            self._ancestors[doc_sha] = seen
        return reference not in self._ancestors[doc_sha]

    def last_change(self, path):
        return self.last.get(path) or self.dir_last.get(path)

    def load_source(self):
        if hasattr(self, "source_words"):
            return
        words = set()
        flags = set()
        self.crates = {}
        self.rpcs = defaultdict(set)
        for f in self.files:
            if f in self.docs or self.modes.get(f) in ("120000", "160000"):
                continue
            # Documentation is allowed to mention other documentation; grep code and config.
            p = self.path / f
            try:
                if not p.is_file() or p.stat().st_size > 8_000_000:
                    continue
                data = p.read_bytes()
            except OSError:
                continue
            if b"\0" in data[:4096]:
                continue
            text = data.decode("utf-8", "replace")
            words.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text))
            flags.update(re.findall(r"(?<![\w-])--?[A-Za-z][A-Za-z0-9_-]*", text))
            if posixpath.basename(f) == "Cargo.toml" and "/crates/" in "/" + f:
                m = re.search(r"(?ms)^\[package\]\s*(.*?)(?=^\[|\Z)", text)
                if m:
                    name = re.search(r'(?m)^name\s*=\s*"([^"]+)"', m.group(1))
                    if name:
                        self.crates[name.group(1)] = f
            if self.name == CORE and (f.endswith((".cpp", ".h", ".rs", ".py"))):
                is_test = bool(re.search(r"(^|/)(tests?|fuzz)(/|$)|_tests?\.|tests?\.(?:cpp|rs|py)$", f))
                if not is_test and ("/rpc" in "/" + f or "rpc" in posixpath.basename(f).lower() or f.startswith("src/omnicore/")):
                    for m in re.finditer(r'"((?:omni_)?[a-z][a-z0-9_]{3,})"', text):
                        # Bitcoin/Omni RPC registration: {"category", &function, "name", ...}
                        self.rpcs[m.group(1)].add(f)
        self.source_words = words
        self.source_flags = flags
        # Bitcoin Core options are commonly written as -flag=... or {"-name", ...}.
        self.rpc_index = {}
        for name in list(self.rpcs):
            if name.startswith("omni_") or name in RPC_NAMES:
                self.rpc_index[name] = sorted(self.rpcs[name])
        self.cargo_names = set(self.crates)
        for f in self.files:
            if posixpath.basename(f) in ("Cargo.toml", "Cargo.lock"):
                try:
                    t = (self.path / f).read_text(errors="replace")
                except OSError:
                    continue
                self.cargo_names.update(re.findall(r'(?m)^\s*(?:name\s*=\s*)?"?([A-Za-z0-9_-]+)"?\s*(?:=|$)', t))
                self.cargo_names.update(re.findall(r'name\s*=\s*"([^"]+)"', t))

    def blame(self, doc):
        if not hasattr(self, "_blames"):
            self._blames = {}
        if doc not in self._blames:
            result = {}
            raw = git(self.path, "blame", "--line-porcelain", "--", doc, check=False, timeout=60)
            current = 0
            for line in raw.decode("utf-8", "replace").splitlines():
                m = re.match(r"^[0-9a-f]{40,64} \d+ (\d+)(?: \d+)?$", line)
                if m:
                    current = int(m.group(1))
                elif line.startswith("committer-time ") and current:
                    result[current] = int(line.split()[1])
            self._blames[doc] = result
        return self._blames[doc]


RPC_NAMES = {
    "getblockchaininfo", "getnetworkinfo", "getrawtransaction", "sendrawtransaction",
    "getblock", "getblockhash", "getblockcount", "getbestblockhash", "gettxout",
    "decoderawtransaction", "createrawtransaction", "signrawtransactionwithwallet",
    "getwalletinfo", "getbalance", "listunspent", "getnewaddress", "getmempoolinfo",
    "estimatesmartfee", "getpeerinfo", "getconnectioncount", "scantxoutset",
    "getdescriptorinfo", "importmempool", "testmempoolaccept", "generatetoaddress",
    "sendtoaddress", "listtransactions", "gettransaction", "stop", "help",
}
# Very short names such as "stop" and "help" are too ambiguous for drift mapping.
RPC_NAMES -= {"stop", "help"}


def candidate_paths(repo, doc, line):
    """Extract plausible repository paths from a line: (display, resolved path, kind)."""
    found = {}
    spans = occurrences(line)
    candidates = []
    for s in spans:
        s = s.strip()
        s = re.sub(r"#L\d+(?:-L?\d+)?$", "", s)
        s = re.sub(r":\d+(?:-\d+)?$", "", s)
        s = re.sub(r"(?<=\.[A-Za-z0-9])::?[A-Za-z_][\w:]*$", "", s) if not s.startswith("http") and re.search(r"\.[A-Za-z0-9]+::?[A-Za-z_]", s) else s
        candidates.append((s, True))
    cleaned = re.sub(r"https?://[^\s<>\)\]]+", " ", line)
    for m in re.finditer(r"(?<![\w./:@-])(?:\.{1,2}/)?(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+/?", cleaned):
        s = m.group().rstrip(".,;:")
        if s not in spans:
            candidates.append((s, False))
    for m in LINK.finditer(line):
        target = resolve(doc, m.group(1).strip("<>"))
        if target is not None:
            found[target] = (m.group(1).strip("<>"), target, "link")

    for s, quoted in candidates:
        if not s or len(s) > 240 or re.search(r"[\s*?\[\]{}<>$=|,;'\"()]", s):
            continue
        if "://" in s or s.startswith(("-", "/", "~", "@", "#")) or "::" in s:
            continue
        if any(x in s for x in ("...", "<", ">", "\\")):
            continue
        s = s.split("#", 1)[0]
        if not s:
            continue
        relative = posixpath.normpath(posixpath.join(posixpath.dirname(doc), s))
        root = posixpath.normpath(s)
        if root == ".":
            continue
        # Prefer an existing path, relative to the document first.
        existing = next((p for p in (root, relative) if p in repo.paths and not p.startswith("../")), None)
        if existing:
            if "/" not in s and not (quoted and FILE_END.search(s)):
                continue
            if "/" not in s and existing in repo.roots:
                continue
            found.setdefault(existing, (s, existing, "path"))
            continue
        if "/" in s:
            first = s.split("/")[0]
            rooted = first in repo.roots or first in (".", "..")
            if quoted and rooted:
                # Require a file extension or a directory-like path under a known root.
                if FILE_END.search(s) or s.endswith("/") or (first in repo.roots and s.count("/") >= 2):
                    target = relative if first in (".", "..") or posixpath.dirname(doc) and relative.split("/")[0] == posixpath.dirname(doc).split("/")[0] and posixpath.dirname(relative) in repo.paths else root
                    if root.split("/")[0] in repo.roots:
                        target = root
                    if not target.startswith("../"):
                        found.setdefault(target, (s, target, "path"))
            elif not quoted and rooted and FILE_END.search(s):
                found.setdefault(root, (s, root, "path"))
        elif quoted and FILE_END.search(s):
            matches = repo.base.get(s, [])
            if len(matches) == 1:
                found.setdefault(matches[0], (s, matches[0], "basename"))
            elif not matches:
                found.setdefault(s, (s, root if not posixpath.dirname(doc) else relative, "basename"))
    return list(found.values())


class Maintenance:
    def __init__(self, gh, temp):
        self.gh = gh
        self.temp = Path(temp)
        self.repos = {}
        self.findings = []
        self.seen = set()
        self.skipped = []
        self.notes = []
        self.releases = {}
        self.issues = {}
        self.milestones = {}
        self.item_cache = {}
        self.external = defaultdict(list)
        self.failures = 0

    def add(self, category, repo, path, message, line=None, weight=0):
        r = self.repos.get(repo)
        branch = r.branch if r else "main"
        archived = r.archived if r else False
        if path:
            source = f"[{label(repo + '/' + path)}{(':'+str(line)) if line else ''}]({doc_url(repo, branch, path, line)})"
        else:
            source = label(repo)
        text = f"{source} — {message}"
        key = (category, repo, path, message)
        if key in self.seen:
            return
        self.seen.add(key)
        self.findings.append(dict(category=category, repo=repo, path=path or "",
                                  priority=(priority(repo, path or "", archived), weight),
                                  text=text))

    def skip(self, what, error):
        status = getattr(error, "status", None)
        reason = str(error)
        if status in (401, 403, 404):
            kind = "access denied, unavailable, or rate limited"
        else:
            kind = "could not complete"
        msg = f"{label(what)}: {kind} ({label(reason[:220])})."
        if msg not in self.skipped:
            self.skipped.append(msg)

    def attempt(self, what, fn, default=None):
        try:
            return fn()
        except (ApiError, RuntimeError, OSError, subprocess.SubprocessError, ValueError) as e:
            self.skip(what, e)
            return default

    def discover(self, local=None):
        metas = self.gh.pages(f"/orgs/{ORG}/repos?type=public")
        metas = [m for m in metas if not m.get("private") and m.get("visibility", "public") == "public"]

        def load(m):
            name = m["name"]
            if local and (Path(local) / name / ".git").exists():
                dest = Path(local) / name
            else:
                dest = self.temp / name
                env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
                p = subprocess.run(
                    ["git", "clone", "--quiet", "--no-tags", "--single-branch",
                     "--branch", m["default_branch"], f"https://github.com/{ORG}/{name}.git", str(dest)],
                    capture_output=True, timeout=300, env=env)
                if p.returncode:
                    raise RuntimeError(p.stderr.decode("utf-8", "replace").strip()[-300:])
            return Repo(m, dest)

        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = {m["name"]: pool.submit(load, m) for m in metas}
            for name, f in futures.items():
                try:
                    self.repos[name] = f.result()
                except (RuntimeError, OSError, subprocess.SubprocessError) as e:
                    self.skip(f"{name}: clone public repository", e)
        self.metas = {m["name"]: m for m in metas}

    def collect(self):
        def one(m):
            name = m["name"]
            base = f"/repos/{ORG}/{name}"
            result = {}
            calls = {}
            if m.get("has_issues", True):
                calls["issues"] = base + "/issues?state=open"
                calls["milestones"] = base + "/milestones?state=open"
            elif name == CORE:
                calls["issues"] = base + "/issues?state=open"
                calls["milestones"] = base + "/milestones?state=open"
            calls["releases"] = base + "/releases"
            for key, path in calls.items():
                try:
                    result[key] = self.gh.pages(path)
                except ApiError as e:
                    result[key] = e
            return name, result

        with ThreadPoolExecutor(max_workers=5) as pool:
            for name, result in pool.map(one, self.metas.values()):
                m = self.metas[name]
                if not m.get("has_issues", True) and name != CORE:
                    self.notes.append(name)
                for key, value in result.items():
                    if isinstance(value, ApiError):
                        self.skip(f"{name}: read {key}", value)
                        continue
                    if key == "issues":
                        self.issues[name] = [i for i in value if "pull_request" not in i]
                        for i in value:
                            self.item_cache[(name, i["number"])] = i
                    elif key == "milestones":
                        self.milestones[name] = value
                    elif key == "releases":
                        tags = []
                        r = self.repos.get(name)
                        if not value and r:
                            # Only mastercoin-core falls back to tags; historical tags in
                            # other repositories do not necessarily represent releases.
                            if name == CORE:
                                tags = self.attempt(f"{name}: read tags", lambda: [t["name"] for t in self.gh.pages(f"/repos/{ORG}/{name}/tags")], [])
                        self.releases[name] = latest_release(value, tags)

    def profile(self, before, feed_file=None):
        after = before
        try:
            if feed_file:
                data = Path(feed_file).read_bytes()
            else:
                req = urllib.request.Request(FEED, headers={"User-Agent": "mastercoin-org-profile"})
                with urllib.request.urlopen(req, timeout=30) as response:
                    data = response.read(2_000_001)
                if len(data) > 2_000_000:
                    raise ValueError("Feed is unexpectedly large")
            line = latest_line(data)
        except (OSError, ValueError, ET.ParseError) as e:
            self.skip("profile: read Updates feed; previous line retained", e)
            self.failures += 1
        else:
            after = rewrite(after, line)

        if CORE in self.milestones:
            ms = sorted(self.milestones[CORE], key=lambda m: (m.get("due_on") or "9999", m["number"]))
            rows = []
            for m in ms:
                due = f'due {m["due_on"][:10]}' if m.get("due_on") else "no due date"
                rows.append(f'- [{label(m["title"])}]({m["html_url"]}) — {m["open_issues"]} open, {m["closed_issues"]} closed; {due}')
            body = "## Milestones\n\n" + ("\n".join(rows) if rows else "No open milestones.")
            after = section(after, "milestones", body)

        if CORE in self.issues:
            good = sorted((i for i in self.issues[CORE] if is_good(i)), key=lambda i: -i["number"])
            rows = [f'- [{label(i["title"])}]({i["html_url"]})' for i in good[:8]]
            body = "## Good first issues\n\n" + ("\n".join(rows) if rows else "No open good first issues.")
            after = section(after, "good-first-issues", body)
        return after

    def item(self, repo, number):
        key = (repo, number)
        if key not in self.item_cache:
            try:
                self.item_cache[key] = self.gh.call(f"/repos/{ORG}/{repo}/issues/{number}")
            except ApiError as e:
                self.item_cache[key] = None
                if e.status in (401, 403, 429, 0) or e.status >= 500:
                    self.skip(f"{repo}: read issue or pull request status", e)
        return self.item_cache[key]

    def check_tracking(self):
        today = NOW.astimezone(ZoneInfo("America/Indiana/Indianapolis")).date().isoformat()
        for name, metas in self.milestones.items():
            for m in metas:
                if m.get("due_on") and m["due_on"][:10] < today and m["open_issues"] > 0:
                    self.add("Overdue milestones", name, "",
                             f'[{label(m["title"])}]({m["html_url"]}) was due {m["due_on"][:10]} and has {m["open_issues"]} open items',
                             weight=1)
        for name, issues in self.issues.items():
            unlabeled = [i for i in issues if not i.get("labels") and not (name == REPORT_REPO and i["title"] == TITLE)]
            if unlabeled:
                # One entry per repository keeps historical repositories from flooding the report.
                links = [f'[{label(str(i["number"]))}]({i["html_url"]})' for i in sorted(unlabeled, key=lambda i: i["number"])]
                shown = ", ".join(links[:12])
                if len(links) > 12:
                    shown += f", and {len(links)-12} more"
                self.add("Unlabeled issues", name, "",
                         f'{len(unlabeled)} open issue(s) without labels: {shown}', weight=6)
            r = self.repos.get(name)
            for i in issues:
                if not is_good(i):
                    continue
                link = f'[{label(i["title"])}]({i["html_url"]})'
                if age(i["updated_at"]) >= 30:
                    self.add("Stale good first issues", name, "",
                             f'{link} — last activity {day(i["updated_at"])}', weight=1)
                if not r:
                    continue
                missing = []
                body = (i.get("title") or "") + "\n" + (i.get("body") or "")
                for _, line in enumerate(body.splitlines(), 1):
                    if HISTORICAL.search(line):
                        continue
                    for display, target, kind in candidate_paths(r, "", line):
                        if kind == "basename":
                            continue
                        if not r.exists(target):
                            missing.append(display)
                    for _, url in extract_links(line):
                        ref = github_file(url, self.repos)
                        if ref:
                            other, path = ref
                            if not self.repos[other].exists(path):
                                missing.append(f"{other}/{path}")
                if missing:
                    self.add("Stale good first issues", name, "",
                             f'{link} references missing paths: ' + ", ".join(code(x) for x in list(dict.fromkeys(missing))[:8]),
                             weight=1)

    def prefetch_status(self):
        missing = []
        self.claims = {}
        docs = []
        for r in self.repos.values():
            for d, text in r.docs.items():
                docs.append((priority(r.name, d, r.archived), r.name, d, text))
        for _, name, d, text in sorted(docs, key=lambda x: x[:3]):
            claims = []
            for n, line in prose_lines(text):
                if "#" not in line and "/pull/" not in line and "/issues/" not in line:
                    continue
                for explicit, num, claim in status_claims(line):
                    target = explicit
                    if not target:
                        # Default .github documents refer to mastercoin-core.
                        target = CORE if name == REPORT_REPO else name
                    if target not in self.metas:
                        continue
                    claims.append((n, target, num, claim))
                    if (target, num) not in self.item_cache:
                        missing.append((target, num))
            self.claims[(name, d)] = claims
        missing = list(dict.fromkeys(missing))
        # Keep the daily job within the Actions token's API budget.
        limit = max(0, 650 - self.gh.calls)
        if len(missing) > limit:
            self.skipped.append(f"PR and issue status: {len(missing)-limit} lower-priority lookups skipped to stay within the API budget.")
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(lambda k: self.item(*k), missing[:limit]))

    def check_repo(self, r):
        name = r.name
        r.load_history()
        r.load_source()
        for d, original in sorted(r.docs.items()):
            text = original
            if posixpath.basename(d) == "CMakeLists.txt":
                # Build manifests are source code, not prose documentation.
                continue
            primary = primary_doc(name, d)

            # Link checks cover the original scope; stale-doc checks cover every tracked doc.
            if primary:
                for n, link in extract_links(text):
                    url = external(link)
                    if url:
                        self.external[url].append((name, d, n))
                    else:
                        target = resolve(d, link)
                        if target is not None and not r.exists(target):
                            self.add("Missing relative links", name, d, f"{code(link)} does not exist", n, 0)

            versions = stale_versions(text, name, self.releases)
            if versions:
                n = versions[0][0]
                details = "; ".join(f"L{line}: {msg}" if idx else msg
                                    for idx, (line, msg) in enumerate(versions[:3]))
                if len(versions) > 3:
                    details += f"; and {len(versions)-3} more"
                self.add("Stale versions", name, d, details, n, 2)

            drift = {}
            dead = {}
            doc_last = r.last.get(d)
            for n, line in enumerate(text.splitlines(), 1):
                historical = bool(HISTORICAL.search(line))
                # The text of an external link names something outside this repository.
                reference_line = re.sub(r"!?\[[^\]\n]*\]\((?:https?://|mailto:)[^)]*\)", " ", line)
                for display, target, kind in candidate_paths(r, d, reference_line):
                    if target == d:
                        continue
                    if r.exists(target):
                        if doc_last and target and not target.lower().endswith((".md", ".txt")):
                            changed = r.last_change(target)
                            if changed and r.changed_after(changed[1], doc_last[1]):
                                drift.setdefault(target, (n, changed))
                    elif not historical:
                        if kind == "link":
                            dead.setdefault(("file", display), n)
                            continue
                        if generated(display) or generated(target):
                            continue
                        if r.suffix_exists(display):
                            continue
                        core = self.repos.get(CORE)
                        if name != CORE and core and (core.exists(target) or core.suffix_exists(display)):
                            continue
                        if kind == "basename":
                            # Bare names are often generated outputs or files from other projects.
                            # Flag them only if that exact file previously existed here.
                            if display not in r.deleted_names:
                                continue
                        dead.setdefault(("file", display), n)

                for tok in occurrences(line):
                    tok = tok.strip()
                    if tok in r.crates:
                        target = posixpath.dirname(r.crates[tok])
                        changed = r.last_change(target)
                        if doc_last and changed and r.changed_after(changed[1], doc_last[1]):
                            drift.setdefault(f"{tok} ({target})", (n, changed))
                    rpc = re.sub(r"\(\)$", "", tok)
                    if name == CORE and (re.fullmatch(r"omni_[a-z0-9]+(?:_[a-z0-9]+)*", rpc) or rpc in RPC_NAMES):
                        sources = r.rpc_index.get(rpc, [])
                        if sources and doc_last:
                            changes = [(r.last[s], s) for s in sources if s in r.last]
                            changed = [(c, s) for c, s in changes if r.changed_after(c[1], doc_last[1])]
                            if changed:
                                c, s = max(changed)
                                drift.setdefault(f"{rpc} ({s})", (n, c))
                        elif rpc.startswith("omni_") and rpc not in r.source_words and not historical:
                            dead.setdefault(("RPC", rpc), n)

                # Explicitly named crates which no longer exist.
                if not historical:
                    for m in re.finditer(r"\x60([a-zA-Z][\w-]*)\x60\s+crate\b|\bcrate\s+\x60([a-zA-Z][\w-]*)\x60", line):
                        crate = m.group(1) or m.group(2)
                        if crate not in ("std", "core", "alloc") and crate not in r.cargo_names and crate.replace("-", "_") not in r.source_words:
                            dead.setdefault(("crate", crate), n)

                if not historical:
                    for flag in cli_flags(line):
                        if not flag_exists(r, flag):
                            dead.setdefault(("CLI flag", flag), n)

            if drift and doc_last:
                items = list(drift.items())
                # Prioritise explicitly named files over broad directories.
                items.sort(key=lambda x: (x[0] not in r.files, x[1][0]))
                details = "; ".join(f"{code(p)} changed {day(c[0])}" for p, (_, c) in items[:3])
                if len(items) > 3:
                    details += f"; and {len(items)-3} more referenced paths"
                self.add("Code drift", name, d,
                         f"doc last changed {day(doc_last[0])}; {details}", items[0][1][0], 4)

            if dead:
                items = list(dead.items())
                details = "; ".join(f"{kind} {code(value)}" for (kind, value), _ in items[:4])
                if len(items) > 4:
                    details += f"; and {len(items)-4} more"
                self.add("Dead references", name, d, "not found: " + details, items[0][1], 0)

            statuses = []
            for n, target, num, claim in self.claims.get((name, d), []):
                key = (target, num)
                item = self.item_cache.get(key)
                if not item:
                    continue
                actual = status_mismatch(claim, item)
                if actual == "check-draft":
                    if item.get("pull_request") is not None:
                        detail_key = (target, -num)
                        if detail_key not in self.item_cache:
                            self.item_cache[detail_key] = self.attempt(
                                f"{target}: read pull request {num}",
                                lambda: self.gh.call(f"/repos/{ORG}/{target}/pulls/{num}"))
                        detail = self.item_cache[detail_key]
                        actual = "open and not a draft" if detail and detail.get("draft") is False else None
                    else:
                        actual = "an issue, not a draft pull request"
                if actual:
                    message = f'[{label(target + " " + str(num))}]({item["html_url"]}) is called {claim}, actually {actual}'
                    if all(message != previous for _, previous in statuses):
                        statuses.append((n, message))
            if statuses:
                details = "; ".join(x for _, x in statuses[:3])
                if len(statuses) > 3:
                    details += f"; and {len(statuses)-3} more"
                self.add("Incorrect PR or issue status", name, d, details, statuses[0][0], 0)

            dated = []
            for n, line in enumerate(text.splitlines(), 1):
                todo = bool(TODO.search(line))
                asof = bool(ASOF.search(line))
                dates = [parse_date(m) for m in DATE.finditer(line)] if (asof or re.search(r"\b(?:current|latest) (?:version|release)\b", line, re.I)) else []
                dates = [x for x in dates if x]
                if todo or asof or dates:
                    dated.append((n, line, todo, asof, dates))
            if dated:
                try:
                    blamed = r.blame(d)
                except (RuntimeError, OSError, subprocess.SubprocessError):
                    blamed = {}
                if not blamed:
                    self.skip(f"{name}: git blame for some documents", RuntimeError("line history unavailable"))
                old = []
                old_todos = []
                for n, line, todo, asof, dates in dated:
                    ts = blamed.get(n)
                    if ts is None:
                        continue
                    if todo and age(ts) >= 30:
                        old_todos.append((n, f"L{n} {code(TODO.search(line).group())} (line changed {day(ts)})"))
                    old_dates = [x for x in dates if age(x) > 60]
                    if old_dates:
                        old.append((n, f"L{n} date {old_dates[0]:%Y-%m-%d} (line changed {day(ts)})"))
                    elif asof and age(ts) > 60:
                        old.append((n, f"L{n} {code(ASOF.search(line).group())} (line changed {day(ts)})"))
                for category, rows in (("Old dates", old), ("Old TODOs", old_todos)):
                    if rows:
                        msg = "; ".join(x for _, x in rows[:3])
                        if len(rows) > 3:
                            msg += f"; and {len(rows)-3} more"
                        self.add(category, name, d, msg, rows[0][0], 5)

            if doc_last and age(doc_last[0]) >= 90:
                directory = posixpath.dirname(d)
                prefix = directory + "/" if directory else ""
                active = []
                for f, (ts, sha) in r.last.items():
                    if f == d or f not in r.files:
                        continue
                    if posixpath.dirname(f) == directory and age(ts) <= 30:
                        active.append((ts, f))
                # Root is too broad to call a single actively changing directory unless
                # several sibling files changed.
                if len(active) >= (3 if not prefix else 2):
                    ts, f = max(active)
                    self.add("Untouched docs in active directories", name, d,
                             f"doc last changed {day(doc_last[0])}; {len(active)} neighbouring files changed in the last 30 days, most recently {code(f)} on {day(ts)}",
                             weight=5)

    def check_links(self):
        results = LinkChecker().run(self.external)
        unchecked = 0
        for url, status in results.items():
            if status == "unchecked":
                unchecked += 1
            elif status in (404, 410):
                for name, d, n in self.external[url]:
                    self.add("Dead links", name, d, f"{code(url)} returned HTTP {status}", n, 1)
        if unchecked:
            self.skipped.append(f"External links: {unchecked} URLs were not checked because the link-check time budget expired.")
        print(f"Checked {len(results)-unchecked} unique external URLs; {unchecked} unchecked.")

    def report(self):
        ordered = sorted(self.findings, key=lambda f: (
            f["priority"], f["repo"] != CORE, f["repo"].lower(), f["path"], f["category"], f["text"]))
        lines = [
            "<!-- org-maintenance:rolling -->",
            "Daily mechanical report. The maintainer routes these findings; prose is not edited automatically.",
            "",
            f"{len(ordered)} findings across {len(self.repos)} public repositories." if ordered else
            f"No findings across {len(self.repos)} public repositories.",
            "",
        ]
        shown = 0
        for f in ordered[:40]:
            entry = f'- [ ] **{f["category"]}:** {f["text"]}'
            if len("\n".join(lines)) + len(entry) > 45000:
                break
            lines.append(entry)
            shown += 1
        rest = ordered[shown:]
        if rest:
            counts = Counter(f["category"] for f in rest)
            lines += ["", f"**{len(rest)} more findings:** " + ", ".join(f"{k}: {v}" for k, v in counts.most_common()) + "."]
        if self.skipped:
            skipped = self.skipped
            lines += ["", "### Skipped checks", ""]
            lines += ["- " + s for s in skipped[:20]]
            if len(skipped) > 20:
                lines.append(f"- {len(skipped)-20} more skipped checks; see the workflow run.")
        if self.notes:
            lines += ["", "Issues are disabled, so issue and milestone checks were skipped in: " +
                      ", ".join(label(n) for n in sorted(self.notes)) + "."]
        return "\n".join(lines).rstrip() + "\n"

    def publish(self, body):
        base = f"/repos/{ORG}/{REPORT_REPO}/issues"
        all_issues = self.gh.pages(base + "?state=all")
        matches = sorted((i for i in all_issues if "pull_request" not in i and i["title"] == TITLE),
                         key=lambda i: i["number"])
        needs_open = bool(self.findings or self.skipped)
        if not matches:
            if not needs_open:
                print("No findings and no existing report issue.")
                return
            issue = self.gh.call(base, "POST", {"title": TITLE, "body": body})
            print("Created " + issue["html_url"])
            return
        issue = matches[0]
        desired = "open" if needs_open else "closed"
        data = {"body": body}
        if issue["state"] != desired:
            data["state"] = desired
        updated = self.gh.call(f'{base}/{issue["number"]}', "PATCH", data)
        print(f'Report {desired}: {updated["html_url"]}')
        if len(matches) > 1:
            print("Warning: multiple pre-existing Org maintenance issues; updated the oldest and created none.")


def generated(path):
    parts = path.strip("/").split("/")
    if any(p in ("target", "build", "dist", "out", ".build", "node_modules", "__pycache__") for p in parts[:-1]):
        return True
    base = parts[-1]
    if not base or base.endswith(("_", "-")):
        return True
    if path.startswith(("./", )):
        return True
    # Built executables live beside Qt and node sources after compilation.
    if re.fullmatch(r"src/(?:qt/)?(?:bitcoin|bitcoind|omnicore|omnicored|mastercoin|mastercoind)(?:-[a-z]+)?(?:\.exe)?", path):
        return True
    return path.split("/")[-1] in ("wallet.dat", "bitcoin.conf", "omnicore.conf", "mastercoin.conf", "debug.log")


def github_file(url, repos):
    try:
        p = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    if p.netloc.lower() != "github.com":
        return None
    parts = urllib.parse.unquote(p.path).strip("/").split("/")
    if len(parts) < 5 or parts[0].lower() != ORG.lower() or parts[2] not in ("blob", "tree"):
        return None
    names = {n.lower(): n for n in repos}
    name = names.get(parts[1].lower())
    if not name:
        return None
    r = repos[name]
    rest = "/".join(parts[3:])
    for branch in (r.branch, "HEAD"):
        if rest.startswith(branch + "/"):
            return name, rest[len(branch)+1:]
    return None


def cli_flags(line):
    """Flags in commands for this project's own binaries, or explicitly named flags."""
    flags = []
    for m in re.finditer(r"\b(?:bitcoin-cli|omnicore-cli|mastercoin-cli|bitcoind|omnicored|mastercoind|bitcoin-qt|omnicore-qt|mastercoin-qt)\s+([^\n|;&#\x60]*)", line):
        command = m.group(1)
        # Only long GNU-style flags; Bitcoin's single-dash options are more ambiguous.
        flags += re.findall(r"(?<![\w-])--[A-Za-z][A-Za-z0-9_-]*", command)
        for single in re.findall(r"(?<![\w-])-[A-Za-z][A-Za-z0-9_-]+", command):
            if single not in ("-help",):
                flags.append(single)
    for m in re.finditer(r"\x60(--?[A-Za-z][A-Za-z0-9_-]*)(?:=[^\x60]*)?\x60\s+(?:CLI\s+)?(?:flag|option|argument)\b|\b(?:CLI flag|command-line flag|command-line option)\s+\x60(--?[A-Za-z][A-Za-z0-9_-]*)(?:=[^\x60]*)?\x60", line, re.I):
        flags.append(m.group(1) or m.group(2))
    return list(dict.fromkeys(flags))


def flag_exists(r, flag):
    if flag in r.source_flags:
        return True
    bare = flag.lstrip("-")
    if bare in r.source_words:
        return True
    # Negated Bitcoin options: -noindex -> index.
    if bare.startswith("no") and bare[2:] in r.source_words:
        return True
    if bare.replace("-", "_") in r.source_words:
        return True
    # Other tools commonly invoked near a project binary.
    return flag in {"--help", "--version", "--", "-h", "-v"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--readme", default="profile/README.md")
    parser.add_argument("--feed-file")
    parser.add_argument("--dry-run", action="store_true", help="print proposed changes without writing files or issues")
    parser.add_argument("--no-publish", action="store_true", help="update the local profile only (pull request checks)")
    parser.add_argument("--report-file", help="also save the full ranked findings as JSON")
    parser.add_argument("--local-repos", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.dry_run and args.report_file:
        parser.error("--report-file cannot be combined with --dry-run")

    path = Path(args.readme)
    before = path.read_bytes().decode("utf-8")
    gh = GitHub(dry_run=args.dry_run or args.no_publish)
    with tempfile.TemporaryDirectory(prefix="org-maintenance-") as temp:
        m = Maintenance(gh, temp)
        m.discover(args.local_repos)
        m.collect()
        after = m.profile(before, args.feed_file)
        # Include document changes from the checked-out .github repository.
        if REPORT_REPO in m.repos and (Path.cwd() / ".git").exists() and (Path.cwd() / "profile/README.md").resolve() == path.resolve():
            r = m.repos[REPORT_REPO]
            local = Repo(r.meta, Path.cwd())
            r.files, r.paths, r.base, r.links = local.files, local.paths, local.base, local.links
            r.docs = local.docs
        if REPORT_REPO in m.repos:
            m.repos[REPORT_REPO].docs["profile/README.md"] = after
        m.check_tracking()
        m.prefetch_status()
        for name in sorted(m.repos, key=lambda n: (n != CORE, m.repos[n].archived, n != REPORT_REPO, n.lower())):
            start = time.monotonic()
            r = m.repos[name]
            m.attempt(f"{name}: documentation checks", lambda: m.check_repo(r))
            print(f"{name}: {len(r.docs)} docs checked in {time.monotonic()-start:.1f}s", flush=True)
        m.check_links()
        body = m.report()

        if before != after:
            diff = difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                        fromfile=str(path), tofile=str(path))
            print("".join(diff))
            if not args.dry_run:
                path.write_bytes(after.encode("utf-8"))
        else:
            print("Profile is unchanged.")

        if args.dry_run or args.no_publish:
            print(body)
        else:
            m.publish(body)

        full = sorted(m.findings, key=lambda f: (f["priority"], f["repo"] != CORE, f["repo"].lower(), f["path"], f["category"], f["text"]))
        if args.report_file:
            Path(args.report_file).write_text(json.dumps({"findings": full, "skipped": m.skipped}, indent=2))
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as out:
                text = "# Org maintenance\n\n" + body + "\n### All findings\n\n"
                text += "\n".join(f'- **{f["category"]}:** {f["text"]}' for f in full)
                out.write(text[:900000] + "\n")
        print(f"{len(m.findings)} findings; {len(m.skipped)} skipped checks; {gh.calls} GitHub API calls.")
        return 1 if m.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
