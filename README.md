# containerhive-pre-commit

pre-commit hooks for [ContainerHive](https://github.com/containerhive/containerhive).

See also: https://pre-commit.com

### Using containerhive-pre-commit with pre-commit

Add this to your `.pre-commit-config.yaml`:

```yaml
-   repo: https://github.com/containerhive/pre-commit.git
    rev: main  # Use the ref you want to point at
    hooks:
    -   id: run
```

Each tag of this repository pins one ContainerHive release: tag `vX.Y.Z` runs
`ch` version `X.Y.Z`. On the first run the hook downloads the release archive
for your platform from GitHub, verifies it against the SHA-256 digest pinned in
this repository and caches the binary in the pre-commit environment. Later
runs work offline. Supported platforms are Linux and macOS on amd64 and arm64.

### Hooks available

#### `run`
Run an arbitrary ContainerHive command. Use the `args` key to pass any
subcommand and arguments to `ch`. This hook has no default subcommand.

Examples:

```yaml
-   repo: https://github.com/containerhive/pre-commit.git
    rev: main  # Use the ref you want to point at
    hooks:
    # Run ch verify
    -   id: run
        args: [verify]
```

### Releasing a new ContainerHive version

```sh
./scripts/bump-version.py 2.1.0
git push origin main v2.1.0
```

The script fetches the release checksums, updates the pinned version and
digests, then commits and tags the change.
