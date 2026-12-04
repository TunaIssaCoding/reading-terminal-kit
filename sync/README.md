# Sync between phone and computer (optional)

On its own, Reading Terminal keeps your library in one browser. To read and take notes on several devices, keep the
library in a **private GitHub repository** instead. It's free, but it needs a GitHub account. An AI agent can then add
new articles every morning without you lifting a finger.

## What you need

- A GitHub account. Creating one takes a few minutes, and only you can do it: it needs your email and a check that you're human.
- About 15 minutes, once.

## Steps

1. **Your library repository.** On GitHub, create a **private** repository named `reading-data`, and upload the contents of `reading-data-skeleton/`. Its README describes the data format.
2. **Your own copy of the app.** Fork this repository, or create a public one and upload everything except `sync/`. Then go to Settings → Pages → Deploy from a branch → `main`, folder `/ (root)`. Your app will be at `https://<your-username>.github.io/<repository>/`.
3. **A token for the app.** GitHub → Settings → Developer settings → Fine-grained tokens → Generate. Choose Only select repositories: `reading-data` and your app repository. Set Repository permissions → Contents to Read and write.
4. **Unlock.** Open your copy of the app. On the welcome screen, choose **Sync across devices instead** → **Set up sync with GitHub**. Paste the token, set the GitHub owner to your username, and choose a password (4–5 random words). Then add a passkey under Settings → Security. The token is stored encrypted, and other devices unlock with your password or passkey.
5. **Daily articles (optional).** Give an AI agent that can run scripts on a schedule the `reading-bot-kit/` folder. Its README is written for the agent. The agent needs its own token, with Contents read and write on `reading-data` only.

Already have a library on one device? Use **Settings → Export backup** there first. After setting up sync, your AI
can turn that file's articles into your `reading-data` repository.
