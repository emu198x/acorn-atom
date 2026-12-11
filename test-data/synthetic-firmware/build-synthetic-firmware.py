#!/usr/bin/env python3
"""Build synthetic, fully-free firmware images that prove a machine boots.

Most machines here need their manufacturer's ROM to reach a prompt, and that
ROM cannot be copied to a public CI runner. So the claim that matters most —
"does this machine start at all" — is the one public CI can least often
check.

A synthetic firmware image answers a weaker but real version of it. Every
machine crate takes its ROM as bytes, so the ROM socket can hold code this
project wrote. That proves the reset vector is fetched, the ROM is readable
where the memory map says it is, the CPU executes, the video chip takes its
programming, and a frame reaches the framebuffer.

**It does not prove the manufacturer's firmware boots.** That is a different
and stronger claim, available only where the real ROM may be distributed —
the Sinclair and Amstrad line, which boots its own firmware in CI. The two
should be worded differently wherever they are reported.

## The Acorn Atom images

A firmware image that fills the display, and a control image that spins
immediately without touching any hardware.

`--check` rebuilds the images and compares them with the committed files
instead of writing, for CI.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).parent

def acorn_atom() -> bytes:
    """Acorn Atom, 24 KiB ROM. `$D000-$FFFF` maps to `rom[0x3000..]`, so the
    reset vector at `$FFFC` lives at `rom[0x5FFC]` — not where a flat
    16 KiB image would put it.

    The 6847 needs no register write here. `$BF` is a semigraphics-4 cell:
    bit 7 set, colour 3, all four blocks lit. Filling the text screen at
    `$8000` with it turns the whole display area to one colour without
    touching a mode pin.
    """
    rom = bytearray(b"\xFF" * 0x6000)
    rom[0x3000:0x3000 + 17] = bytes([
        0x78,                     # sei
        0xA9, 0xBF,               # lda #$BF
        0xA2, 0x00,               # ldx #$00
        0x9D, 0x00, 0x80,         # sta $8000,x     loop
        0x9D, 0x00, 0x81,         # sta $8100,x
        0xE8,                     # inx
        0xD0, 0xF7,               # bne loop
        0x4C, 0x0E, 0xD0,         # jmp $D00E
    ])
    rom[0x5FFC:0x5FFE] = bytes([0x00, 0xD0])
    return bytes(rom)


def acorn_atom_control() -> bytes:
    rom = bytearray(b"\xFF" * 0x6000)
    rom[0x3000:0x3004] = bytes([0x78, 0x4C, 0x01, 0xD0])
    rom[0x5FFC:0x5FFE] = bytes([0x00, 0xD0])
    return bytes(rom)


# name -> builder.
IMAGES = {
    "acorn-atom.rom": acorn_atom,
    "acorn-atom-control.rom": acorn_atom_control,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=HERE)
    parser.add_argument(
        "--check",
        action="store_true",
        help="rebuild and compare with the committed images instead of writing",
    )
    args = parser.parse_args()

    drifted = []
    for name, builder in sorted(IMAGES.items()):
        path = args.out_dir / name
        image = builder()
        if args.check:
            current = path.read_bytes() if path.exists() else b""
            if current != image:
                drifted.append(name)
        else:
            path.write_bytes(image)
            print(f"wrote {path} ({len(image)} bytes)")

    if drifted:
        print(f"synthetic firmware images have drifted: {', '.join(drifted)}", file=sys.stderr)
        print(
            "Run `python3 test-data/synthetic-firmware/build-synthetic-firmware.py` and commit.",
            file=sys.stderr,
        )
        return 1
    if args.check:
        print(f"synthetic firmware images are current ({len(IMAGES)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
