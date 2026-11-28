#!/usr/bin/env python3
"""Independent re-derivation of the temporal ease model EffectCraft uses.

Written for this analysis from the model's description (a cubic Bezier in normalised
time/value space), not translated from EffectCraft's Rust. The expected numbers are the
After Effects samples recorded in crates/keyframe/src/tests.rs
(temporal_ease_matches_live_ae_with_overlapping_influences: "Original Rotation probe via
AEsync 2.0.4, AE 26.3x87, 2026-10-05").

What this proves: the formula below reproduces the 12 values the repository records as
After Effects output. What it does not prove: that those recorded values came from After
Effects. That rests on the repository's word; no After Effects was available here.
"""


def bez(p0, p1, p2, p3, u):
    v = 1.0 - u
    return v * v * v * p0 + 3 * v * v * u * p1 + 3 * v * u * u * p2 + u * u * u * p3


def solve_u(x1, x2, x):
    """u in 0..1 with bezier_x(u) == x, by bisection (x is monotonic for influences in 0..1)."""
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if bez(0.0, x1, x2, 1.0, mid) < x:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def value_at(v0, v1, duration, out_speed, out_inf, in_speed, in_inf, t):
    """Value at time t (0..duration) of a Bezier-eased scalar segment.

    Speeds are in units per second, influences are fractions 0..1 of the segment duration.
    Influences are NOT rescaled when they sum past 1; the time handles may cross.
    """
    delta = v1 - v0
    out_n = out_speed * duration / delta
    in_n = in_speed * duration / delta
    x = t / duration
    u = solve_u(out_inf, 1.0 - in_inf, x)
    y = bez(0.0, out_n * out_inf, 1.0 - in_n * in_inf, 1.0, u)
    return v0 + delta * y


CASES = [
    # v0, v1, out_speed, out_inf, in_speed, in_inf, [(t, value recorded from After Effects)]
    (0.0, 100.0, 0.0, 0.8, 0.0, 0.8,
     [(0.1, 0.59243939036327), (0.25, 4.76438030608764), (0.4, 18.4284394271562), (0.75, 95.2356196939123)]),
    (0.0, 100.0, 20.0, 0.8, 80.0, 0.6,
     [(0.1, 2.25754942621577), (0.25, 6.99841889412931), (0.4, 14.9334636959052), (0.75, 73.8196785378389)]),
    (100.0, 0.0, -20.0, 0.6, -80.0, 0.8,
     [(0.1, 97.6395466334594), (0.25, 91.597048571292), (0.4, 74.5367957474338), (0.75, 22.3789127753126)]),
]

if __name__ == "__main__":
    worst = 0.0
    for v0, v1, os_, oi, is_, ii, samples in CASES:
        for t, want in samples:
            got = value_at(v0, v1, 1.0, os_, oi, is_, ii, t)
            err = abs(got - want)
            worst = max(worst, err)
            print(f"{v0:5.0f}->{v1:5.0f} out({os_:5.0f},{oi:.1f}) in({is_:5.0f},{ii:.1f}) "
                  f"t={t:4.2f}  recorded={want:.11f}  computed={got:.11f}  |err|={err:.2e}")
    print(f"samples: {sum(len(c[6]) for c in CASES)}   worst |err|: {worst:.3e} degrees")

    # The behaviour the repository says it fixed: rescaling influences that sum past 100 %.
    v0, v1, os_, oi, is_, ii, samples = CASES[0]
    scale = 1.0 / (oi + ii)
    t, want = samples[0]
    wrong = value_at(v0, v1, 1.0, os_, oi * scale, is_, ii * scale, t)
    print(f"with influences rescaled to sum 1 (the old behaviour): {wrong:.10f} at t={t} "
          f"(repository quotes 1.4621885963 for the old result, {want:.10f} for After Effects)")
    raise SystemExit(0 if worst < 1e-7 else 1)
