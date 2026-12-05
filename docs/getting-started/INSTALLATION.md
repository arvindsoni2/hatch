# Installation

Hatch is a self-hosted workspace that runs through Docker Compose. The recommended path is the guided installer, which starts the lightweight application stack and lets you configure AI later.

> Last verified against `main`: 2026-07-10

## Prerequisites

- Git
- Python 3.10+ for the host `hatch` wrapper
- Python 3.12+ for local backend development
- Node.js 24+ for local frontend development; the container images use Node.js 24
- Ports `3000` and `8000` available

Docker with the Compose plugin is required at runtime, but the interactive Linux installer can install it on Ubuntu 22.04/24.04, Debian 12/13, and Fedora 43/44 after consent. Fedora 42, other Linux distributions, and macOS use manual Docker installation.

Windows users should prefer the dedicated [Windows install guide](WINDOWS_INSTALL.md).

## Recommended Easy Install

Linux and macOS:

```bash
curl -fsSL https://raw.githubusercontent.com/arvindsoni2/hatch/main/install.sh | bash
```

### Tag install

Set `HATCH_REF` to a release tag so the installer and every installer module come from that tag. Tag installs download each module to a temporary file and verify its embedded SHA-256 before sourcing it.

```bash
curl -fsSL https://raw.githubusercontent.com/arvindsoni2/hatch/vX.Y.Z/install.sh | HATCH_REF=vX.Y.Z bash
```

Windows:

```powershell
.\install-hatch.cmd
```

The managed install:

- clones or updates the repo
- creates `${HATCH_HOME:-~/.hatch}` for host-managed state
- starts the lightweight backend profile
- does not download local models unless you explicitly choose local AI
- keeps provider secrets outside the browser
- keeps AI engine choice separate from the Standard Hatch or advanced capability profile
- requires explicit primary and triage model selection after a successful hardware probe
- runs the hardware probe for every managed Linux mode

Automation example:

```bash
curl -fsSL https://raw.githubusercontent.com/arvindsoni2/hatch/main/install.sh \
  | bash -s -- \
      --non-interactive --yes --install-docker --allow-docker-group \
      --mode ai-later --backend-profile core
```

`--yes` does not authorize package removal or Docker-group membership. The installer never removes conflicting packages. The docker group grants root-level privileges, so `--allow-docker-group` is separate. Docker can create firewall rules for published ports; the installer warns but does not alter firewall policy.

Run `./install.sh --check-only --json` for a no-write report. Use `--resume` separately to continue from a validated safe phase.

## Capability Profile Selection

The easy installer defaults to backend profile `core`. Advanced installs can select:

- `core`
- `browser`
- `local-embeddings`
- `full`

Examples:

```bash
./install.sh --mode advanced --backend-profile full
```

```powershell
.\install.ps1 -Mode advanced -BackendProfile full
```

## Podman

Hatch supports rootless Podman 4.3 or later when the Docker Compose plugin talks to the Podman socket. Point the Docker CLI at that socket with `DOCKER_HOST` (for example `unix:///run/user/1000/podman/podman.sock`) or install the `podman-docker` package, then check it with:

```bash
docker compose version
```

The installer and `hatch doctor` detect the engine from `docker version` and record `container_engine` in `${HATCH_HOME}/config/install.json`. On rootless Podman only, Hatch adds `docker-compose.podman.yml`, which runs the backend with `userns_mode: "keep-id:uid=1000,gid=1000"` so files it writes belong to your host user. Docker installs never use that file. `podman-compose` is not supported; use the Docker Compose plugin on the Podman socket.

Upgrades from a 0.20.0 Podman install can leave files owned by a subordinate uid. `hatch doctor` lists those files under `data/`, `config/`, `probe/` and `models/`, and offers the repair. To run it without a prompt, use `hatch doctor --yes`. The installer asks for the same consent, or accepts `--yes`; declining stops before the containers start. The repair command is:

```bash
podman unshare chown -R 0:0 <paths>
```

After upgrading, run `hatch doctor`, then `hatch restart`, so the new CLI uses the Podman override.

## Manual Docker Compose Install

Use this when developing from a local checkout:

```bash
git clone https://github.com/arvindsoni2/hatch.git
cd hatch
cp .env.example .env
cp data/profile.yaml.example data/profile.yaml
docker compose up -d --build
```

## Expected Ports

- `127.0.0.1:3000` frontend
- `127.0.0.1:8000` backend
- `127.0.0.1:8080` optional primary local model
- `127.0.0.1:8081` optional triage local model

## Data Directory

Developer and manual installs keep application data in `./data`.

Easy installs also use host-managed state under `${HATCH_HOME}`:

- `${HATCH_HOME}/config`
- `${HATCH_HOME}/models`
- `${HATCH_HOME}/probe`
- `${HATCH_HOME}/logs`
- `${HATCH_HOME}/backups`

The canonical snapshot is `${HATCH_HOME}/probe/hardware_probe_latest.json`; it is mounted read-only into the backend. The older config-directory path is read only as a temporary fallback.

## Initial Health Verification

```bash
docker compose ps
curl -f http://127.0.0.1:8000/api/health
curl -f http://127.0.0.1:3000
```

## Update

Managed installs support:

```bash
hatch update --dry-run
hatch update
```

Updates are refused when the managed checkout is dirty.

When the managed checkout is detached at an `vX.Y.Z` tag, `hatch update` fetches release tags and moves to the newest `vX.Y.Z` with the same major version. If it is already newest, it prints `Already on the newest vN release (vN.Y.Z).` and makes no change; if a newer major exists, it prints the major notice as well. Use `hatch update --to vX.Y.Z` to cross a major. `--to` must be an existing release tag, cannot downgrade, and is refused on branch installs. `--dry-run` names the target based on local tags and performs no checkout. A detached checkout that is not on a release tag is refused.

## Uninstall

`hatch uninstall` is non-destructive by default and preserves user data under `${HATCH_HOME}`.

Purge flags require explicit confirmation:

```bash
hatch uninstall --purge-config --purge-models --purge-secrets --purge-data --yes
```

## Related Guides

- [First run](FIRST_RUN.md)
- [Windows install](WINDOWS_INSTALL.md)
- [Operations guide](../operations/OPERATIONS.md)
- [Troubleshooting](TROUBLESHOOTING.md)
