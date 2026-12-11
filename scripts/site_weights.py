"""Shared guest-score weighting (Oliver 11 Dec 2026).

Guest ratings are averaged by review count, but no one review site may count for more than 40% of a hotel's guest
score (a site is never cut below 1,000 reviews' worth, so a 25-review sample can't outweigh 1,000 others). Two sites that give nearly every hotel in a country top marks (Trip.com and Tripadvisor China, run by the same
group since 2019) could otherwise outvote Google and verified booking guests.
"""
from __future__ import annotations

SITE_FLOOR = 1000  # a site is never trimmed below this many reviews, so small samples are never boosted
SITE_CAP = 0.40  # no one review site may count for more than 40% of a hotel's guest score (Oliver 11 Dec)


def _capped(counts: list[int]) -> list[float]:
    """Review counts as weights, with the biggest sites trimmed so none is over SITE_CAP of the total
    (with only two sites, neither may be over half). Only the mix changes; trust still uses the real review count."""
    pos = [float(c) for c in counts if c and c > 0]
    if len(pos) < 2:
        return [float(c) if c and c > 0 else 0.0 for c in counts]
    cap = max(SITE_CAP, 1 / len(pos))
    w = sorted(pos)
    t = w[-1] if w else 0.0
    for k in range(len(w)):  # the k smallest keep their counts; the rest are all trimmed to t = cap * total
        rest = len(w) - k
        small = sum(w[:k])
        if cap * rest >= 1:
            continue
        t_try = cap * small / (1 - cap * rest)
        if (k == 0 or w[k - 1] <= t_try) and w[k] >= t_try:
            t = t_try
            break
    t = max(t, SITE_FLOOR)
    return [min(float(c), t) if c and c > 0 else 0.0 for c in counts]
