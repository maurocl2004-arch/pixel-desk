<div align="center">

<img src="docs/icon.png" width="112" alt="">

# Pixel Desk

**A small Mac app for people who make apps, and then have to post about them.**

See your next video, how Instagram, TikTok and YouTube are doing, how many stars your projects have, and which one has something new to show.

[Install](#install) · [What you see](#what-you-see) · [Use it for your channel](#use-it-for-your-channel) · [How it works](#how-it-works) · [Donate](#buy-pip-a-coffee)

</div>

![A window with a menu on the left. Somebody in pixel art sits at a desk next to the next video, with the videos after it and the numbers of three channels and three projects below](docs/desk.png)

## Install

You need a Mac with Apple's command line tools (`xcode-select --install`). Nothing else has to be installed.

```sh
git clone https://github.com/maurocl2004-arch/pixel-desk.git
cd pixel-desk
./start
```

That builds an app in `~/Applications` and opens it with an example: a made-up channel with made-up numbers. The example never connects
to anything and cannot post. It was made and tested on macOS 26.

## What you see

Five pages, in a menu on the left.

**Overview.** The next video and the ones after it, the videos you posted with their views on each channel, the numbers of your channels and projects, and what is new. That is the picture at the top.

**Channels.** Views, watch time, likes and comments, with a bar for every video. Hold the mouse on a bar to see which one it is.

![Three channels next to each other, each with its views and a small bar chart](docs/channels.png)

**GitHub.** The stars, visitors and downloads of your public projects, and where the visitors come from. GitHub forgets visitors and downloads
after two weeks. The app remembers them, so you also see the totals.

![Three projects next to each other, each with its stars, visitors and downloads and a small bar chart](docs/github.png)

**Videos.** Everything you made, week by week: posted, planned, on hold or forgotten. Click one to watch it and to read its caption.

![The videos of this week and next week, with their day, their title and whether they are planned](docs/videos.png)

**Projects.** What changed in each project since its last video, read from git. "Copy request" copies a line such as "Make an update video
for Plant Pal", to paste in Claude Code or to give to whoever makes your videos. The app does not make videos itself.

![Three projects with their latest changes and a button to copy a request](docs/projects.png)

## Use it for your channel

1. **Make a folder** for the channel that looks like [`example`](example):

   ```
   my-channel/
     desk.json
     profile.png
     videos/
       posting schedule.txt
       plant-pal/1-hello.mp4
   ```

2. **Fill in `desk.json`:**

   | | |
   | --- | --- |
   | `name` | The name of your app |
   | `picture` | A square picture, which also becomes the icon. The desk in the example runs on over the page, so that one with other colours looks best |
   | `videos` | The folder with the videos, with one folder in it per project |
   | `timezone` | Of the times in your schedule, such as `Europe/Brussels` |
   | `projects` | Start with `[]`, and connect them in the app. With a `link`, "Link in bio." in a caption becomes that text on TikTok and YouTube |

   Leave out `demo`: that is what makes the example an example.

3. **Write the schedule** like [the one in the example](example/videos/posting%20schedule.txt): a line of at least 20 dashes, the day and the time, the
   file, an empty line and the caption. A note below the file that starts with `HOLD` keeps a video back.

4. **Connect Buffer.** Make a free account on [buffer.com](https://buffer.com) with your channels, and create a key in Settings > API. This
   asks for the key and puts it in the Keychain of your Mac:

   ```sh
   security add-generic-password -a buffer -s buffer-api -w
   ```

5. **Connect GitHub,** if your projects are there. Install its command (`brew install gh`) and log in with `gh auth login`. Without it, the app
   leaves that part out. Open the app at least every two weeks, otherwise there are days missing in the totals.

6. **Open it:** `./start ~/my-channel`. Run that again after a `git pull`, or when the folder moved.

### Planning the posts

The app only looks. Planning is a separate script, which you run in the folder of your channel:

```sh
cd ~/my-channel
~/pixel-desk/post.py            # shows what it would plan, and sends nothing
~/pixel-desk/post.py --send     # plans it in Buffer
~/pixel-desk/post.py --numbers  # shows how every video did
~/pixel-desk/post.py --test     # checks your schedule
```

- `--send` plans every video on **all** the Instagram, TikTok and YouTube channels in that Buffer account.
- Buffer's free plan holds 10 planned posts per channel, so run it again now and then to fill up.
- A video that is already in Buffer does not move when you change the schedule. Delete it in Buffer first.
- Videos get the "made with AI" label. Put the note `No AI label` below the file for one without AI.

## How it works

`App.swift` is the window. It starts `app.py`, which reads your folder and asks Buffer and GitHub for the numbers, and shows `app.html`. There are no
packages to install. The page is only reachable from your own Mac, and everything stops when you close the window.

What it reads and sends:

- Your channel folder, and the git history of the projects you connected.
- To suggest projects, the names of the folders in `~/projects`, and the folders where you used Claude Code (from the first lines of the
  sessions in `~/.claude/projects`). That stays on your Mac.
- It connects to Buffer, and to GitHub when the `gh` command is on your Mac. There it uses your login, and only reads the numbers of your
  public projects. It connects to nothing else.
- The app changes two files, both in your channel folder: `desk.json`, and `github.json` with the visitors and downloads of every day.

Buffer does not give the number of followers, so that is not in it. A download is a `git clone`, which robots do too. Stars and visitors say
more about real people.

Found a security problem? Please [report it privately](https://github.com/maurocl2004-arch/pixel-desk/security/advisories/new).

## Buy Pip a coffee

Pixel Desk is free and stays free. If it saves you time or makes you smile, you can buy Pip a coffee. It goes straight to my bank account,
and you choose the amount.

<!-- donate -->

<img src="docs/donate.png" width="600" alt="A QR code for your banking app. The name and the account number are below.">

Are you reading this on your phone? Then copy the account number of mauro claessens:

```text
BE27 0018 7658 8773
```

Want a thank you? Put your GitHub name in the message of your payment, and I'll add you to the list of coffee heroes on this page.

<!-- /donate -->

## Also by me

[Pixel Theater](https://github.com/maurocl2004-arch/pixel-theater), a tiny pixel-art office for every Claude Code session on your Mac.

The code is [MIT](LICENSE). The font is [Bricolage Grotesque](https://github.com/ateliertriay/bricolage), under the [Open Font License](OFL.txt).
