#!/usr/bin/env python3
"""
Bump the pinned ContainerHive release and tag it.

Usage:
    ./scripts/bump-version.py 0.14.0
    ./scripts/bump-version.py v0.14.0
"""

import re
import subprocess
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = REPO_ROOT / "pyproject.toml"
WRAPPER = REPO_ROOT / "containerhive_pre_commit" / "__init__.py"

PLATFORMS = ("darwin-amd64", "darwin-arm64", "linux-amd64", "linux-arm64")
CHECKSUM_URL = "https://github.com/ContainerHive/ContainerHive/releases/download/v{version}/{platform}.tar.zst.sha256"

VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
PIN_RE = re.compile(r'^VERSION = "([\d.]+)"$', re.MULTILINE)
SHA256_BLOCK_RE = re.compile(r"^SHA256 = \{\n.*?^\}$", re.MULTILINE | re.DOTALL)
PROJECT_VERSION_RE = re.compile(r'^(version\s*=\s*)"[\d.]+"', re.MULTILINE)


def fetch_checksum(version, platform):
    url = CHECKSUM_URL.format(version=version, platform=platform)
    try:
        with urllib.request.urlopen(url, timeout=30) as resp:
            checksum = resp.read().decode().split()[0].lower()
    except Exception as e:
        print(f"error: could not fetch {url}: {e}")
        sys.exit(1)
    if not SHA256_RE.match(checksum):
        print(f"error: unexpected checksum in {url}: {checksum!r}")
        sys.exit(1)
    return checksum


def main():
    if len(sys.argv) != 2:
        print("Usage: python scripts/bump-version.py <version>")
        sys.exit(1)

    raw = sys.argv[1]
    version = raw.removeprefix("v")

    if not VERSION_RE.match(version):
        print(f"error: invalid version '{raw}'. Expected format: x.y.z or vx.y.z")
        sys.exit(1)

    tag = f"v{version}"
    wrapper = WRAPPER.read_text()

    pin_match = PIN_RE.search(wrapper)
    if not pin_match or not SHA256_BLOCK_RE.search(wrapper):
        print(f"error: could not find the VERSION and SHA256 pins in {WRAPPER.relative_to(REPO_ROOT)}")
        sys.exit(1)
    old_version = pin_match.group(1)

    checksums = {platform: fetch_checksum(version, platform) for platform in PLATFORMS}
    sha256_block = "SHA256 = {\n" + "".join(f'    "{p}": "{c}",\n' for p, c in checksums.items()) + "}"

    wrapper = PIN_RE.sub(f'VERSION = "{version}"', wrapper)
    wrapper = SHA256_BLOCK_RE.sub(lambda _: sha256_block, wrapper)
    WRAPPER.write_text(wrapper)

    pyproject = PYPROJECT.read_text()
    PYPROJECT.write_text(PROJECT_VERSION_RE.sub(rf'\1"{version}"', pyproject, count=1))

    print(f"Updated pinned ContainerHive release: {old_version} -> {version}")
    for platform, checksum in checksums.items():
        print(f"  {platform}: {checksum}")
    print(f"Updated project version: {old_version} -> {version}")

    subprocess.run(["git", "add", "pyproject.toml", str(WRAPPER)], check=True, cwd=REPO_ROOT)
    subprocess.run(["git", "add", ".pre-commit-config.yaml"], check=False, cwd=REPO_ROOT)
    subprocess.run(
        ["git", "commit", "-m", f"chore: bump containerhive to {tag}"],
        check=True,
        cwd=REPO_ROOT,
    )
    subprocess.run(["git", "tag", tag], check=True, cwd=REPO_ROOT)
    print(f"Created commit and tag: {tag}")


if __name__ == "__main__":
    main()
