"""The example channel: made-up numbers, and nothing from Buffer, GitHub or this Mac. app.py uses this when desk.json says "demo"."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from random import Random

import post


def schedule():
    """The schedule, moved by whole weeks, so that it is always halfway."""
    posts = post.read_schedule((post.VIDEOS / "posting schedule.txt").read_text())
    away = timedelta(weeks=round((datetime.now(timezone.utc) - posts[len(posts) // 2]["at"]).days / 7))
    return [{**p, "at": p["at"] + away} for p in posts]


def online():
    now, posts = datetime.now(timezone.utc), []
    for number, video in enumerate(schedule()[:-2]):
        for where, usual in (("instagram", 180), ("tiktok", 420), ("youtube", 300)):
            luck, sent = Random(f"{video['file'].name} {where}"), video["at"] < now
            views = int(usual * (1 + number / 2) * luck.uniform(0.5, 1.8))
            posts.append({"file": f"{video['file'].parent.name}/{video['file'].name}", "where": where, "title": video["caption"].split("\n")[0], "at": video["at"].isoformat(),
                          "status": "sent" if sent else "scheduled", "link": None, "error": None, "numbers": {
                              "views": views, "likes": views // luck.randint(9, 20), "comments": views // luck.randint(60, 120), "shares": views // luck.randint(80, 200),
                              "averageTimeWatched": luck.uniform(6, 13)} if sent else {}})
    return {"channels": {where: {"name": "pip_makes_apps", "link": None} for where in post.SERVICES}, "posts": posts}


def github():
    today, projects = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0), []
    for name, stars, usual in (("Space Game", 214, 16), ("Plant Pal", 87, 9), ("Recipe Robot", 31, 4)):
        luck = Random(name)
        days = [{"at": (today - timedelta(days=13 - n)).isoformat(), "downloads": int(usual * (1 + n / 8) * luck.uniform(0.4, 1.6))} for n in range(14)]
        downloads = sum(d["downloads"] for d in days)
        projects.append({"name": name, "link": "pip/" + name.lower().replace(" ", "-"), "stars": stars, "copies": stars // 12, "questions": luck.randint(1, 6), "visitors": downloads * 2, "allVisitors": downloads * 9,
                         "downloads": downloads, "allDownloads": downloads * 4, "days": days,
                         "from": [{"name": "Google", "visitors": downloads // 2}, {"name": "instagram.com", "visitors": downloads // 3}, {"name": "youtube.com", "visitors": downloads // 5}]})
    return {"since": (today - timedelta(weeks=12)).date().isoformat(), "projects": projects}


def there(project):
    return True


def news(project):
    return project.get("news")


def found():
    known = {p["path"] for p in json.loads((post.FOLDER / "desk.json").read_text())["projects"]}
    folders = (str(f).replace(str(Path.home()), "~", 1) for f in sorted((post.FOLDER / "apps").iterdir()) if f.is_dir())
    return [f for f in folders if f not in known]
