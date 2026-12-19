"""Build the portable Windows x64 ZIP from this checkout. See docs/releasing.md."""

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
DIST = ROOT / "dist"
ASSET = "Orbit-Windows-x64.zip"  # Stable name for the README's latest-release link.
EMBED = "python-3.12.10-embed-amd64.zip"
EMBED_URL = f"https://www.python.org/ftp/python/3.12.10/{EMBED}"
EMBED_SHA256 = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
# Lock the actual Windows wheels, including the transitive Shiboken dependency.
WHEELS = {
    "pyside6_essentials": "3c0fae5550aff69f2166f46476c36e0ef56ce73d84829eac4559770b0c034b07",
    "shiboken6": "bca3a94513ce9242f7d4bbdca902072a1631888e0aa3a8711a52cc5dbe93588f",
    "ziamath": "67a9b9714101fc90c2d6d0328e578f3ac311fb007644f2bbb9314ba2bc1c1459",
    "ziafont": "b62132be3da9667a80d048ab5498f107e49761722b69965788c2c747a38e7373",
    "latex2mathml": "c337668441b71c819b6733905a8058ba9a9d767bae11a0c5fdacb3aff31361bd",
}
# Only the imported Qt modules, their DLLs, runtime support and required plugins.
QT_FILES = re.compile(
    r"PySide6/(Qt6(Core|Gui|Widgets|Svg|Test|PrintSupport)\.dll"
    r"|Qt(Core|Gui|Widgets|Svg|Test|PrintSupport)\.pyd"
    r"|pyside6\.abi3\.dll|[^/]*\.py|(msvcp|vcruntime|concrt)[^/]*\.dll"
    r"|plugins/(platforms/(qwindows|qoffscreen)|imageformats/(qico|qjpeg|qsvg)"
    r"|iconengines/qsvgicon)\.dll|support/.*\.py)"
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    if digest(path) != expected:
        raise ValueError(f"Incorrect SHA-256 for {path.name}. Check the release inputs.")


def runtime(dest, work, offline):
    inputs = offline or work
    embed = inputs / EMBED
    if not offline:
        with urllib.request.urlopen(EMBED_URL, timeout=90) as response, embed.open("wb") as file:
            shutil.copyfileobj(response, file)
    verify(embed, EMBED_SHA256)
    with ZipFile(embed) as archive:
        archive.extractall(dest)
    (dest / "python312._pth").write_bytes(b"python312.zip\n.\n..\\app\n")

    wheels = work / "wheels"
    cmd = [
        sys.executable,
        "-m",
        "pip",
        "download",
        "--only-binary=:all:",
        "--platform",
        "win_amd64",
        "--python-version",
        "3.12",
        "--implementation",
        "cp",
        "--dest",
        str(wheels),
        "-r",
        str(APP / "requirements.txt"),
    ]
    if offline:
        cmd.extend(["--no-index", "--find-links", str(offline)])
    subprocess.run(cmd, check=True)
    packages = {p.name.split("-")[0].lower(): p for p in wheels.glob("*.whl")}
    if packages.keys() != WHEELS.keys():
        raise ValueError(f"Unexpected dependencies: {list(packages)}")
    for package, wheel in packages.items():
        verify(wheel, WHEELS[package])
        with ZipFile(wheel) as archive:
            for name in archive.namelist():
                if name.startswith("PySide6/") and not QT_FILES.fullmatch(name):
                    continue
                archive.extract(name, dest)


def package(folder):
    # Explicit application files keep local settings, virtual environments and maps out.
    for pattern in (
        "*.py",
        "tests/test_*.py",
        "launcher.c",
        "icon.rc",
        "orbit.ico",
        "requirements.txt",
    ):
        for src in APP.glob(pattern):
            target = folder / "app" / src.relative_to(APP)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
    for name in ("START-HERE.txt", "README.md", "VERSION", "CHANGELOG.md"):
        if name == "README.md":
            guide = (
                (ROOT / name)
                .read_text(encoding="utf-8")
                .replace(
                    "](docs/releasing.md)",
                    "](https://github.com/hayaro99/Orbit/blob/main/docs/releasing.md)",
                )
            )
            (folder / name).write_text(guide, encoding="utf-8")
        else:
            shutil.copyfile(ROOT / name, folder / name)
    (folder / "docs").mkdir()
    shutil.copyfile(ROOT / "docs/download-windows.svg", folder / "docs/download-windows.svg")
    (folder / "notices").mkdir()
    for src in (ROOT / "notices").glob("*.txt"):
        shutil.copyfile(src, folder / "notices" / src.name)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ziglang",
            "cc",
            "-Os",
            "-s",
            "-target",
            "x86_64-windows-gnu",
            "-Wl,--subsystem,windows",
            "launcher.c",
            "icon.rc",
            "-o",
            str(folder / "Orbit.exe"),
        ],
        cwd=APP,
        check=True,
    )


def write_zip(folder, out):
    with ZipFile(out, "w") as archive:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                info = ZipInfo(path.relative_to(folder.parent).as_posix())
                info.create_system = 0
                info.external_attr = 0x20
                archive.writestr(
                    info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=7
                )
    with ZipFile(out) as archive:
        corrupt = archive.testzip()
        if corrupt:
            raise ValueError(f"ZIP check failed for {corrupt}")
        for item in (
            "Orbit.exe",
            "app/start.py",
            "app/main.py",
            "app/templates.py",
            "runtime/pythonw.exe",
            "runtime/python312._pth",
            "runtime/PySide6/plugins/platforms/qwindows.dll",
            "runtime/PySide6/plugins/platforms/qoffscreen.dll",
            "runtime/ziamath/fonts/STIXTwoMath-Regular.ttf",
            "runtime/LICENSE.txt",
            "notices/Components.txt",
            "notices/LGPL-3.txt",
        ):
            if not archive.getinfo("Orbit/" + item).file_size:
                raise ValueError(f"Empty release file: {item}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="Directory with the CPython ZIP and wheels")
    args = parser.parse_args()
    version = (ROOT / "VERSION").read_text().strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("VERSION must contain a numeric major.minor.patch version")
    changes = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    heading = f"\n## {version}\n"
    if heading not in changes:
        raise ValueError(f"Missing CHANGELOG.md section for {version}")
    notes = changes.split(heading, 1)[1].split("\n## ", 1)[0].strip()
    DIST.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DIST) as tmp:
        work = Path(tmp)
        folder = work / "Orbit"
        runtime(folder / "runtime", work, args.offline)
        package(folder)
        write_zip(folder, work / ASSET)
        (work / ASSET).replace(DIST / ASSET)
    checksum = f"{digest(DIST / ASSET)}  {ASSET}\n"
    (DIST / (ASSET + ".sha256")).write_text(checksum, encoding="ascii", newline="\n")
    (DIST / "release-notes.md").write_text(notes + "\n", encoding="utf-8")
    print(f"Orbit v{version} built in {DIST}\n{checksum}")


if __name__ == "__main__":
    main()
