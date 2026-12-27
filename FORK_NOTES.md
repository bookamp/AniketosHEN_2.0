### Fork differences (`bookamp/AniketosHEN_2.0` vs `Andrew-dll/AniketosHEN_2.0`)

This fork tracks `Andrew-dll/AniketosHEN_2.0` for **PS5 `14.42`** so `AniketosHEN.elf` can run as a single `pldmgr` autoload entry with native built-in `kstuff-ng-fastrace`, working `14.42` service daemons, and Ed25519-signed self-updates:

- **Minimal source diff (2 lines vs upstream, keeping `upstream/main` merges conflict-free):**
  - `source/bootstrapper/source/bootstrap_safety.cpp` (`kKstuffMaxFirmware = 0x14420000u`): removes the `13.60` firmware block on built-in `kstuff.elf` so `kstuff-ng-fastrace` auto-loads directly from `AniketosHEN.elf` on `14.42` without an external `pldmgr` preload or delay.
  - `source/include/aniketos/update_manifest.hpp` (`kLatestReleaseUrl`): points the HEN Update Manager at `https://api.github.com/repos/bookamp/AniketosHEN_2.0/releases/latest` so upstream updates never overwrite this `14.42` build.
- **Rebuilt & pinned `14.42` embedded `.cache/dependencies/`:**
  - `kstuff.elf`: fetched and SHA-256 verified from [`eymenhuda/kstuff-ng-fastrace`](https://github.com/eymenhuda/kstuff-ng-fastrace/releases/latest).
  - `ftpsrv.elf`, `klogsrv.elf`, `gdbsrv.elf`, `shsrv.elf`, `websrv.elf`: compiled from `ps5-payload-dev/*` against latest `ps5-payload-dev/sdk` (`14.42` `crt1.o` offsets, fixing `ftpsrv` failing to bind port `2121` on `14.42`).
  - `rpcsrv.elf`: extracted cleanly from upstream `Andrew-dll/AniketosHEN_2.0` latest release `AniketosHEN.elf` (`scripts/ci/extract_rpcsrv.py`).
- **Automated upstream sync & signed releases (`.github/workflows/`, `scripts/ci/`):**
  - `sync-upstream.yml` checks `Andrew-dll/AniketosHEN_2.0` every 6 hours, merges `upstream/main`, opens a `[sync-conflict]` issue on conflicts, and triggers `build.yml` when a new upstream release tag is published.
  - `build.yml` builds with `-DANIKETOSHEN_UPDATE_PUBKEY`, verifies embedded binaries (`scripts/ci/verify_build.py`), and signs `update.json` with Ed25519 (`scripts/ci/sign_manifest.py`) for on-PS5 **Toolbox → Update**.
