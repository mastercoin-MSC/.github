#!/usr/bin/env python3
"""Update the Latest update line in the organisation profile from mastercoin.org."""
import argparse
from datetime import datetime
from pathlib import Path
import re
import urllib.request
import xml.etree.ElementTree as ET

FEED = "https://mastercoin.org/updates/feed.xml"
START = "<!-- latest-update:start -->"
END = "<!-- latest-update:end -->"
ATOM = "{http://www.w3.org/2005/Atom}"
POST = re.compile(r"https://mastercoin\.org/updates/(\d{3,})-[a-z0-9]+(?:-[a-z0-9]+)*\.html")


def escape_title(title):
    out = []
    for ch in " ".join(title.split()):
        if ch == "&":
            out.append("&amp;")
        elif ch == "<":
            out.append("&lt;")
        elif ch == ">":
            out.append("&gt;")
        elif ch in "\\[]*_@":
            out.append(ch if ch == "@" else "\\" + ch)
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
        date = datetime.fromisoformat(published.replace("Z", "+00:00"))
        if date.tzinfo is None:
            raise ValueError("Feed entry date has no time zone")
        candidates.append(((date, int(match.group(1))), links[0], title))
    if not candidates:
        raise ValueError("Feed contains no posts")
    _, link, title = max(candidates, key=lambda item: item[0])
    return f"**Latest update:** [{escape_title(title)}]({link})"


def rewrite(readme, line):
    if readme.count(START) != 1 or readme.count(END) != 1:
        raise ValueError("Expected exactly one pair of Latest update markers")
    start = readme.index(START) + len(START)
    end = readme.index(END)
    if end < start:
        raise ValueError("Latest update markers are out of order")
    newline = "\r\n" if "\r\n" in readme else "\n"
    return readme[:start] + newline + line + newline + readme[end:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--readme", default="profile/README.md")
    parser.add_argument("--feed-file")
    args = parser.parse_args()
    if args.feed_file:
        data = Path(args.feed_file).read_bytes()
    else:
        request = urllib.request.Request(FEED, headers={"User-Agent": "mastercoin-org-profile"})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError("Feed is unexpectedly large")
    path = Path(args.readme)
    before = path.read_bytes().decode("utf-8")
    after = rewrite(before, latest_line(data))
    if before == after:
        print("Latest update is unchanged.")
    else:
        path.write_bytes(after.encode("utf-8"))
        print("Updated Latest update.")


if __name__ == "__main__":
    main()
