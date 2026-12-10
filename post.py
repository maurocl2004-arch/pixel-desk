#!/usr/bin/env python3
"""Plans the videos of "posting schedule.txt" on Instagram, TikTok and YouTube, with a free Buffer account.
Run it in the folder of your channel, where desk.json is.

post.py            shows what it would plan, and sends nothing
post.py --send     plans it. Buffer's free plan holds 10 posts per channel, so run it again to fill up
post.py --numbers  shows how every video did, and saves it in numbers.csv
post.py --test     checks the schedule and this script

In the schedule, a note that starts with HOLD keeps a video back, and "No AI label" leaves the label off.
"""
import base64, csv, json, re, subprocess, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

FOLDER = Path.cwd()
DESK = json.loads((FOLDER / "desk.json").read_text()) if (FOLDER / "desk.json").is_file() else sys.exit(f"There is no desk.json in {FOLDER}. Run this in the folder of your channel.")
VIDEOS, ZONE = FOLDER / DESK["videos"], ZoneInfo(DESK["timezone"])
SERVICES = ["instagram", "tiktok", "youtube"]
WAITING = 10  # the most posts a free channel can have in line


def read_schedule(text):
    posts, links = [], {p["videos"]: p.get("link") for p in DESK["projects"]}
    for block in re.split(r"^-{20,}$\n?", text, flags=re.M)[1:]:
        head, _, caption = block.partition("\n\n")
        when, *notes = [line.strip() for line in head.split("\n")]
        if not re.match(r"\w+ \d+ \w+, \d+:\d+$", when):
            continue  # not a video, but something else you keep in there
        file = VIDEOS / notes.pop(0)
        posts.append({"at": moment(when), "file": file, "caption": caption.strip(), "notes": notes, "link": links.get(file.parent.name),
                      "hold": any(n.startswith("HOLD") for n in notes), "label": "No AI label" not in " ".join(notes)})
    return posts


def moment(when):
    """The schedule has no years, but a date only falls on the same weekday once in a while."""
    for year in range(2026, 2032):  # shortcut: good until the end of 2031, after that these years have to move
        try:
            at = datetime.strptime(f"{when} {year}", "%A %d %B, %H:%M %Y")
        except ValueError:
            continue
        if at.strftime("%A") == when.split()[0]:
            return at.replace(tzinfo=ZONE)
    raise SystemExit(f"No such day: {when}")


def text_for(service, post):
    # A new TikTok account cannot have a link in its bio, and a YouTube channel has no bio.
    return post["caption"] if service == "instagram" else post["caption"].replace("Link in bio.", post["link"] or "").strip()


def details(service, post):
    label = {"isAiGenerated": post["label"]}
    if service == "instagram":
        return {"instagram": {"type": "reel", "shouldShareToFeed": True, **label}}
    if service == "tiktok":
        return {"tiktok": label}
    return {"youtube": {"title": post["caption"].split("\n")[0], "type": "short", "categoryId": "28", **label}}


# Buffer

def key():
    if DESK.get("demo"):
        sys.exit("This is the example. It never posts, so its videos cannot land on your channels.")
    found = subprocess.run(["security", "find-generic-password", "-s", "buffer-api", "-w"], capture_output=True, text=True)
    return found.stdout.strip() or sys.exit("There is no Buffer key in the Keychain yet.")


def request(url, data, headers):
    ask = urllib.request.Request(url, data, {"Authorization": "Bearer " + key(), "User-Agent": "post.py", **headers})
    try:
        with urllib.request.urlopen(ask, timeout=300) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        sys.exit(f"Buffer answered {error.code}: {error.read().decode(errors='replace')[:300]}")
    except urllib.error.URLError:
        sys.exit("This Mac could not reach Buffer. Is the internet working? Try again in a minute.")


def buffer(query, **variables):
    answer = request("https://api.buffer.com", json.dumps({"query": query, "variables": variables}).encode(), {"Content-Type": "application/json"})
    return answer["data"] if not answer.get("errors") else sys.exit(f"Buffer: {answer['errors'][0]['message']}")


def upload(file, organization):
    # shortcut: one request, so at most 100 MB a video. Bigger ones need a tus client.
    data, coded = file.read_bytes(), lambda s: base64.b64encode(s.encode()).decode()
    return request("https://uploads.buffer.com/uploads", data, {
        "Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": str(len(data)),
        "Upload-Metadata": f"filename {coded(file.name)},organizationId {coded(organization)}"})["id"]


def account():
    organization = buffer("{ account { organizations { id } } }")["account"]["organizations"][0]["id"]
    found = buffer("query($id: OrganizationId!) { channels(input: {organizationId: $id}) { id name service type externalLink isDisconnected isLocked isQueuePaused } }", id=organization)["channels"]
    channels = {}
    for channel in found:
        service = channel["service"]
        if service not in SERVICES:
            continue
        if service in channels:
            sys.exit(f"There are two {service} accounts in Buffer. Remove one, so nothing lands on the wrong account.")
        if service == "instagram" and channel["type"] == "profile":
            sys.exit("Instagram is still a personal account. Switch it to a professional one and connect it again.")
        if channel["isDisconnected"] or channel["isLocked"] or channel["isQueuePaused"]:
            sys.exit(f"{service} is disconnected, locked or paused in Buffer.")
        channels[service] = channel
    return organization, channels


def posts_in_buffer(organization, channels):
    posts, after = [], None
    while True:
        page = buffer("""query($id: OrganizationId!, $channels: [ChannelId!], $after: String) {
            posts(first: 50, after: $after, input: {organizationId: $id, filter: {channelIds: $channels, status: [scheduled, sending, sent, error]}}) {
              pageInfo { hasNextPage endCursor } edges { node { id text dueAt status channelId externalLink error { message } metrics { type value } } } } }""",
            id=organization, channels=[c["id"] for c in channels.values()], after=after)["posts"]
        posts += [edge["node"] for edge in page["edges"]]
        if not page["pageInfo"]["hasNextPage"]:
            return posts
        after = page["pageInfo"]["endCursor"]


def same(post, service, known):
    """Planned before, also when its caption or its time was changed since. Not when both were."""
    return " ".join(known["text"].split()) == " ".join(text_for(service, post).split()) \
        or bool(known["dueAt"]) and abs(datetime.fromisoformat(known["dueAt"].replace("Z", "+00:00")) - post["at"]) < timedelta(minutes=1)


def plan(schedule, channels, known, now):
    """What still has to be planned, in order, as long as there is room."""
    todo = []
    for service, channel in channels.items():
        there = [p for p in known if p["channelId"] == channel["id"]]
        room = WAITING - sum(p["status"] in ("scheduled", "sending") for p in there)
        new = [p for p in schedule if not p["hold"] and p["at"] > now + timedelta(minutes=10) and not any(same(p, service, k) for k in there)]
        todo += [(p, service) for p in new[:max(0, room)]]
    return sorted(todo, key=lambda one: one[0]["at"])


def fill(send):
    schedule, now = read_schedule((VIDEOS / "posting schedule.txt").read_text()), datetime.now(timezone.utc)
    check(schedule)
    organization, channels = account()
    print("Accounts:", ", ".join(f"{s}: {c['name']}" for s, c in channels.items()) or "none")
    known, assets = posts_in_buffer(organization, channels), {}
    for post in known:
        if post["status"] == "error":
            print("FAILED, look in Buffer:", post["dueAt"], post["text"].split("\n")[0])
    for post in schedule:
        if post["hold"] and post["at"] > now:
            print(f"{post['at']:%a %d %b %H:%M}  on hold    {post['file'].name}")
    for post, service in plan(schedule, channels, known, now):
        if send:
            if post["file"] not in assets:
                assets[post["file"]] = upload(post["file"], organization)
            answer = buffer("mutation($input: CreatePostInput!) { createPost(input: $input) { __typename ... on MutationError { message } } }", input={
                "channelId": channels[service]["id"], "text": text_for(service, post), "schedulingType": "automatic", "mode": "customScheduled",
                "dueAt": post["at"].astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "assets": [{"video": {"id": assets[post["file"]]}}], "metadata": details(service, post)})["createPost"]
            if answer["__typename"] != "PostActionSuccess":
                sys.exit(f"{service} refused {post['file'].name}: {answer.get('message')}")
        print(f"{post['at']:%a %d %b %H:%M}  {service:9}  {post['file'].name}{'' if send else '  (not sent)'}")


def numbers():
    organization, channels = account()
    service = {c["id"]: s for s, c in channels.items()}
    sent = [p for p in posts_in_buffer(organization, channels) if p["status"] == "sent"]
    rows = [{"date": p["dueAt"][:10], "where": service[p["channelId"]], "video": p["text"].split("\n")[0], **{m["type"]: m["value"] for m in p["metrics"] or []}} for p in sent]
    rows.sort(key=lambda row: -row.get("views", 0))
    columns = list(dict.fromkeys(column for row in rows for column in row))
    with open(FOLDER / "numbers.csv", "w", newline="") as file:
        table = csv.DictWriter(file, columns)
        table.writeheader()
        table.writerows(rows)
    if not rows:
        print("Nothing is posted yet, so there are no numbers.")
    for row in rows:
        print(f"{row.get('views', 0):8.0f} views  {row.get('averageTimeWatched', 0):5.1f} s watched  {row['where']:9}  {row['date']}  {row['video'][:60]}")


# Checks

def check(schedule):
    for post in schedule:
        name, title = post["file"].name, post["caption"].split("\n")[0]
        assert post["file"].is_file() and post["file"].stat().st_size < 100e6, f"{name} is missing or too big"
        assert 0 < len(title) <= 100 and not re.search("[<>]", post["caption"]), f"YouTube refuses the caption of {name}"
        assert len(post["caption"]) < 2000 and len(re.findall(r"#\w", post["caption"])) <= 5, f"the caption of {name} is too long"
    assert len({p["at"] for p in schedule}) == len({p["file"] for p in schedule}) == len(schedule), "a time or a video is used twice"


def test():
    text = (VIDEOS / "posting schedule.txt").read_text()
    schedule = read_schedule(text)
    check(schedule)
    assert [p["at"] for p in schedule] == sorted(p["at"] for p in schedule)
    assert len(schedule) == len(re.findall(r"^[^\n]+\.mp4$", text, re.M)), "a video was skipped, because its day or time is not written like the others"
    assert {p["file"] for p in schedule} == set(VIDEOS.glob("*/*.mp4")), "a video in the folders is not in the schedule"
    assert all("Link in bio." not in text_for(s, p) for p in schedule for s in ("tiktok", "youtube"))
    if DESK.get("demo"):
        try:
            key()
        except SystemExit:
            pass
        else:
            raise AssertionError("the example can post")
    start = moment("Wednesday 9 December, 18:00")
    assert (start.year, start.hour, start.tzinfo) == (2026, 18, ZONE) and moment("Sunday 17 January, 21:00").year == 2027
    # Fill up again and again, while the days go by: everything is planned once, never more than 10 in line.
    videos = [{"at": start + timedelta(days=i), "file": Path(f"{i}.mp4"), "caption": f"Video {i}\n\nLink in bio.", "link": "example.com", "hold": i == 3, "label": True} for i in range(25)]
    channels, known = {s: {"id": s} for s in SERVICES}, []
    for day in range(-1, 25):
        now = start + timedelta(days=day, hours=1)
        for p in known:
            p["status"] = "sent" if datetime.fromisoformat(p["dueAt"]) < now else "scheduled"
        for p, s in plan(videos, channels, known, now):
            known.append({"channelId": s, "text": text_for(s, p), "dueAt": p["at"].astimezone(timezone.utc).isoformat(), "status": "scheduled"})
        assert all(sum(p["channelId"] == s and p["status"] == "scheduled" for p in known) <= WAITING for s in SERVICES)
        assert plan(videos, channels, known, now) == []
    assert len(known) == 24 * 3 and not any(p["text"].startswith("Video 3\n") for p in known)
    moved = {**videos[5], "at": videos[5]["at"] + timedelta(days=99)}
    assert same(moved, "tiktok", known[[p["text"] for p in known].index(text_for("tiktok", moved))]), "a moved video is not posted twice"
    print(f"All good: {len(schedule)} videos, {sum(p['hold'] for p in schedule)} on hold.")


if __name__ == "__main__":
    todo = {(): lambda: fill(False), ("--send",): lambda: fill(True), ("--numbers",): numbers, ("--test",): test}.get(tuple(sys.argv[1:]))
    todo() if todo else sys.exit(__doc__)
