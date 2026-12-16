"""Build the unsigned Console Pilot Live 0.6.0 VSIX offline, from an explicit file list."""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape, quoteattr
from zipfile import ZIP_STORED, ZipFile, ZipInfo


WORK = Path(__file__).resolve().parent
OUTPUTS = WORK
KIT = OUTPUTS / "Console-Pilot-0.6"
NAME, PUBLISHER, VERSION = "console-pilot-live", "inhouse-lab", "0.6.0"
EXTENSION = ("package.json", "extension.js", "foreground.js")
HELPERS = ("foreground_client.py", "foreground_mcp.py", "foreground_link.py", "foreground_ipc.py")
VSIX_NS = "http://schemas.microsoft.com/developer/vsx-schema/2011"
TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
README = b"""# Console Pilot Live

Unsigned Windows desktop prototype. Use only with IT permission, the
matching Console-Pilot-0.6 kit and a trusted local Python runtime.

Run Start-ConsolePilot.ps1 in an existing PowerShell tab to start a new
nested ConPTY program. Choose E in that tab and click Connect Live in
the status bar. On first use, select the trusted kit's runtime.json.
If you move or change it or update Python, run Console Pilot Live:
Reconfigure Runtime. Only the local config path and a digest persist.
Each new session requires an explicit connection.

Use #runConsoleLive and request a fresh read before sending input.
Live sharing allows tools to send input and read child output without
further confirmation from this extension. Other extensions can invoke
the tool. Input may run code with your permissions and output may reach
Copilot. Keep credentials and private data out of the session. VS Code
and company policies still apply. Delivery does not prove completion.

Click Stop in the status bar to disconnect. Q in the sharing terminal
ends sharing and returns to the local menu. H takes manual control.
Press Ctrl+] to leave manual control. The child may keep running.
"""
CONTENT_TYPES = b"""<?xml version="1.0" encoding="utf-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="vsixmanifest" ContentType="text/xml"/>
  <Default Extension="json" ContentType="application/json"/>
  <Default Extension="js" ContentType="text/javascript"/>
  <Default Extension="md" ContentType="text/markdown"/>
  <Default Extension="py" ContentType="text/plain"/>
</Types>
"""


def metadata(raw):
    package = json.loads(raw.decode("utf-8-sig"))
    expected = {"name": NAME, "publisher": PUBLISHER, "version": VERSION, "main": "./extension.js"}
    if any(package.get(k) != value for k, value in expected.items()):
        raise ValueError("Unexpected extension identity, version or main entry point")
    return package


def manifest(pkg):
    kinds = pkg.get("extensionKind", ["workspace"])
    if isinstance(kinds, list):
        kinds = ",".join(kinds)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="{VSIX_NS}">
  <Metadata>
    <Identity Language="en-US" Id={quoteattr(NAME)} Version={quoteattr(VERSION)} Publisher={quoteattr(PUBLISHER)}/>
    <DisplayName>{escape(pkg["displayName"])}</DisplayName>
    <Description xml:space="preserve">{escape(pkg["description"])}</Description>
    <Tags>{escape(",".join(pkg.get("keywords", [])))}</Tags>
    <Categories>{escape(",".join(pkg.get("categories", ["Other"])))}</Categories>
    <Properties>
      <Property Id="Microsoft.VisualStudio.Code.Engine" Value={quoteattr(pkg["engines"]["vscode"])}/>
      <Property Id="Microsoft.VisualStudio.Code.ExtensionKind" Value={quoteattr(kinds)}/>
      <Property Id="Microsoft.VisualStudio.Code.ExecutesCode" Value="true"/>
    </Properties>
  </Metadata>
  <Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation>
  <Dependencies/>
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/>
    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true"/>
  </Assets>
</PackageManifest>
""".encode("utf-8")


def source(directory, name):
    path = KIT / directory / name
    if path.resolve(strict=True) != path or not path.is_file():
        raise ValueError("Expected regular source file " + name)
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    if not text.strip() or re.search(r"(?i)[a-z]:[\\/]+users[\\/]|/(?:Users|home)/[^/ ]+/", text):
        raise ValueError("Empty source or private home path in " + name)
    return raw


def entries():
    files = [("extension/" + f, source("extension", f)) for f in EXTENSION]
    pkg = metadata(files[0][1])
    files.append(("extension/README.md", README))
    files.extend(("extension/tools/" + f, source("tools", f)) for f in HELPERS)
    return [("[Content_Types].xml", CONTENT_TYPES), ("extension.vsixmanifest", manifest(pkg))] + files


def pack(files):
    stream = BytesIO()
    with ZipFile(stream, "w", compression=ZIP_STORED) as archive:
        for name, raw in files:
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = ZIP_STORED
            archive.writestr(info, raw)
    return stream.getvalue()


def verify(blob, files):
    with ZipFile(BytesIO(blob)) as archive:
        if archive.namelist() != [name for name, _ in files] or archive.testzip() is not None:
            raise ValueError("VSIX file list or CRC mismatch")
        for name, raw in files:
            if archive.read(name) != raw:
                raise ValueError("Content mismatch for " + name)
        pkg = metadata(archive.read("extension/package.json"))
        types = ET.fromstring(archive.read("[Content_Types].xml"))
        if types.tag != "{" + TYPES_NS + "}Types":
            raise ValueError("Invalid content types")
        registered = {d.get("Extension") for d in types.findall("{" + TYPES_NS + "}Default")}
        if any(name.rsplit(".", 1)[-1] not in registered for name, _ in files[1:]):
            raise ValueError("Missing content type")
        xml = ET.fromstring(archive.read("extension.vsixmanifest"))
        ns = {"v": VSIX_NS}
        ids = xml.findall("v:Metadata/v:Identity", ns)
        if (xml.tag != "{" + VSIX_NS + "}PackageManifest" or xml.get("Version") != "2.0.0"
                or len(ids) != 1 or ids[0].get("Id") != pkg["name"]
                or ids[0].get("Publisher") != pkg["publisher"] or ids[0].get("Version") != pkg["version"]):
            raise ValueError("VSIX manifest identity mismatch")
        assets = {a.get("Path") for a in xml.findall("v:Assets/v:Asset", ns)}
        if assets != {"extension/package.json", "extension/README.md"}:
            raise ValueError("Unexpected VSIX asset list")


def build():
    """Return a verified unsigned VSIX in memory. Run build.py to package it."""
    files = entries()
    blob = pack(files)
    verify(blob, files)
    return blob
