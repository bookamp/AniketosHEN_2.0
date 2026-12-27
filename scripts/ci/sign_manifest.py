#!/usr/bin/env python3
"""Create and verify an Ed25519-signed AniketosHEN update.json manifest."""
import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import tempfile


def normalize_version(tag: str) -> str:
    if tag.startswith(("v", "V")):
        return tag[1:]
    return tag


def sign_message(priv_pem: str, pub_hex: str, msg: bytes) -> str:
    with tempfile.TemporaryDirectory() as td:
        priv_path = os.path.join(td, "priv.pem")
        pub_path = os.path.join(td, "pub.der")
        msg_path = os.path.join(td, "msg.bin")
        sig_path = os.path.join(td, "msg.sig")

        with open(priv_path, "w", encoding="ascii") as f:
            f.write(priv_pem)
        with open(msg_path, "wb") as f:
            f.write(msg)

        subprocess.run(
            ["openssl", "pkeyutl", "-sign", "-inkey", priv_path, "-rawin", "-in", msg_path, "-out", sig_path],
            check=True,
        )
        with open(sig_path, "rb") as f:
            sig_bytes = f.read()
        if len(sig_bytes) != 64:
            raise RuntimeError(f"Expected 64-byte Ed25519 signature, got {len(sig_bytes)}")

        if pub_hex:
            pub_raw = bytes.fromhex(pub_hex)
            if len(pub_raw) != 32:
                raise ValueError("pubkey-hex must be 64 hex chars (32 bytes)")
            spki_der = bytes.fromhex("302a300506032b6570032100") + pub_raw
            with open(pub_path, "wb") as f:
                f.write(spki_der)
            subprocess.run(
                [
                    "openssl",
                    "pkeyutl",
                    "-verify",
                    "-pubin",
                    "-keyform",
                    "DER",
                    "-inkey",
                    pub_path,
                    "-rawin",
                    "-in",
                    msg_path,
                    "-sigfile",
                    sig_path,
                ],
                check=True,
            )

    b64 = base64.b64encode(sig_bytes).decode("ascii")
    if len(b64) != 88 or not b64.endswith("=="):
        raise RuntimeError(f"Unexpected base64 signature format: {b64}")
    return b64


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--repo", required=True, help="owner/repo (e.g. bookamp/AniketosHEN_2.0)")
    ap.add_argument("--output", required=True, help="Output path for update.json")
    ap.add_argument("--signing-key-env", default="UPDATE_SIGNING_KEY")
    ap.add_argument("--pubkey-hex", default="")
    ap.add_argument("--summary", default="")
    args = ap.parse_args()

    priv_pem = os.environ.get(args.signing_key_env, "")
    if not priv_pem.strip():
        raise RuntimeError(f"Missing private key in env var {args.signing_key_env}")

    with open(args.elf, "rb") as f:
        elf_bytes = f.read()
    size = len(elf_bytes)
    sha256_hex = hashlib.sha256(elf_bytes).hexdigest()
    version = normalize_version(args.tag)
    published_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    url = f"https://github.com/{args.repo}/releases/download/{args.tag}/AniketosHEN.elf"
    summary = args.summary or f"AniketosHEN {version} (14.42 kstuff-ng-fastrace)"

    # Exact format in source/include/aniketos/update_files.h:
    # ANIKETOS_UPDATE_SIGNED_FORMAT = "AniketosHEN|%s|%llu|%s"
    signed_msg = f"AniketosHEN|{version}|{size}|{sha256_hex}".encode("ascii")
    sig_b64 = sign_message(priv_pem, args.pubkey_hex, signed_msg)

    manifest = {
        "version": version,
        "tag": args.tag,
        "channel": "stable",
        "published_at": published_at,
        "url": url,
        "sha256": sha256_hex,
        "size": size,
        "summary": summary,
        "sig": sig_b64,
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    print(f"Signed update.json for {args.tag} ({size} B, sha256={sha256_hex})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
