"""Tells Bing (and the other IndexNow search engines) which pages changed.

    python _src/tools/indexnow.py --since <commit>                 # wait until live, then send
    python _src/tools/indexnow.py --since <commit> --follow main   # the same, up to main's latest commit
    python _src/tools/indexnow.py --since <commit> --dry-run       # only list the pages

Run by .github/workflows/indexnow.yml after each publish. IndexNow is for pages
that are new, changed or deleted, never for the whole site, so this compares the
pages of sitemap.xml between the two commits. A page where only the version of a
style sheet or script changed (?v=…) is left out.

Two publishes close together: GitHub Pages drops the first and publishes only the
second, so the first version never goes live. With --follow the wait moves on to
the newer commit and sends the pages of both.

The key is the <key>.txt file at the site's root, whose only content is the key.
It is public by design: it shows the search engines that the site itself sends
the list. Google doesn't use IndexNow; it reads sitemap.xml.
"""

import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENDPOINT = "https://api.indexnow.org/indexnow"
LIMIT = 10_000          # URLs in one request
WAIT, PAUSE = 1200, 20  # seconds to wait for GitHub Pages to publish (indexnow.yml stops at 25 minutes), and between looks
AGENT = {"User-Agent": "indexnow-client/1.0"}


def git(*args) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout.decode("utf-8")


def at(commit: str, path: str) -> str:
    """A file's text in a commit ("" if it isn't there)."""
    try:
        return git("show", f"{commit}:{path}")
    except subprocess.CalledProcessError:
        return ""


def pages(sitemap: str) -> dict:
    """{file in the repository: URL} for each page of a sitemap."""
    out = {}
    for url in re.findall(r"<loc>([^<]+)</loc>", sitemap):
        path = re.sub(r"^https?://[^/]+/", "", url)
        out[path + "index.html" if path == "" or path.endswith("/") else path] = url
    return out


def without_versions(text: str) -> str:
    return re.sub(r"\?v=[\w.]+", "", text)


def changed(since: str, head: str = "HEAD") -> tuple:
    """({file: URL} of new and changed pages, [URLs of deleted pages])."""
    now, before = pages(at(head, "sitemap.xml")), pages(at(since, "sitemap.xml"))
    touched = set(git("diff", "--name-only", "--no-renames", "-z", since, head).split("\0"))
    live = {f: u for f, u in now.items()
            if f in touched and without_versions(at(since, f)) != without_versions(at(head, f))}
    return live, [u for f, u in before.items() if f not in now and f in touched]


def key() -> str:
    for file in sorted(ROOT.glob("*.txt")):
        if re.fullmatch(r"[0-9a-f]{32}", file.stem) and file.read_text(encoding="utf-8").strip() == file.stem:
            return file.stem
    raise SystemExit("no IndexNow key file (<key>.txt) at the site's root")


def fetch(url: str) -> bytes:
    fresh = f"{url}?indexnow={int(time.time())}"   # past the CDN's cache
    try:
        with urllib.request.urlopen(urllib.request.Request(fresh, headers=AGENT), timeout=30) as r:
            return r.read()
    except (urllib.error.URLError, OSError):
        return b""


def is_live(live: dict, head: str, key_url: str, name: str) -> bool:
    """True if the site serves the key and the new version of a changed page."""
    file, url = next(iter(live.items()), ("", ""))
    return fetch(key_url).strip() == name.encode() and (not file or fetch(url) == at(head, file).encode("utf-8"))


def latest(branch: str, head: str) -> str:
    """The branch's latest commit on GitHub (`head` if GitHub doesn't answer)."""
    try:
        git("fetch", "-q", "origin", branch)
        return git("rev-parse", "FETCH_HEAD").strip()
    except subprocess.CalledProcessError:
        return head


def send(host: str, name: str, urls: list) -> int:
    body = json.dumps({"host": host, "key": name, "keyLocation": f"https://{host}/{name}.txt", "urlList": urls}).encode("utf-8")
    request = urllib.request.Request(ENDPOINT, data=body, headers={**AGENT, "Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(request, timeout=60) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def main() -> int:
    parser = argparse.ArgumentParser(description="Send the changed pages to IndexNow.")
    parser.add_argument("--since", required=True, help="the commit of the last list sent")
    parser.add_argument("--follow", metavar="BRANCH", help="compare with this branch's latest commit on GitHub, not with HEAD")
    parser.add_argument("--dry-run", action="store_true", help="list the pages, send nothing")
    args = parser.parse_args()

    head, seen, end = "HEAD", None, time.time() + WAIT
    while True:
        if args.follow:
            head = latest(args.follow, head)
        if head != seen:   # the first look, or a newer publish
            seen = head
            live, gone = changed(args.since, head)
            urls = [*live.values(), *gone][:LIMIT]
            print(f"{head[:8]}: {len(live)} new or changed pages, {len(gone)} deleted", flush=True)
            for url in urls:
                print(" ", url, flush=True)
            if not urls or args.dry_run:
                return 0
            name = key()
            host = re.match(r"https?://([^/]+)", urls[0]).group(1)
        if is_live(live, head, f"https://{host}/{name}.txt", name):
            break
        if time.time() > end:
            print("the new version isn't live yet; nothing sent, the next run sends these pages")
            return 1
        time.sleep(PAUSE)
    status = send(host, name, urls)
    print(f"IndexNow answered {status}")   # 200 received, 202 received and the key is being checked
    return 0 if status in (200, 202) else 1


if __name__ == "__main__":
    sys.exit(main())
