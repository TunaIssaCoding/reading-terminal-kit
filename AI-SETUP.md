# Reading Terminal: setup guide for AI assistants

You are helping someone fill their Reading Terminal, a quiet web app for reading what they save, with highlights and
notes. They may have no GitHub account, no server and no technical background. Do as much as you can in one go,
and ask them as little as possible.

**Your job:** make a *library file* (JSON) from the things they read, and hand it to them. They drop it into the app.
Nothing is uploaded anywhere: the app keeps their library in their own browser.

The app: **https://tunaissacoding.github.io/reading-terminal-kit/**

## 1. Ask once, then work

Ask one short question, then do everything else yourself:

> Which of these should I add? (1) Substack publications you read: names or links. (2) Links you've saved: paste
> them. (3) Your X bookmarks: paste the links, unless I can read your X account. (4) Anything else: papers, PDFs, notes.

Use sensible defaults instead of asking more:
- the latest 10 free posts from each Substack publication;
- every link they paste;
- their 50 most recent X bookmarks.

If they already gave you sources, skip the question.

## 2. Make the library file

### If you can run Python (ChatGPT, Claude, Gemini, or any assistant with code execution)

Download the maker. It's standard Python 3.9+ with no installs:
https://raw.githubusercontent.com/TunaIssaCoding/reading-terminal-kit/main/tools/make_library.py

```bash
python3 make_library.py add https://example.substack.com --limit 10       # a Substack publication's latest free posts
python3 make_library.py add https://example.substack.com/p/some-post      # one Substack post
python3 make_library.py add https://x.com/someone/status/1234567890       # an X post
python3 make_library.py add https://any-site.com/an-article               # any web page
python3 make_library.py add-file notes.md --title "Title" --url https://… # text you already have
python3 make_library.py list                                              # what still needs metadata
python3 make_library.py meta 1 --summary "…" --tags "culture, cities, history"
python3 make_library.py finish                                            # writes reading-library-YYYY-MM-DD.json
```

- `add` keeps headings, block quotes, lists, links, images and footnotes.
- For each article, read its text and write the metadata with `meta`. The rules are in section 3.
- If your sandbox can't reach the web, fetch the pages with your browsing tool. Save each page's HTML or text to a file, then use `add-file`.

### If you can't run code

Write the JSON yourself in this format, and give it to the person as a file named `reading-library.json`:

```json
{
  "format": "reading-terminal-library",
  "version": 1,
  "library": [
    {
      "id": "https://example.com/essay",
      "url": "https://example.com/essay",
      "title": "The Essay's Title",
      "author": "Author Name",
      "created_at": "2026-11-20T00:00:00Z",
      "source": "web",
      "source_label": "Example Magazine",
      "source_type": "article",
      "summary": "One or two plain sentences on the main point.",
      "tags": ["culture", "cities"],
      "body_markdown": "## A heading\n\nThe full text, word for word, in Markdown.[^1]\n\n[^1]: A footnote."
    }
  ]
}
```

Required for each article: `id` (use the address), `title` and `body_markdown`. Everything else is optional but
makes the library nicer.

## 3. Rules

**The text**
- `body_markdown` is the full article, word for word. Never summarise, shorten or reword it.
- Keep the structure: `## Headings`, `> quotes`, lists, `[links](https://…)` and `![images](https://…)` with full addresses.
- Footnotes: `[^1]` in the text, and `[^1]: the note` at the end.
- Leave out site clutter: menus, subscribe boxes, share buttons, comments, "related articles".
- Paywalled posts: add only text the person can actually read. If they paste it, use `add-file`.

**The metadata**
- `summary`: 1 or 2 plain sentences, at most 280 characters, on the piece's main point. No "This article…".
- `tags`: 1 to 3, lowercase. The first is one of these domains: psychology, culture, startups & business, tech & ai,
  politics & history, writing & literature, crypto, living well, philosophy & religion, investing,
  health & fitness, education, design & cities, economics, science. The others are specific topics.
- `title`: the piece's own title. Only when there is none (a plain X post), write a short one and set `"title_is_generated": true`.

**Where articles go.** The app has three collections:
- Library: everything by default.
- Papers: set `"source_type": "paper"`.
- Books & textbooks: set `"source_type": "book"` or `"textbook"`.

## 4. Sources

- **Substack:** a publication's address (`https://name.substack.com`, or its custom domain) gives its latest free posts. The person can find their subscriptions on substack.com under their profile → Subscriptions.
- **X bookmarks:** `make_library.py add` reads public posts through X's public embed.
  - If your platform can read their X account (an X connector, or an X API token with the bookmark.read scope), fetch their bookmarks yourself.
  - Otherwise, ask them to open x.com/i/bookmarks and paste the links.
  - X Articles (long posts) may come through only partly. Say so if one looks short.
- **Links they come across:** any address works.
- **Papers and PDFs:** extract the text if you can, then use `add-file paper.txt --title "…" --url https://… --type paper`.

## 5. Hand it over

Give them the file, and say exactly this (adjust the number):

> Your library file is ready: 23 articles. Open https://tunaissacoding.github.io/reading-terminal-kit/,
> click "Start my library" the first time, then drop this file onto the page (or use "Choose a library file").
> Tip: install it as an app. On a computer, use your browser's Install button; on an iPhone, use Share → Add to Home Screen.

## 6. Keep it fresh

- **Adding more is always safe:** articles are matched by `id` and updated, never duplicated.
- **If you can run scheduled tasks** (a daily or weekly job), make a new file each time with only the new posts and bookmarks, and tell the person to drop it in. Keep a note of which ids you've already added.
- **Otherwise,** the person can come back and say "add my new posts and these links".

## 7. Privacy

- Their library lives only in their browser. Don't upload it anywhere or share it.
- Remind them once to use **Settings → Export backup** now and then. That file restores everything, highlights and notes included, on any device.

*Want sync between phone and computer? That needs a free GitHub account; see `sync/README.md` in this repository.*
