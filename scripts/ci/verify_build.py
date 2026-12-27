#!/usr/bin/env python3
"""Verify compiled AniketosHEN.elf, bootstrapper.elf, and source guardrails."""
import argparse
import hashlib
import os
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--expected-pubkey", default="")
    ap.add_argument("--expected-version", default="")
    args = ap.parse_args()

    root = os.path.abspath(args.repo_root)
    aniketos_elf = os.path.join(root, "build", "bin", "AniketosHEN.elf")
    boot_elf = os.path.join(root, "build", "bin", "bootstrapper.elf")
    deps_dir = os.path.join(root, ".cache", "dependencies")

    for path in (aniketos_elf, boot_elf):
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Missing build artifact: {path}")

    with open(aniketos_elf, "rb") as f:
        raw_out = f.read()
    assert raw_out[:7] == b"\x7fELF\x02\x01\x01", "AniketosHEN.elf is not ELF64 LE"
    assert raw_out[18:20] == b"\x3e\x00", "AniketosHEN.elf is not x86_64"

    with open(boot_elf, "rb") as f:
        boot = f.read()

    for name in ("kstuff.elf", "ftpsrv.elf", "klogsrv.elf", "gdbsrv.elf", "shsrv.elf", "websrv.elf", "rpcsrv.elf"):
        dep_path = os.path.join(deps_dir, name)
        with open(dep_path, "rb") as f:
            blob = f.read()
        if blob not in boot:
            raise AssertionError(f"bootstrapper.elf does not contain exact {name} ({len(blob)} B)")
        print(f"OK embedded {name}: {len(blob)} B sha256={hashlib.sha256(blob).hexdigest()}")

    assert b"https://api.github.com/repos/bookamp/AniketosHEN_2.0/releases/latest" in boot, (
        "Fork update URL missing from bootstrapper.elf"
    )
    assert b"https://api.github.com/repos/Andrew-dll/AniketosHEN_2.0/releases/latest" not in boot, (
        "Upstream update URL still present in bootstrapper.elf"
    )
    assert b"/aniketoshen/dumps" not in boot, (
        "Unexpected /aniketoshen/dumps relay endpoint compiled into bootstrapper.elf"
    )

    if args.expected_version:
        ver_bytes = args.expected_version.encode("ascii")
        assert ver_bytes in boot, f"Expected version {args.expected_version} missing from bootstrapper.elf"

    if args.expected_pubkey:
        pk = args.expected_pubkey.lower().encode("ascii")
        assert len(pk) == 64, "expected-pubkey must be 64 hex chars"
        assert pk in boot or pk in raw_out, "Expected UPDATE_PUBKEY_HEX missing from compiled binaries"

    safety_path = os.path.join(root, "source", "bootstrapper", "source", "bootstrap_safety.cpp")
    with open(safety_path, "r", encoding="utf-8") as f:
        safety_src = f.read()
    assert "0x14420000u" in safety_src, "kKstuffMaxFirmware 0x14420000u guard missing from bootstrap_safety.cpp"

    out_sha = hashlib.sha256(raw_out).hexdigest()
    print(f"OK AniketosHEN.elf: {len(raw_out)} B sha256={out_sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
