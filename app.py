#!/usr/bin/env python3
"""What the dashboard shows: the next video, all the videos, the numbers of the channels and of GitHub, and the projects.

Run it in the folder of your channel, where desk.json is.

app.py         says on which address it is. The app starts this, see App.swift
app.py --test  checks this script, with the folder of the example
"""
import json, os, re, shutil, subprocess, sys, tempfile, threading, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import islice
from pathlib import Path
from urllib.parse import quote, unquote

sys.dont_write_bytecode = True
import post

HERE, HOME = Path(__file__).resolve().parent, Path.home()
DESK, SAVED, saving = post.FOLDER / "desk.json", post.FOLDER / "github.json", threading.Lock()
GH = shutil.which("gh", path=os.environ.get("PATH", "") + ":/opt/homebrew/bin:/usr/local/bin")  # an app in the Dock does not know where Homebrew is
PAGES = {"/": (HERE / "app.html", "text/html; charset=utf-8"), "/profile.png": (post.FOLDER / post.DESK["picture"], "image/png"), "/bricolage.woff2": (HERE / "bricolage.woff2", "font/woff2")}


def schedule():
    return post.read_schedule((post.VIDEOS / "posting schedule.txt").read_text())


def short(file):
    return f"{file.parent.name}/{file.name}"


# Projects

def connected():
    return json.loads(DESK.read_text())["projects"]


def there(project):
    return Path(project["path"]).expanduser().is_dir()


def news(project):
    """The commits since the last video of a project. None when it has no git."""
    made = [file.stat().st_mtime for file in (post.VIDEOS / project["videos"]).glob("*.mp4")]
    since = [f"--since=@{int(max(made))}"] if made else []
    log = subprocess.run(["git", "-C", str(Path(project["path"]).expanduser()), "log", "--no-merges", "-50", "--format=%s", *since], capture_output=True, text=True)
    return None if log.returncode else log.stdout.splitlines()


def found():
    """Folders that could be a project: everything in ~/projects, and where Claude Code was used."""
    folders = {f for f in (HOME / "projects").glob("*") if f.is_dir()}
    for chat in (HOME / ".claude/projects").glob("*/*.jsonl"):
        with chat.open(errors="ignore") as lines:
            folders |= {Path(json.loads(f'"{m[1]}"')) for m in (re.search(r'"cwd":"([^"]+)"', line) for line in islice(lines, 20)) if m}
    known = [Path(p["path"]).expanduser() for p in connected()] + [post.FOLDER]
    return sorted(str(f).replace(str(HOME), "~", 1) for f in folders if HOME in f.parents and f.is_dir()
                  and not re.search(r"/(\.|Library/)", str(f)) and not any(k == f or k in f.parents for k in known))


def connect(name, path):
    projects, name, folder = connected(), " ".join(name.split()), Path(path.strip().strip("'\"")).expanduser()
    if not re.fullmatch(r"\w[\w &+-]{0,39}", name):
        raise ValueError("Give the project a short name, with only letters, numbers and spaces.")
    if not folder.is_absolute() or not folder.is_dir():
        raise ValueError(f"There is no folder {path.strip() or 'without a name'} on this Mac.")
    path = str(folder.resolve()).replace(str(HOME), "~", 1)
    if any(path == p["path"] or name.lower() in (p["name"].lower(), p["videos"].lower()) for p in projects):
        raise ValueError("A project with this name or folder is already connected.")
    save(projects + [{"name": name, "path": path, "videos": name.lower()}])


def save(projects):
    DESK.write_text(json.dumps({**json.loads(DESK.read_text()), "projects": projects}, indent=2, ensure_ascii=False) + "\n")


# What the page asks for

def local():
    planned, projects = {p["file"]: p for p in schedule()}, connected()
    names = {p["videos"]: p["name"] for p in projects}
    videos = [{"file": short(f), "project": names.get(f.parent.name, f.parent.name), "at": p["at"].isoformat() if p else None, "caption": p.get("caption", ""),
               "notes": p.get("notes", []), "hold": p.get("hold", False), "there": f.is_file()}
              for f, p in [*planned.items(), *((f, {}) for f in sorted(set(post.VIDEOS.glob("*/*.mp4")) - set(planned)))]]
    return {"name": post.DESK["name"], "zone": post.DESK["timezone"], "videos": videos, "projects": [{**p, "there": there(p), "news": news(p)} for p in projects], "found": found()}


def online():
    videos, (organization, channels) = schedule(), post.account()
    service = {c["id"]: s for s, c in channels.items()}
    return {"channels": {s: {"name": c["name"], "link": c["externalLink"]} for s, c in channels.items()},
            "posts": [{"file": whose(p, service[p["channelId"]], videos), "where": service[p["channelId"]], "title": p["text"].split("\n")[0], "at": p["dueAt"], "status": p["status"],
                       "link": p["externalLink"], "error": (p["error"] or {}).get("message"), "numbers": {m["type"]: m["value"] for m in p["metrics"] or []}}
                      for p in post.posts_in_buffer(organization, channels)]}


def whose(known, service, videos):
    """The video of a post in Buffer. The caption decides, the time only when no caption fits."""
    fits = [v for v in videos if post.same(v, service, known)]
    fits.sort(key=lambda v: " ".join(post.text_for(service, v).split()) != " ".join(known["text"].split()))
    return short(fits[0]["file"]) if fits else None


def gh(path):
    """Asks GitHub with the login of the gh command."""
    try:
        answer = subprocess.run([GH, "api", path], capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        sys.exit("GitHub does not answer.")
    if answer.returncode:
        sys.exit(answer.stderr.strip() or "GitHub does not answer.")
    return json.loads(answer.stdout)


def github():
    if not GH:
        return None
    def ask(repo):
        return (repo, *(gh(f"repos/{repo['full_name']}/traffic/{what}") for what in ("views", "clones", "popular/referrers")))
    with ThreadPoolExecutor(6) as together:
        return remember(list(together.map(ask, gh("user/repos?visibility=public&affiliation=owner&per_page=100"))))


def remember(answers):
    """The public projects, most stars first. GitHub forgets a day after two weeks, so every day is also kept in SAVED, for the totals."""
    with saving:
        saved = json.loads(SAVED.read_text()) if SAVED.exists() else {}
        for repo, views, clones, _ in answers:
            days = saved.setdefault(repo["name"], {})
            for what, its in (("visitors", {d["timestamp"][:10]: d["uniques"] for d in views["views"]}), ("downloads", {d["timestamp"][:10]: d["count"] for d in clones["clones"]})):
                for date, n in its.items():
                    day = days.setdefault(date, {"visitors": 0, "downloads": 0})
                    day[what] = max(day[what], n)  # today still grows
        new = SAVED.with_name(f"{SAVED.name}.{os.getpid()}")
        new.write_text(json.dumps(saved, indent=1, sort_keys=True) + "\n")
        new.replace(SAVED)  # in one go, so it is never half a file

    def total(repo, what):
        return sum(day[what] for day in saved[repo["name"]].values())
    projects = [{"name": repo["name"].replace("-", " ").title(), "link": repo["html_url"], "stars": repo["stargazers_count"], "copies": repo["forks_count"], "questions": repo["open_issues_count"],
                 "visitors": views["uniques"], "allVisitors": total(repo, "visitors"), "downloads": clones["count"], "allDownloads": total(repo, "downloads"),
                 "days": [{"at": d["timestamp"], "downloads": d["count"]} for d in clones["clones"]], "from": [{"name": s["referrer"], "visitors": s["uniques"]} for s in sources]}
                for repo, views, clones, sources in answers]
    return {"since": min((date for days in saved.values() for date in days), default=None), "projects": sorted(projects, key=lambda p: (-p["stars"], -p["allVisitors"], p["name"]))}


class Desk(BaseHTTPRequestHandler):
    def do_GET(self):
        path = unquote(self.path.split("?")[0])
        if not self.from_this_mac():
            return self.answer(403, b"No", "text/plain")
        if path in PAGES:
            file, kind = PAGES[path]
            self.answer(200, file.read_bytes(), kind)
        elif path in ("/local", "/online", "/github"):
            self.json({"/local": local, "/online": online, "/github": github}[path])
        else:
            file = {f"/video/{short(f)}": f for f in post.VIDEOS.glob("*/*.mp4")}.get(path)
            self.video(file) if file else self.answer(404, b"Not found", "text/plain")

    def do_POST(self):
        # Another website cannot send JSON here without asking first, and this server never says yes.
        if not self.from_this_mac() or self.headers.get("Content-Type") != "application/json":
            return self.answer(403, b"No", "text/plain")
        asked = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10_000)))
        if self.path == "/connect":
            self.json(lambda: connect(str(asked["name"]), str(asked["path"])))
        elif self.path == "/disconnect":
            self.json(lambda: save([p for p in connected() if p["path"] != asked["path"]]))
        else:
            self.answer(404, b"Not found", "text/plain")

    def from_this_mac(self):
        """Also keeps out a website whose name points to this Mac."""
        return self.headers.get("Host") in [f"{name}:{self.server.server_port}" for name in ("localhost", "127.0.0.1")]

    def json(self, work):
        try:
            code, data = 200, work()
        except (SystemExit, Exception) as error:  # post.py stops with a readable message, which belongs on the page
            code, data = 500, {"error": str(error)}
        self.answer(code, json.dumps(data).encode(), "application/json")

    def answer(self, code, data, kind):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def video(self, file):
        """In parts, because a browser only jumps through a video that can be asked for in parts."""
        size, part = file.stat().st_size, re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        start, end = (int(part[1]), min(int(part[2] or size), size - 1)) if part else (0, size - 1)
        if start > end:
            return self.answer(416, b"", "text/plain")
        self.send_response(206 if part else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if part:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with file.open("rb") as data:
            data.seek(start)
            left = end - start + 1
            try:
                while left > 0 and (piece := data.read(min(left, 1 << 16))):
                    self.wfile.write(piece)
                    left -= len(piece)
            except OSError:
                pass  # the browser stopped listening, and asks again when it needs more

    def log_message(self, *_):
        pass


if post.DESK.get("demo"):  # the example: nothing from Buffer or GitHub, and nothing from this Mac
    from demo import found, github, news, online, schedule, there


def test():
    global DESK, SAVED
    DESK = Path(tempfile.mkdtemp()) / "desk.json"
    SAVED = DESK.with_name("github.json")
    DESK.write_text(json.dumps({**post.DESK, "projects": post.DESK["projects"][:1]}))
    server = ThreadingHTTPServer(("127.0.0.1", 0), Desk)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def ask(path, data=None, **headers):
        request = urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}", data and json.dumps(data).encode(), {k.replace("_", "-"): v for k, v in headers.items()})
        try:
            with urllib.request.urlopen(request) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    videos = json.loads(ask("/local")[1])["videos"]
    assert {v["file"] for v in videos} == {short(f) for f in post.VIDEOS.glob("*/*.mp4")} and all(v["there"] for v in videos)
    path = "/video/" + quote(videos[0]["file"])
    whole = (post.VIDEOS / videos[0]["file"]).read_bytes()
    assert ask(path) == (200, whole) and ask(path, Range="bytes=5-9") == (206, whole[5:10]) and ask(path, Range=f"bytes={len(whole)}-")[0] == 416
    assert ask("/video/../channel/post.py")[0] == ask("/video/%2e%2e/channel/post.py")[0] == ask("/post.py")[0] == 404
    assert ask("/local", Host="evil.example")[0] == 403
    json_type, folder = {"Content_Type": "application/json"}, tempfile.mkdtemp(dir=DESK.parent)
    assert ask("/connect", {"name": "Test", "path": folder})[0] == 403 and len(connected()) == 1
    assert ask("/connect", {"name": "Test", "path": folder}, **json_type)[0] == 200 and connected()[1]["videos"] == "test"
    for name, where in (("Test", "/"), ("Again", folder), ("../x", "/"), ("Gone", folder + "/no"), ("Empty", "")):
        assert ask("/connect", {"name": name, "path": where}, **json_type)[0] == 500, name
    assert ask("/disconnect", {"path": connected()[1]["path"]}, **json_type)[0] == 200 and len(connected()) == 1
    assert json.loads(DESK.read_text())["name"] == post.DESK["name"]
    # A video that took the place of another one is not mistaken for it.
    first, second = schedule()[:2]
    assert whose({"text": post.text_for("tiktok", second), "dueAt": first["at"].isoformat()}, "tiktok", [first, second]) == short(second["file"])
    assert whose({"text": "Something else", "dueAt": None}, "tiktok", [first, second]) is None
    # GitHub, with made-up answers: two weeks later it has forgotten the first day, and the second one has grown
    def answers(*days):
        part = [{"timestamp": f"2026-12-{day:02}T00:00:00Z", "count": n, "uniques": n} for day, n in days]
        every = {"count": sum(n for _, n in days), "uniques": max(n for _, n in days)}
        return [({"name": name, "html_url": "https://github.com/pip/" + name, "stargazers_count": stars, "forks_count": 1, "open_issues_count": 0}, {**every, "views": part}, {**every, "clones": part},
                 [{"referrer": "Google", "uniques": 2}]) for name, stars in (("tiny-app", 2), ("plant-pal", 7))]
    assert [p["allDownloads"] for p in remember(answers((1, 5), (2, 1)))["projects"]] == [6, 6]
    later = remember(answers((2, 4), (3, 10)))
    assert later["since"] == "2026-12-01" and [(p["name"], p["stars"], p["downloads"], p["allDownloads"], p["allVisitors"]) for p in later["projects"]] == [("Plant Pal", 7, 14, 19, 19), ("Tiny App", 2, 14, 19, 19)]
    assert remember(answers((2, 4), (3, 10))) == later and [f.name for f in SAVED.parent.glob("github*")] == ["github.json"]
    if post.DESK.get("demo"):
        assert len(json.loads(ask("/github")[1])["projects"]) == len(post.DESK["projects"])
    print(f"All good: {len(videos)} videos.")


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Desk)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"http://localhost:{server.server_port}/", flush=True)
    sys.stdin.read()  # ends when the app is gone, and this script with it


if __name__ == "__main__":
    test() if sys.argv[1:] == ["--test"] else main() if not sys.argv[1:] else sys.exit(__doc__)
