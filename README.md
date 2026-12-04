# Reading Terminal

A quiet place to read what you save. Highlight a passage and its note opens right below it. Keep longer notes beside
the article. Your library stays on your device.

**Open it: https://tunaissacoding.github.io/reading-terminal-kit/**

No account, no download, no sign-up. It works offline once opened.

## Start in a minute

1. Open the link above and click **Start my library**. (Or click **Look around the demo first**.)
2. Optional: install it like an app.
   - **Chrome or Edge on a computer:** the Install icon in the address bar.
   - **iPhone or iPad:** Safari → Share → **Add to Home Screen**.
   - **Android:** Chrome menu → **Install app**.
3. Fill it with your AI. Copy this message into ChatGPT, Claude, Gemini or Grok, and fill in your sources:

   > Read https://github.com/TunaIssaCoding/reading-terminal-kit/blob/main/AI-SETUP.md and make me a Reading Terminal
   > library file. My Substacks: … My saved links: … My X bookmarks: …

   Your AI hands you a file. Drop it onto the app, or use **Choose a library file**. That's it.

Do the same whenever you want more: new posts, new links, new bookmarks. Adding a file twice never duplicates anything.

## What you can do

- **Read** in a calm layout: the library list, the article, and your notes side by side, or one at a time on a phone.
- **Highlight** any passage and write a note; it appears right under that sentence.
- **Keep long notes** for each article, and send highlighted passages into them.
- **Track progress:** New, Reading, Finished, Let go. Star the keepers.
- **Search** titles, tags and full text.
- **Feeling lucky** opens something you haven't read.
- **Collections** keep Papers and Books & textbooks apart from everyday reading.
- **Footnotes** jump to their notes and back. Images open full-screen.

## Your data

- Everything lives in your browser, on this device. Nobody else can see it, including whoever hosts the app.
- **Settings → Export backup** saves one file with your whole library, highlights and notes. Do it now and then. To move to another device, drop that file into the app there.
- Clearing your browser's data for this site deletes the library, so keep a backup.

## Sync between phone and computer (optional)

Want the same library and notes everywhere? Keep it in a private GitHub repository: free, but it needs a GitHub
account. See [sync/README.md](sync/README.md). It also explains how an AI agent can add articles to it every morning.

## Run your own copy (optional)

This repository is the whole app: plain HTML, CSS and JavaScript, with no build step. **Code → Download ZIP** and
host the folder anywhere that serves static files, or fork it and turn on GitHub Pages.

## For developers

- [docs/TECHNICAL.md](docs/TECHNICAL.md): setup details, data formats and keyboard shortcuts.
- [DESIGN.md](DESIGN.md): how the modules fit together.
- [tools/make_library.py](tools/make_library.py): the library-file maker.
- Run the tests with `node tests/index.mjs`.

## License

MIT: use it, change it, share it. See [LICENSE](LICENSE).
