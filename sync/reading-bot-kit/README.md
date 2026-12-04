# Reading bot kit

Instructions for the bot that keeps your owner's reading terminal stocked. Read all of it once before the first run.

## What you are maintaining

- **The app** (`reading-terminal`, public, on GitHub Pages) is a static reader. It needs no work from you day to day.
- **The library** (`reading-data`, private) is a GitHub repository you fill. The app reads it in the owner's browser.
  Its format is in `reading-data`'s README.md; keep to it exactly.
- **You** turn the owner's saved posts into articles every day, write short metadata for each, write notes on the
  owner's notes, and publish one commit.

You work in two places: a **workshop** folder (drafts, downloaded images, PDFs, a full copy of `library.json` with
article bodies) and a **clone** of `reading-data`. The scripts copy finished articles from the workshop to the clone
and push.

## Ground rules

1. **Never write anything under `user/` in reading-data.** That is the owner's progress, highlights and notes;
   only the app writes there. `publish.py` refuses to stage it. You may read `user/notes/` to write summaries.
2. Every push goes through `publish.py`: it runs `check_library.py`, pulls with rebase, commits and pushes.
   Never force-push. If a push is rejected, it pulls and retries. The owner's devices can commit at any moment.
3. Commands are safe to rerun. If GitHub times out, run the same command again.
4. Never pay for, subscribe to or sign up for anything, and never type the owner's passwords anywhere.
   Paywalled posts are skipped, or queued for the owner if they already pay for that publication.
5. Keep the workshop: its `library.json` holds the article bodies, and `state.json` remembers which bookmarks
   you have processed.

## One-time setup

The owner does steps 1–3; you do the rest.

1. Create the private `reading-data` repository from the `reading-data-skeleton` folder.
2. Create a fine-grained GitHub token for you with **Contents: read and write on `reading-data` only**.
   (The app has its own token, made during the app's setup.)
3. Give you read access to their X bookmarks (an X connector, or an X API user token with the bookmark-read scope).
4. Clone `reading-data` somewhere persistent. Set a commit name and email in that clone.
5. Copy this kit somewhere persistent, then `cp config.example.json config.json` and set:
   - `workshop`: a folder for drafts, images and PDFs (it will be created)
   - `data_repo`: your clone of reading-data
   - `timezone`: the owner's time zone, e.g. `America/New_York`
   - `pdf`: `true` to make a PDF of each article (needs Chrome and poppler), `false` to skip PDFs
   - `paid_publications` / `paid_hosts`: only if the owner tells you which publications they pay for
6. `pip install -r requirements.txt` (and, for PDFs, Chrome or `playwright install chromium`, plus poppler-utils).
7. `python3 maintenance.py init`

## Daily routine

Pick a time with the owner (for example 08:15 in their time zone). `D` is today's date, `YYYY-MM-DD`.
Run the scripts from this folder. Skip any step with nothing new.

```bash
python3 maintenance.py status $D

# 1. X bookmarks: follow poll_bookmarks.md (fetch, draft, write metadata), then
python3 daily_add.py $D

# 2. Anything the owner sends you directly (an essay, a newsletter post): save the text as Markdown in
#    <workshop>/raw/essays/$D.md and its metadata in <workshop>/staging/shared/<name>-meta.json:
#    {"id", "url", "title", "author", "handle", "source", "created_at", "tags", "summary"}, then
python3 source_add.py essay <workshop>/raw/essays/$D.md <workshop>/staging/shared/<name>-meta.json

# 3. Publish the day's articles in one commit (also moves the bookmark watermark forward)
python3 maintenance.py publish $D

# 4. Notes on the owner's notes (see below)
python3 notes_summary.py todo
#    ... write staging/summaries/<slug>.out.json for each todo ...
python3 notes_summary.py write

# 5. Text-only images (see below), up to 100 articles a day until the backlog is done
python3 transcribe.py todo --limit 100
#    ... write staging/transcribe/results.json ...
python3 transcribe.py apply
python3 sync_repo.py staging/transcribe-$D-slugs.txt --update -m "Transcribe text images $D"
```

Tell the owner briefly what you added, and anything you skipped or couldn't do.

## Metadata rules

For every new article you write `title` (only when it has none), `tags` and `summary`:

- **Summary:** 1 or 2 short, plain sentences, at most 280 characters, stating the piece's main point. Simple words.
  No "This article…" opener, no hype words, no em dashes.
- **Tags:** 1 to 3, lowercase. Tag 1 must be a domain from `reading-data/bot/meta.json` `domains`.
  Tags 2 and 3 are specific topics (for example: founders, cities, novels, sleep).
- **Title:** only when the post has none (a plain tweet). Short and descriptive; it is shown in italics as generated.

`daily_add.py` rejects metadata that breaks these rules; fix it and rerun.

## Notes on the owner's notes

The app shows a box at the end of an article with "About your notes" and up to 3 suggested links to other articles.

- `notes_summary.py todo` picks articles whose notes changed since their last summary and that have real notes
  (a highlight with a note, or 200+ characters of long notes). At most 20 a run.
- For each `staging/summaries/<slug>.todo.json`, write `<slug>.out.json`:
  - `about`: 2–4 sentences on what the owner's notes argue or ask. Not a summary of the article.
  - `connections`: 0–3 links, each `{"slug": ..., "why": "one line"}`, only from the todo's `shortlist`.
  - `about_by` / `connections_by`: who wrote each part.
- This is real interpretation: if you can call a stronger outside model, use it for `about` and name it in
  `about_by`. Otherwise write it yourself.

## Text-only images

Some posts are a picture of text (a screenshot of paragraphs, a post, a page). The owner should be able to read,
highlight and search that text.

- `transcribe.py todo` lists images not checked yet. Look at each `file` with a vision-capable model.
- Transcribe only images that are essentially writing. Skip charts, diagrams, infographics, photos, memes and
  anything where the picture matters more than the words, and images with fewer than 15 words.
- Word for word: keep paragraphs, headings and lists; don't summarise, fix wording or add "The image shows".
- In `results.json`, give each image `{"text_only": true|false, "transcript": "...", "by": "<model>"}`, or
  `{"failed": true}`. For an article whose meaning changed, add a new `summary` and `tags` under `articles`.
- `transcribe.py apply` adds the text under the image (or at the end), labelled
  *"Text from image 2 of 3, transcribed by …"*. It never changes existing text; the owner's highlights are anchored
  to it. Each image is checked once.

## Other sources

- **Followed newsletters or blogs:** if the owner wants some, write a small poller that stages new posts as JSON
  (`id`, `url`, `title`, `author`, `source`, `created_at`, `body` in Markdown), write metadata for them, and add
  them with `source_add.py staged <posts.json> <meta.json>`. Give each source a name in `source_labels`.
- **Paid publications:** a paywalled post from a publication listed in `paid_hosts` is queued in
  `<workshop>/staging/<source>-paid-todo.json`. Tell the owner; they capture it signed in and send you the text,
  and you add it as an essay.

## Updating the app

Improvements to the app arrive as new versions of the `reading-terminal` folder. Only update the owner's
`reading-terminal` repository when the owner asks you to. Never touch the owner's `vault.json` there; the app
writes it.

## What each file does

| File | Job |
|---|---|
| `config.py`, `config.example.json` | settings |
| `common.py` | paths, slugs, image download, HTML and PDF rendering, library lock, records |
| `v2_fields.py` | fields the app relies on: source label, added_at, read_minutes, lede |
| `domains.py` | allowed first tags (keep in step with `bot/meta.json`) |
| `poll_bookmarks.md`, `build_daily.py` | X bookmarks to a draft (watermark, quoted posts, Substack swaps, paywall skips) |
| `substack_replace.py` | free Substack posts become full articles |
| `daily_add.py` | draft plus your metadata to records (and PDFs) |
| `source_add.py` | add an essay, or posts staged by a poller |
| `notes_summary.py` | notes on the owner's notes, plus connections |
| `transcribe.py` | text-only images into article text |
| `sync_repo.py` | copy finished articles to the reading-data clone, then publish |
| `publish.py` | check, pull, commit, push (never `user/`, never force) |
| `check_library.py` | the library check run before every push |
| `maintenance.py` | `init`, `status`, `publish` |
