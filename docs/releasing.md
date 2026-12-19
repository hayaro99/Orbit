# Preparing an Orbit release

The Windows package includes its own Python interpreter and Qt libraries. Keep the ZIP, runtime and compiled launcher out of Git. The README button always targets the asset named `Orbit-Windows-x64.zip` on the latest published release.

## Prepare a draft on GitHub

1. Set [VERSION](../VERSION) to the next version, for example `0.1.1`, and add a matching `## 0.1.1` section to [CHANGELOG.md](../CHANGELOG.md). Merge the changes you want to ship.
2. Open **Actions → Build Windows release → Run workflow**, select `main` and click **Run workflow**. Alternatively, pushing the prepared commit to a branch named `release/v0.1.1` starts the same workflow. The version in the branch name must match `VERSION`.
3. The Windows job builds a clean ZIP, runs the test suite with its embedded Python, opens the packaged Orbit window and checks that it closes. It saves a build artifact and creates a draft release targeting the tested commit. Ordinary changes to `main` leave releases alone.
4. Open [Releases](https://github.com/hayaro99/Orbit/releases) while signed in. Review the draft, attached ZIP, checksum and notes. Extract the ZIP on a Windows machine, launch Orbit, try creating and reopening a map, and check formulas and exports.
5. When satisfied, mark it as the latest release and click **Publish release**. Try the README button in a signed-out browser. The direct link starts working when the first release is published.

The workflow needs GitHub Actions enabled and permission to create releases. If a draft for that version already exists, review it before rerunning. Use a fresh version for changes to a published build.

## Build locally on Windows

From the repository root with 64-bit Python 3.12 installed, run the following in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install ziglang==0.13.0
.\.venv\Scripts\python.exe scripts\build_windows.py
.\scripts\test_windows.ps1
```

The Python build script also supports cross-compiling on Linux. The launcher test requires Windows. To prepare a release manually, use **Releases → Draft a new release**, target the tested commit with a tag such as `v0.1.0`, attach both `dist/Orbit-Windows-x64.zip` and its `.sha256` file, and copy the notes from `dist/release-notes.md`.

## Updating dependencies

The build verifies the embedded CPython archive and all Windows wheels against SHA-256 digests in [build_windows.py](../scripts/build_windows.py). When updating dependencies, check versions, digests, the list of Qt modules and [third-party notices](../notices/Components.txt) together. The `--offline DIRECTORY` option takes the pinned CPython embed archive and all five wheels in one directory.
