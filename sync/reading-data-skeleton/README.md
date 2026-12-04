# reading-data (keep this repository private)

This repository holds your reading library. The reading terminal app reads it in your browser with your token;
your bot writes new articles into it every day. Nothing here is public.

Start it empty, exactly as this skeleton is, and let the bot fill it.

## Who writes what

| Path | Written by | Read by |
|---|---|---|
| `library.json` | bot | app (the library list) |
| `articles/<slug>.md` | bot | app (the reader) |
| `assets/images/<file>` | bot | app (article images) |
| `assets/pdf/<slug>.pdf` | bot, optional | app ("PDF" link) |
| `search-index.json` | bot | app (searching article text) |
| `bot/meta.json` | bot | bot and app |
| `bot/summaries/<slug>.md` | bot | app (the box at the end of an article) |
| `user/state.json`, `user/notes/<slug>.json` | **app only** | bot reads notes to write summaries |

**Bots never write anything under `user/`.** That is your reading progress, highlights and notes.

## `library.json`

A JSON array, one record per article, newest bookmarks first. Required fields (the bot's `check_library.py` enforces them):

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Stable unique id, e.g. the post id, or `source:slug` |
| `slug` | string | Unique, lowercase, `a-z0-9-`; names `articles/<slug>.md` |
| `title` | string | The piece's title, or a short generated one |
| `title_is_generated` | boolean | `true` when the bot wrote the title (shown in italics) |
| `url` | string | Where the piece lives |
| `created_at` | ISO 8601 | When it was published |
| `added_at` | ISO 8601 | When it entered the library |
| `source` | string | Intake channel key, e.g. `x-bookmarks` |
| `source_label` | string | Human name for the source, shown in the app |
| `source_type` | string | `tweet`, `thread`, `x_article`, `substack`, `essay`, ... |
| `words` | integer | Word count of the article body |
| `read_minutes` | integer ≥ 1 | `ceil(words / 230)` |
| `lede` | string | First ~300 characters of the body as plain text |
| `tags` | 1–3 strings | Tag 1 must be one of `bot/meta.json` `domains` |
| `summary` | string | 1–2 plain sentences, at most 280 characters |

Optional: `author`, `handle`, `link_url`, `publication`, `via_tweet`, `images` (list of `assets/images/...` paths),
`pdf_path` (`assets/pdf/<slug>.pdf`), `transcribed_images`, `transcribed_by`. The reference scripts also write
`status: "unread"`, `starred: false` and `status_changed_at`; leave those as written. Your reading progress lives in
`user/state.json`, not here.

## `articles/<slug>.md`

The article body in Markdown. Reference images by repository path, e.g. `![](assets/images/3f2a9c1d0b7e4a56.jpg)`.
No front matter.

## `search-index.json`

`{"<slug>": "<the article as lowercase plain text, at most 30,000 characters>", ...}`

## `bot/meta.json`

`{"updated_at": "<ISO time of the last publish>", "domains": [...]}`. `domains` is the list of allowed first tags.
Edit it to suit you; the bot reads it.

## `bot/summaries/<slug>.md`

Written only for articles you have annotated:

```markdown
---
generated_at: 2026-11-21T08:20:00Z
notes_updated_at: 2026-11-20T21:14:00Z
summary_by: <who wrote "About your notes">
connections_by: <who picked the links>
---
## About your notes
Two to four sentences on what your notes argue or ask. Not a summary of the article.

## Connections
- [[another-article-slug|Another Article Title]]: one line on why they connect.
```

The app shows each connection with a "Keep link" button; kept links are saved in your notes by the app.

## Files the app writes (for reference)

- `user/state.json`: `{"<record id>": {"progress": "new|reading|finished|let_go", "position": 0.4, "starred": true, "last_opened_at": "..."}}`
- `user/notes/<slug>.json`: `{"long_notes": "...", "highlights": [{"id", "quote", "prefix", "suffix", "para", "start", "note", "created_at", "updated_at"}], "links": [...], "hidden_links": [...], "updated_at": "..."}`
