#!/usr/bin/env python3
"""Checks that EffectCraft's time unit (crates/time/src/lib.rs: TICKS_PER_SECOND) gives an
exact whole number of ticks per frame and per audio sample at common rates."""
T = 254_016_000_000
INT_FPS = [12, 15, 24, 25, 30, 48, 50, 60, 100, 120, 240]
NTSC = [(24000, 1001), (30000, 1001), (60000, 1001), (120000, 1001)]
AUDIO = [8000, 11025, 22050, 32000, 44100, 48000, 88200, 96000, 176400, 192000]
ok = True
for f in INT_FPS:
    good = T % f == 0
    ok &= good
    print(f"{f:>10} fps      ticks/frame  = {T // f:>14}  exact={good}")
for num, den in NTSC:
    good = (T * den) % num == 0
    ok &= good
    print(f"{num / den:>10.3f} fps      ticks/frame  = {T * den // num:>14}  exact={good}")
for r in AUDIO:
    good = T % r == 0
    ok &= good
    print(f"{r:>10} Hz       ticks/sample = {T // r:>14}  exact={good}")
print(f"rates tested: {len(INT_FPS) + len(NTSC) + len(AUDIO)}   all exact: {ok}")
raise SystemExit(0 if ok else 1)
