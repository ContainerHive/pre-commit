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
VERSION = "2.1.6"
SHA256 = {
    "darwin-amd64": "11c269218cea8cc352b26573d91a77e8e2b3b4b18698e1d16a9068f07e8bf67a",
    "darwin-arm64": "5ec38b79d1017701cb9066f8680150fd9489a54b54616b164817cf3d32f8bc2e",
    "linux-amd64": "e69f2451a1cdadd77e83d480d7920e0119ae1bbae9f477d0269b4d8351eedbc1",
    "linux-arm64": "6bb998b5b100020248273e03bb0a07a5665ceea4e57ebee26fb22644d167d14d",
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
