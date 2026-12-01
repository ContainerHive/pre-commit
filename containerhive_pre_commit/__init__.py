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
VERSION = "2.1.0"
SHA256 = {
    "darwin-amd64": "1fc0ecf0344577541c63c516afe616a83426fe36f609665b6f00e2c0e1a34c82",
    "darwin-arm64": "43e1bccdc5c34ca1f4a94ca4bb55afad6316a51d4c447056a189127e36827f41",
    "linux-amd64": "33542a0191cb5aee2167d91091d5c9787d83f7a51877f020819b48556dd9f531",
    "linux-arm64": "1cdbf225e4190b779267d56c2a31f73bebd3516547b4d1f9e4c4877866580120",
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
