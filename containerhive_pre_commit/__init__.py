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
VERSION = "2.1.7"
SHA256 = {
    "darwin-amd64": "4a8d774400a84bad193df8ca41894500f1b16f6f959fff155b5488e231a38d15",
    "darwin-arm64": "bfc2105c74e832bd19046263510282a667bdc8708d7928fd33b128be05b03eff",
    "linux-amd64": "b783e57dfd38d72fd8d025bde124b9b75be0270fc23a1b039f6dfd4d71e4df3b",
    "linux-arm64": "1e42b748c391e3ef35c9fc2c8d6d750f5e1922fc73a30dd7cfdd5da171b34cf5",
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
