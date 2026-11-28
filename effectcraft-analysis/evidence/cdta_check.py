#!/usr/bin/env python3
"""Cross-check of the composition header offsets in docs/aep-format.md section 3.2.

The header stores the frame rate twice: as timescale / frame-duration (offsets 8 and 4) and
as a 16.16 fixed-point number (offset 156). If the documented offsets are right, the two
agree for every composition, and the duration (offset 44) is a whole number of frames.
This uses rifx_check.py's walker and no EffectCraft code.

Usage: python3 cdta_check.py file.aep [file.aep ...]
"""
import collections
import struct
import sys

import rifx_check as r


def u32(b, o):
    return struct.unpack(">I", b[o:o + 4])[0]


def u16(b, o):
    return struct.unpack(">H", b[o:o + 2])[0]


def main(paths):
    comps = 0
    rate_ok = 0
    whole = 0
    sizes = collections.Counter()
    rates = collections.Counter()
    shutter = collections.Counter()
    bad = []
    for path in paths:
        buf = open(path, "rb").read()
        end = 8 + u32(buf, 4)
        tree = r.parse_seq(buf, 12, end, 1)
        for p, n in r.walk(tree):
            if p[-1] != "cdta":
                continue
            d = n["data"]
            comps += 1
            frame_dur, timescale = u32(d, 4), u32(d, 8)
            duration = u32(d, 44)
            w, h = u16(d, 140), u16(d, 142)
            fixed = u32(d, 156) / 65536.0
            fps = timescale / frame_dur if frame_dur else float("nan")
            if abs(fps - fixed) < 1e-3:
                rate_ok += 1
            else:
                bad.append((path.split("/")[-1], fps, fixed))
            if frame_dur and duration % frame_dur == 0:
                whole += 1
            sizes[(w, h)] += 1
            rates[round(fps, 3)] += 1
            shutter[u32(d, 172)] += 1
    print(f"compositions read                      : {comps}")
    print(f"timescale/frame-duration == 16.16 rate : {rate_ok}/{comps}")
    print(f"duration is a whole number of frames   : {whole}/{comps}")
    print(f"frame rates seen                       : {dict(rates.most_common(8))}")
    print(f"sizes seen (top 6)                     : {dict(sizes.most_common(6))}")
    print(f"shutter angles seen                    : {dict(shutter.most_common(6))}")
    if bad:
        print(f"rate mismatches (first 5)              : {bad[:5]}")
    return 0 if comps and rate_ok == comps else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
