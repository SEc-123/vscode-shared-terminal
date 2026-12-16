"""Offline, allowlisted Console Pilot Live builder. Requires CPython 3.11+."""
import argparse
import ast
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
ROUTE = "ExtensionPilot"
VERSION = "0.6.0"
CANDIDATE = "rc3"
KIT = "Console-Pilot-0.6/"
SKILL = "skills/extensionpilot-live/SKILL.md"
ARCHIVE = f"{ROUTE}-{VERSION}-{CANDIDATE}.zip"
TOOL = "runConsoleLive"
BASE = ("README.md", "INSTALL.md", "BUILD-AND-TEST.md", SKILL, "build.py", "build_vsix.py")
RUNTIME = (
    "Start-ConsolePilot.ps1", "conpty.py", "console_pilot.py", "console_server.py",
    "manual.py", "view.py", "runtime.example.json", "tools/foreground_ipc.py",
    "tools/foreground_link.py", "tools/foreground_mcp.py",
    "extension/package.json", "extension/extension.js", "extension/foreground.js",
    "tools/foreground_client.py", "ExtensionPilot/README.md",
)
VSIX = f"console-pilot-live-{VERSION}.vsix"

def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    path = ROOT / name
    require(path.resolve(strict=True) == path and path.is_file(), "Expected a local file: " + name)
    return path.read_bytes()


def inputs():
    files = {name: read(name) for name in BASE + tuple(KIT + f for f in RUNTIME)}
    for name, data in files.items():
        text = data.decode("utf-8-sig")
        if name.endswith(".py"):
            ast.parse(text, filename=name, feature_version=(3, 11))
        if name.endswith(".json"):
            json.loads(text)
    require(files[SKILL].decode().startswith("---\nname: extensionpilot-live\n"), "Review the route skill")
    runtime = json.loads(files[KIT + "runtime.example.json"])
    require(runtime == {"python": "REPLACE_WITH_ABSOLUTE_PATH_TO_PYTHON_EXE"}, "Expected inactive Python template")
    meta = json.loads(files[KIT + "extension/package.json"])
    tool, = meta["contributes"]["languageModelTools"]
    require(tool["name"] == "consolePilotLive_run" and tool["toolReferenceName"] == TOOL,
            "Review the extension tool identity")
    sys.path.insert(0, str(ROOT))
    import build_vsix
    files[VSIX] = build_vsix.build()
    with zipfile.ZipFile(io.BytesIO(files[VSIX])) as z:
        for path in RUNTIME:
            if path.startswith(("extension/", "tools/")):
                member = path if path.startswith("extension/") else "extension/" + path
                require(files[KIT + path] == z.read(member), "Embedded source mismatch: " + path)
    return files


def manifest(files):
    spec = {
        "product": "Console Pilot Live", "route": ROUTE, "version": VERSION,
        "candidate": CANDIDATE, "status": "Partial validation. Review before use.",
        "skill": SKILL, "tool": TOOL, "setup": "INSTALL.md", "rebuild": "BUILD-AND-TEST.md",
        "scope": "Every payload file except this manifest, relative to the route folder. SHA-256 of raw bytes.",
        "files": [
            {"path": p, "bytes": len(b), "sha256": sha(b)} for p, b in sorted(files.items())
        ],
    }
    return (json.dumps(spec, indent=2) + "\n").encode()


def package(files):
    # STORE avoids differences between compression libraries. All metadata is constant.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as z:
        for path, data in sorted(files.items()):
            info = zipfile.ZipInfo(ROUTE + "/" + path, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data)
    data = buffer.getvalue()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        require(z.testzip() is None, "Archive CRC mismatch")
        require(z.namelist() == [ROUTE + "/" + name for name in sorted(files)], "Archive names differ")
        for path, expected in files.items():
            require(z.read(ROUTE + "/" + path) == expected, "Archive payload differs: " + path)
    return data


def emit(name, data):
    dist = ROOT / "dist"
    require(dist.resolve() == dist, "Use a regular local build directory")
    dist.mkdir(exist_ok=True)
    dest = dist / name
    require(dest.resolve() == dest, "Unexpected link in dist")
    if dest.exists():
        require(dest.read_bytes() == data, "Different build already exists. Use a clean copy.")
    else:
        with dest.open("xb") as f:
            f.write(data)
    require(dest.read_bytes() == data, "Written file verification failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("check", "build"))
    parser.add_argument("--archive", type=Path, help="Compare an existing download to the reproduced ZIP")
    options = parser.parse_args()
    files = inputs()
    files["MANIFEST.json"] = manifest(files)
    data = package(files)
    if options.archive:
        require(options.archive.read_bytes() == data, "Download differs from rebuilt ZIP")
    if options.mode == "check":
        require(read("MANIFEST.json") == files["MANIFEST.json"], "Source or manifest changed")
        require(read(VSIX) == files[VSIX], "Bundled VSIX differs from source rebuild")
        print("Verified declared payload including its manifest. Extra local files are excluded.")
    else:
        emit(ARCHIVE, data)
        emit(VSIX, files[VSIX])
        print("Verified build in dist")
    print(sha(data), ARCHIVE)
    print(sha(files[VSIX]), VSIX)


if __name__ == "__main__":
    main()
