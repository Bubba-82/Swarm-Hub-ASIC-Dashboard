# Publishing Swarm Hub v1.19.0 on GitHub

Nothing here has been pushed. Run these yourself when you're ready.

## 1. Rename the repository (keeps stars, issues and redirects)
1. GitHub → your repo → **Settings** → **General** → *Repository name*: type `Swarm-Hub-ASIC-Dashboard` → **Rename** (already done).
2. Same page: edit the **Description** to "Swarm Hub: home miner dashboard and autotuner (formerly Miner Hearth)".
3. Repo main page → gear icon next to *About*: set the description, website and topics (bitaxe, antminer, mining-dashboard).
4. Optional: if the repo is under an organisation named after the old app, Organisation → **Settings** → *Display name* = Swarm Hub (the org URL can be renamed there too).
5. Settings → Actions → General: allow **Read and write permissions** for workflows (the release job creates a draft release).

GitHub redirects the old URL, but update your local remote anyway (step 2 below).

## 2. Push from PowerShell (one command per line, run in the project folder)
```
cd $HOME\Documents\swarm-hub
git remote set-url origin https://github.com/Bubba-82/Swarm-Hub-ASIC-Dashboard.git
git add -A
git commit -m v1.19.0
git push origin main
git tag v1.19.0
git push origin v1.19.0
```
(Replace the folder path with yours. If your branch is called `master`, use `git push origin master`.)

Pushing the tag starts `.github/workflows/release.yml`: tests, then the Windows (exe, installer, portable zip, update zip), Linux (.deb, .tar.gz, .AppImage for x86_64 and arm64) and macOS (.dmg for Apple Silicon and Intel) builds, and a **draft** release with `RELEASE_NOTES.md`. Check it under **Releases**, then press **Publish release**.

To build without a tag: Actions → *Release* → **Run workflow**.

## 3. Before pushing
- `userdata/` must not be in the repo (it's in `.gitignore`).
- `config.json` ships with `"devices": []`.
