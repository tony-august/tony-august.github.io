"""Build current Android course assets for the web, without legacy video copies.

python3 package.py /tmp/telegram-course.zip --extract /tmp/web
The zip is made from the exact extracted web tree. No remote writes are performed.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[2] / "Приложение/app/src/main/assets"
# Package the selected loops and their stills once. Editing sources and the
# superseded remote-player posters have no consumers in the published course.
STATIC = {".webp", ".png", ".jpg", ".jpeg", ".svg", ".html", ".js", ".css", ".json", ".woff", ".woff2", ".ico"}
WEB_FILES = ("telegram-ui.js", "yt-close.html", "yt-source.html", "yt-source.js")
MAX_FILE = 100 * 1024 * 1024
MAX_SITE = 1024 * 1024 * 1024
VERSION = "1.29.1"


def public_metadata(value):
    """Keep catalog descriptions while removing device-specific absolute paths."""
    if isinstance(value, str) and value.startswith(("/Users/", "/private/", "/Volumes/", "file://")):
        return value.rstrip("/").rsplit("/", 1)[-1]
    if isinstance(value, list):
        return [public_metadata(item) for item in value]
    if isinstance(value, dict):
        return {key: public_metadata(item) for key, item in value.items()}
    return value


def build(output, sdk=None, extract=None, assets=ASSETS, android_index=None):
    if not (assets / "index.html").is_file():
        raise ValueError("Android assets directory must contain index.html; supply --assets when building from a source mirror")
    sdk = sdk or HERE / "telegram-web-app.js"
    sdk_data = sdk.read_bytes()
    if b"Telegram.WebApp" not in sdk_data or len(sdk_data) < 20000:
        raise ValueError("Supply the complete official Telegram WebApp SDK")
    entries = {}
    for path in sorted(assets.rglob("*")):
        name = path.relative_to(assets)
        if name.parts[0] in {'motion', 'youtube-previews'}:
            continue
        if not path.is_file() or any(p.startswith(".") for p in name.parts) or path.suffix.lower() not in STATIC:
            continue
        data = path.read_bytes()
        if path.suffix == ".html":
            html = data.decode("utf-8")
            if "telegram-web-app.js" not in html:
                html = html.replace("<head>", '<head><script src="telegram-web-app.js"></script><script defer src="telegram-ui.js"></script>', 1)
            data = html.encode("utf-8")
        elif path.suffix == ".json":
            original = json.loads(data)
            public = public_metadata(original)
            if public != original:
                data = (json.dumps(public, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        entries[name.as_posix()] = data
    entries["telegram-web-app.js"] = sdk_data
    for name in WEB_FILES:
        data = (HERE / name).read_bytes()
        if name.endswith(".html"):
            data = data.replace(b"<head>", b'<head><script src="telegram-web-app.js"></script><script defer src="telegram-ui.js"></script>', 1)
        entries[name] = data
    # Version local code URLs so existing Telegram WebViews request the new build.
    for name in entries:
        if not name.endswith(".html"):
            continue
        html = entries[name].decode("utf-8")
        html = html.replace("<head>", f'<head><meta name="august-version" content="{VERSION}">', 1)
        html = re.sub(r'((?:src|href)=["\'])([^"\'?#]+\.(?:js|css))(["\'])',
                      lambda match: match[0] if ":" in match[2] or match[2].startswith("//")
                      else match[1] + match[2] + "?v=" + VERSION + match[3], html)
        entries[name] = html.encode("utf-8")
    entries[".nojekyll"] = b""
    total = sum(map(len, entries.values()))
    oversized = [name for name, data in entries.items() if len(data) >= MAX_FILE]
    if oversized or total >= MAX_SITE:
        raise ValueError(f"GitHub Pages size limit exceeded: {oversized}; site bytes={total}")
    # Relative names and hashes only: no workstation paths, environment or secrets.
    manifest = {
        "format": 1,
        "version": VERSION,
        "videoDelivery": "animated-webp-and-static-schemes",
        "excludedLegacyMedia": ["motion/*.gif", "*.mp4", "*.mov", "*.webm"],
        "files": {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()} for name, data in sorted(entries.items())},
    }
    entries["web-build.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    if extract:
        extract.mkdir(parents=True, exist_ok=True)
        # Refuse unrelated leftovers rather than accidentally zip or delete them.
        stale = [p for p in extract.rglob("*") if p.is_file() and p.relative_to(extract).as_posix() not in entries]
        if stale:
            raise ValueError("Unexpected files in web tree: " + ", ".join(str(p.relative_to(extract)) for p in stale[:10]))
        for name, data in entries.items():
            target = extract / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    # Store on-demand images verbatim so an older installation can fetch a
    # single verified range from its permanent release when Pages advances.
    mobile = {}
    with ZipFile(output, 'w', ZIP_DEFLATED, compresslevel=2) as archive:
        for name, data in sorted(entries.items()):
            image = Path(name).suffix.lower() in {'.jpg', '.jpeg', '.webp', '.png'}
            poster = name.startswith('loops/practice/') and not name.endswith('.anim.webp')
            remote = name.endswith('.anim.webp') or (image and not poster and len(data) > 40000)
            info = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_STORED if remote else ZIP_DEFLATED
            archive.writestr(info, data)
            if remote:
                mobile[name] = [len(data), manifest['files'][name]['sha256'], archive.fp.tell() - len(data)]
    if android_index:
        android_index.write_text(json.dumps({'version': VERSION, 'files': mobile}, ensure_ascii=False, separators=(',', ':')))
    summary = {"files": len(entries), "webBytes": sum(map(len, entries.values())), "zipBytes": output.stat().st_size, "largestFileBytes": max(map(len, entries.values()))}
    print(json.dumps(summary, ensure_ascii=False))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--sdk", type=Path, default=HERE / "telegram-web-app.js")
    parser.add_argument("--assets", type=Path, default=ASSETS)
    parser.add_argument("--extract", type=Path)
    parser.add_argument("--android-index", type=Path, help="Write the pinned Android download index from this exact release ZIP")
    args = parser.parse_args()
    build(args.output, args.sdk, args.extract, args.assets, args.android_index)
