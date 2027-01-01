# Security

## Report a security hole

Please don't write about it in a public issue. Open the project's [Security page](https://github.com/drglovedemo/audio-multitool/security): if the button
**Report a vulnerability** is there, press it. Only the maintainer can read what you write then. If the button is not there, open a normal issue that only says
that you found a security problem, **without any details**, and you will be told a private way.

Helpful: which version, which system, what somebody could do with it, and how to see it. This is a hobby project, so an answer can take some days. There is no
reward but thanks.

**Only the newest version gets fixes.** The app updates itself: Settings → General → Updates.

## What the app protects

- **Your files.** Songs are only read. The few buttons that change your own files say so, ask first (until you tell them not to) and keep the old version. Nothing is overwritten.
- **Your privacy.** No account, no advertising, nothing about you or your music is sent anywhere. The app goes online to download what you ask for, to get
  ffmpeg, yt-dlp and Deno, and to look for a new version at GitHub.
- **Your sign-ins.** If you let downloads use your browser's sign-in, the app remembers only the browser's name. yt-dlp reads the sign-in itself while it downloads;
  the app does not store it and keeps it out of the log.
- **What it downloads for itself.** Updates and programs come over an encrypted connection from their publishers, are compared with the published checksum and
  tried out before they are used. If something is wrong, the old version stays.

## What it does not protect

- **A checksum proves a whole download, not who made it.** An update and its checksum come from the same GitHub account. Somebody who got into that account
  could publish both. The app is not signed by Microsoft or Apple either, which is why they warn at the first start.
- **ffmpeg, yt-dlp and Deno are made by others.** They read your songs and the sites you download from. Keep them new: Settings → Advanced → Update.
- **Songs and pictures from strangers** are opened by ffmpeg, Qt and other libraries. A hole in one of those would be one here too.
- **Everything is stored readable** in your own user account: settings, lists, and a log with names of songs, folders and download links. Who can use your account can
  read it. Clean the log before you show it to somebody ([how](CONTRIBUTING.md#report-a-problem)).
- **What a site allows** is between you and that site. Download only what you may.
