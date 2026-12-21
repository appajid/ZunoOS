# Git commit plan

**Prepared 21 December 2026. No commit has been made.** The last commit is `1b1ed3c` from 13 November.

The plan was rehearsed against a temporary index. The five commits cover 3,756 changed or new files, about 21.6 MB, including this plan and the boot design. None is a local credential file, private key file, compiled cache or build output. None of the 18 values in the three QA credential files appears in any other tracked or untracked file.

Run in Terminal on the Mac, from the project folder:

```sh
git switch -c checkpoint-2026-12-21

git add .gitignore
git commit -m "Ignore all machine-local config and macOS metadata"

git add app-native app-runtime auth compatibility compositor controls \
  desktop-native desktop-runtime graphics hardware-native installer native \
  packaging platform provisioning rescue src tools trust trust-qualification \
  updates updates-* wifi-recovery Cargo.toml Cargo.lock
git commit -m "Checkpoint product source through 1.3.19 R5"

git add config assets
git commit -m "Checkpoint system configuration and assets"

git add scripts tests
git commit -m "Checkpoint build, qualification and test tooling"

git add docs README.md AGENTS.md
git commit -m "Checkpoint reports, roadmap and project guide"

git status --short | grep -v evidence
```

The last command should print nothing.

## Evidence

Do not run `git add .`. About 23,000 untracked evidence files (678 MB) would go in. Keep them in a separate verified backup. The 59 untracked `verified-results.json` summaries total 1.8 MB and are worth committing:

```sh
git ls-files -z -o --exclude-standard evidence | grep -z '/verified-results\.json$' | \
  git add --pathspec-from-file=- --pathspec-file-nul
git add -u evidence
git commit -m "Record verified result summaries"
```

## Backup

There is no Git remote. Use a **private** repository or an encrypted external clone. The public `appajid/ZunoOS` repository holds releases and documentation, so do not push this history there. First-party licensing is still undecided. Before sharing with anyone else, scan the older history and scripts for test passwords.

## Afterwards

- Commit at each roadmap stage, so every evidence record can name a source revision (CORE-11).
- Eight updater folders remain. `updates-c1-r1` is the newest source. Once history is safe, tag the older versions and keep one `updates` folder. Check the scripts that name those paths first.
