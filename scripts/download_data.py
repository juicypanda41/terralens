"""Download and verify the official EuroSAT RGB archive from Zenodo."""

from __future__ import annotations

import hashlib
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = ROOT / "data"
ARCHIVE = DATA_ROOT / "EuroSAT_RGB.zip"
EXTRACTED = DATA_ROOT / "EuroSAT_RGB"
URL = "https://zenodo.org/records/7711810/files/EuroSAT_RGB.zip?download=1"
EXPECTED_MD5 = "f46e308c4d50d4bf32fedad2d3d62f3b"


def md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    if not ARCHIVE.exists() or md5(ARCHIVE) != EXPECTED_MD5:
        print(f"Downloading {URL}")
        with urllib.request.urlopen(URL) as response, ARCHIVE.open("wb") as output:
            shutil.copyfileobj(response, output)
    checksum = md5(ARCHIVE)
    if checksum != EXPECTED_MD5:
        raise RuntimeError(f"Checksum mismatch: expected {EXPECTED_MD5}, received {checksum}")
    if not EXTRACTED.exists():
        print("Extracting EuroSAT RGB...")
        with zipfile.ZipFile(ARCHIVE) as bundle:
            bundle.extractall(DATA_ROOT)
    images = list(EXTRACTED.glob("*/*.jpg"))
    print(f"Ready: {len(images):,} images across {len(list(EXTRACTED.iterdir()))} classes")


if __name__ == "__main__":
    main()

