#!/usr/bin/env python3
"""Extract the embedded rpcsrv.elf binary from an AniketosHEN.elf release."""
import argparse
import lzma
import struct
import sys


def elf64_exact_size(buf: bytes, start: int) -> int:
    if buf[start:start + 7] != b"\x7fELF\x02\x01\x01":
        raise ValueError(f"Offset 0x{start:x} is not an ELF64 LE header")
    e_shoff, = struct.unpack_from("<Q", buf, start + 40)
    e_shentsize, e_shnum = struct.unpack_from("<HH", buf, start + 58)
    size = e_shoff + e_shentsize * e_shnum
    for i in range(e_shnum):
        sh_type, = struct.unpack_from("<I", buf, start + e_shoff + i * e_shentsize + 4)
        if sh_type != 8:  # skip SHT_NOBITS
            sh_off, sh_sz = struct.unpack_from("<QQ", buf, start + e_shoff + i * e_shentsize + 24)
            size = max(size, sh_off + sh_sz)
    return size


def extract_bootstrapper(aniketos_bytes: bytes) -> bytes:
    pos = 0
    while True:
        idx = aniketos_bytes.find(b"\x5d\x00\x00", pos)
        if idx == -1:
            break
        if idx + 13 < len(aniketos_bytes):
            try:
                dec = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE).decompress(aniketos_bytes[idx:])
                if b"Serving Discord RPC on" in dec and b"rpcsrv.elf" in dec:
                    return dec
            except Exception:
                pass
        pos = idx + 1
    raise RuntimeError("Could not locate compressed bootstrapper.elf inside AniketosHEN.elf")


def find_rpcsrv(boot: bytes) -> bytes:
    pos = 0
    while True:
        off = boot.find(b"\x7fELF\x02\x01\x01", pos)
        if off == -1:
            break
        try:
            sz = elf64_exact_size(boot, off)
            chunk = boot[off:off + sz]
            # The standalone rpcsrv.elf embeds "Serving Discord RPC on %s" and
            # "source/common/rpc_serve.c", and is much smaller than bootstrapper/daemon/util.
            if sz < 512 * 1024 and b"Serving Discord RPC on" in chunk and b"rpc_serve" in chunk:
                return chunk
        except Exception:
            pass
        pos = off + 16
    raise RuntimeError("Could not locate embedded rpcsrv.elf inside bootstrapper.elf")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Path to upstream AniketosHEN.elf")
    ap.add_argument("--output", required=True, help="Output path for rpcsrv.elf")
    args = ap.parse_args()

    with open(args.input, "rb") as f:
        raw = f.read()
    boot = extract_bootstrapper(raw)
    rpcsrv = find_rpcsrv(boot)
    with open(args.output, "wb") as f:
        f.write(rpcsrv)
    print(f"Extracted rpcsrv.elf ({len(rpcsrv)} bytes) -> {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
