#!/usr/bin/env python3
"""
MediaTidy license bypass patch.

Supports:
  - amd64 (ELF x86-64)  : murongyun574/mediatidy (v0.1.14, 2026-11-13 build)
  - arm64 (ELF aarch64) : same image, arm64 variant

Usage:
  python3 patch_mediatidy.py <binary> [--check]

Behavior:
  - Detects architecture from ELF e_machine
  - Verifies original bytes before patching (sanity)
  - Idempotent: already-patched binaries are detected and left untouched
"""
import sys, struct

# (vaddr, new_bytes, expected_original_prefix)
AMD64_PATCHES = [
    # IsValid() -> true
    (0xb5d340, 'b001c3', '493b66'),
    # AuthorizeSession() -> nil error
    (0xb59280, '31c031dbc3', '493b66'),
    # Authorize() -> nil error
    (0xb5c900, '31c031dbc3', '493b66'),
    # main.main: empty LICENSE_CODE -> normal path instead of blocking
    (0x47738f7, '909090909090', '0f84b74b0100'),
    # heartbeat loop: skip periodic verification
    (0xb6d404, '9090909090', 'e8b79bffff'),
    # gin-contrib/cors isOriginValid() -> true (allow any Origin, fix reverse-proxy 403)
    (0x449b560, 'b001c3', '493b66'),
]

ARM64_PATCHES = [
    # IsValid() -> true
    (0xa4f080, '200080d2c0035fd6', '900b40f9'),
    # AuthorizeSession() -> nil error
    (0xa4d1b0, '000080d2010080d2c0035fd6', '900b40f9'),
    # Authorize() -> nil error
    (0xa4ec30, '000080d2010080d2c0035fd6', '900b40f9'),
    # main.main: empty LICENSE_CODE -> normal path instead of blocking
    (0x3c433b0, '53000014', '610a00b5'),
    # heartbeat loop: skip periodic verification
    (0xa5b678, '1f2003d5', 'f2e6ff97'),
    # gin-contrib/cors isOriginValid() -> true
    (0x39c8970, '200080d2c0035fd6', '900b40f9'),
]


def detect(path):
    with open(path, 'rb') as f:
        hdr = f.read(20)
    if hdr[:4] != b'\x7fELF' or hdr[4] != 2 or hdr[5] != 1:
        raise SystemExit('not a 64-bit little-endian ELF')
    machine = struct.unpack_from('<H', hdr, 18)[0]
    if machine == 0x3E:
        return 'amd64', AMD64_PATCHES
    if machine == 0xB7:
        return 'arm64', ARM64_PATCHES
    raise SystemExit(f'unsupported ELF machine {machine:#x}')


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    path = sys.argv[1]
    check_only = '--check' in sys.argv
    arch, patches = detect(path)
    data = bytearray(open(path, 'rb').read())
    print(f'[*] {path}: {arch} ({len(data)} bytes)')
    changed = 0
    already = 0
    for vaddr, newhex, oldhex in patches:
        off = vaddr - 0x400000
        new = bytes.fromhex(newhex)
        old = bytes.fromhex(oldhex)
        cur = bytes(data[off:off + len(new)])
        if cur == new:
            already += 1
        elif cur[:len(old)] == old:
            if check_only:
                print(f'[ ] {vaddr:#010x}: needs patch ({cur[:len(old)].hex()} -> {newhex})')
                changed += 1
            else:
                data[off:off + len(new)] = new
                print(f'[+] {vaddr:#010x}: {cur[:len(old)].hex()} -> {newhex}')
                changed += 1
        else:
            raise SystemExit(f'[!] sanity fail @{vaddr:#x}: got {cur.hex()}, expected {oldhex} or {newhex}')
    if check_only:
        print(f'[*] {changed} patch site(s) need work, {already} already patched')
        raise SystemExit(1 if changed else 0)
    if changed:
        open(path, 'wb').write(data)
        print(f'[*] wrote {changed} patch(es); {already} already applied')
    else:
        print(f'[*] nothing to do ({already} sites already patched)')
    print('[ok] done')


if __name__ == '__main__':
    main()
