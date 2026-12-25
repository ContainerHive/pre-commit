"""Run the pinned ContainerHive `ch` release binary, downloaded once into the hook env."""

import hashlib
import os
import platform
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

if sys.version_info >= (3, 14):
    from compression import zstd

    def _zstd_reader(fileobj):
        return zstd.ZstdFile(fileobj)
else:
    import zstandard

    def _zstd_reader(fileobj):
        return zstandard.ZstdDecompressor().stream_reader(fileobj)


# Updated by scripts/bump-version.py
VERSION = "2.1.9"
SHA256 = {
    "darwin-amd64": "d087607006eb9b4ea310a8b76675f18de52058e1a5a7ee8fc2595e53735139b2",
    "darwin-arm64": "4651c07560bb0c01ae6c3cc86a21730e4c678208bbb750a249afb4dd8ec7a029",
    "linux-amd64": "8279b5321a38864f8dd9b1b27271aadbb43933afadf44f0b7a18f617e3f09014",
    "linux-arm64": "9274d3fa8d1f9523a03cfcd52ab588df752155aad706e7ae97da03752233bb52",
}

DOWNLOAD_URL = "https://github.com/ContainerHive/ContainerHive/releases/download/v{version}/{platform}.tar.zst"

_ARCHES = {
    "x86_64": "amd64",
    "amd64": "amd64",
    "arm64": "arm64",
    "aarch64": "arm64",
}


def _platform():
    arch = _ARCHES.get(platform.machine().lower())
    if sys.platform not in ("darwin", "linux") or arch is None:
        raise SystemExit(
            f"containerhive-pre-commit: no ContainerHive release for {sys.platform}/{platform.machine()}; "
            f"available: {', '.join(sorted(SHA256))}"
        )
    return f"{sys.platform}-{arch}"


def _binary_path():
    return Path(sys.prefix) / "containerhive" / VERSION / "ch"


def _download(plat, dest):
    url = DOWNLOAD_URL.format(version=VERSION, platform=plat)
    print(f"containerhive-pre-commit: downloading ContainerHive v{VERSION} ({plat})", file=sys.stderr)

    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        archive = Path(tmp) / "ch.tar.zst"
        digest = hashlib.sha256()
        with urllib.request.urlopen(url, timeout=60) as resp, archive.open("wb") as out:
            while chunk := resp.read(1 << 20):
                digest.update(chunk)
                out.write(chunk)

        if digest.hexdigest() != SHA256[plat]:
            raise SystemExit(
                f"containerhive-pre-commit: checksum mismatch for {url}: "
                f"expected {SHA256[plat]}, got {digest.hexdigest()}"
            )

        binary = Path(tmp) / "ch"
        with archive.open("rb") as raw, _zstd_reader(raw) as decompressed:
            with tarfile.open(fileobj=decompressed, mode="r|") as tar:
                for member in tar:
                    if member.isfile() and os.path.normpath(member.name) == "ch":
                        with tar.extractfile(member) as src, binary.open("wb") as out:
                            while chunk := src.read(1 << 20):
                                out.write(chunk)
                        break
                else:
                    raise SystemExit(f"containerhive-pre-commit: no 'ch' binary in {url}")

        binary.chmod(0o755)
        os.replace(binary, dest)


def main():
    binary = _binary_path()
    if not binary.is_file():
        _download(_platform(), binary)
    os.execv(binary, [str(binary), *sys.argv[1:]])


if __name__ == "__main__":
    main()
