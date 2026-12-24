# Releasing the ZunoOS 1.4 beta (owner's steps)

For the owner, on the Mac. Testers follow [the tester guide](Beta-Tester-Guide.md).
Commands run from the project folder.

## 1. Put the project on GitHub (once)

The repository **appajid/ZunoOS** already exists (private), with the 1.3.16 work on `main`
and an older copy of `compact` from 22 December. That older `compact` still contains the
seven stock wallpapers, so it is replaced with the cleaned history **before** the repository
is made public.

1. Replace `compact` on GitHub with this project's (cleaned) `compact`:
   ```
   git push --force origin compact
   git push origin before-compact
   ```
   Leave `main` alone: it holds the 1.3.16 release work, which is not in this copy.
2. On GitHub: Settings → General → Default branch → **compact**.
3. Settings → General → Features → make sure **Issues** is on.
4. Only then: Settings → General → Danger Zone → **Change visibility → Public**.
5. Install GitHub's command-line tool and sign in, for publishing releases:
   `brew install gh`, then `gh auth login`.

## 2. Build the beta

```
scripts/build-in-docker.sh amd64 1.4.0-beta.1
```

About 25 minutes on an Apple Silicon Mac. It must end with `BUILD_OK` and the `OK` lines,
and the test VM should reach the Install ZunoOS window.

## 3. Check it on the ThinkPad

Write `build/1.4.0-beta.1-amd64-…/usb.img` to the stick (see the tester guide, or `dd`
as before), install, and check:

- [ ] start screen, password, desktop; restart twice
- [ ] Wi-Fi joins on the first try
- [ ] sound and volume keys; brightness keys
- [ ] close the lid, open it, unlock
- [ ] App Center: one Linux, one Windows (Get Windows Support works by itself), one Android app
- [ ] Settings → Keyboard: add Telugu, Ctrl+Space, type
- [ ] Settings → Appearance → Dark: Files, Terminal, Firefox follow

## 4. Publish the beta

```
scripts/publish-release.sh build/1.4.0-beta.1-amd64-<date>-<time>
```

It compresses the USB image, signs the update with your signing passphrase, shows what it
will publish, and asks before publishing a GitHub pre-release **v1.4.0-beta.1**.

## 5. Prove updates work before inviting testers

1. Build a second version: `scripts/build-in-docker.sh amd64 1.4.0-beta.2`
2. Publish it the same way: `scripts/publish-release.sh build/1.4.0-beta.2-amd64-…`
3. On the ThinkPad (running beta.1): Settings → Software Update shows **1.4.0-beta.2**.
   Update Now, Restart Now. Settings → About shows 1.4.0-beta.2.
4. Restart once more to be sure it stays.

If this fails, do not invite testers yet: they would have to reinstall for every fix.

## 6. Invite the testers

Send each tester:

- the release page: https://github.com/appajid/ZunoOS/releases
- the tester guide: https://github.com/appajid/ZunoOS/blob/compact/docs/Beta-Tester-Guide.md
- where to report: https://github.com/appajid/ZunoOS/issues/new/choose
- how long the beta runs (two weeks) and that installing erases the computer's disk.

During the beta, publish fixes as 1.4.0-beta.3, beta.4, … with steps 2 and 4;
testers get them in Settings → Software Update.
