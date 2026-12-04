# Fetching X bookmarks (agent step: the scripts can't call X themselves)

You need read access to your owner's X bookmarks: an X connector in your agent platform, or the X API v2
bookmarks endpoint with a user token that has the bookmark-read scope. The field names below are X API v2 names.
One intake normally needs one bookmarks page and one lookup.

1. Look up the owner's X user id once (`get_users_me` or `GET /2/users/me`).
2. Fetch bookmarks for that id, max_results=50, with
   expansions=[author_id, attachments.media_keys, referenced_posts, article.cover_media, article.media_entities],
   post.fields=[article, attachments, author_id, conversation_id, created_at, entities, id, note_post, text],
   user.fields=[id, name, username], media.fields=[media_key, type, url, preview_image_url, alt_text].
   Save the JSON to <workshop>/raw/bookmarks-<day>.p1.json (.p2.json, .p3.json for more pages).
   `python3 build_daily.py watermark <workshop>/raw/bookmarks-<day>.p1.json` prints "more" or "stop".
   It stops once a page reaches the newest bookmark already processed, or holds only known ids.
3. `python3 build_daily.py refs-ids <day>` prints the ids to look up. Fetch those posts by id with the same
   fields and expansions; save to <workshop>/raw/refs-<day>.json.
4. `python3 build_daily.py draft <day>` writes staging/daily/<day>.draft.json and staging/daily/<day>.meta-todo.json.
5. Write staging/daily/<day>.meta.json yourself, one entry per id in the meta-todo file:
   {"<id>": {"title": "..." or null, "tags": ["<domain>", "<topic>", "<topic>"], "summary": "..."}}
   See README.md, "Metadata rules".
6. `python3 daily_add.py <day>` renders PDFs (if enabled) and adds the records; it writes staging/daily-<day>-slugs.txt.
