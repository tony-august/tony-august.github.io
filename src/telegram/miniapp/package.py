"""Package the Android HTML course and a Telegram-specific entry point."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parents[2] / "Приложение/app/src/main/assets"
MEDIA = {"motion", "movement-media", "media", "extra-media"}
EXT = {".gif", ".webp", ".png", ".jpg", ".jpeg", ".svg"}
CODE = {".html", ".js", ".css", ".json"}

def build(output, sdk):
    with ZipFile(output, "w", ZIP_DEFLATED, compresslevel=2) as archive:
        for path in sorted(ASSETS.rglob("*")):
            name = path.relative_to(ASSETS)
            if not path.is_file() or any(p.startswith(".") for p in name.parts):
                continue
            if len(name.parts) == 1 and path.suffix in CODE | EXT:
                if path.suffix == ".html":
                    html = path.read_text().replace("<head>", '<head><script src="telegram-web-app.js"></script><script src="telegram-ui.js"></script>', 1)
                    archive.writestr(str(name), html)
                    continue
            elif len(name.parts) != 2 or name.parts[0] not in MEDIA or path.suffix not in EXT:
                continue
            archive.write(path, str(name))
        archive.write(sdk, "telegram-web-app.js")
        archive.write(HERE / "telegram-ui.js", "telegram-ui.js")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    p.add_argument("--sdk", required=True, type=Path)
    args = p.parse_args()
    build(args.output, args.sdk)
