#!/usr/bin/env python3
"""Temperature and rain by month for every hotel (Oliver, 26 Dec 2026): data/climate-year.json.

Source: CHELSA V2.1 climatologies 1981-2010, about 1 km detail, public domain (CC0), chelsa-climate.org.
Karger et al. 2017, Scientific Data 4:170122. Download the 24 monthly maps (tasmax, pr) first as <dir>/tasmax_01.tif etc.

  python3 scripts/climate_year.py <folder with the maps> [--only new]

Per hotel 12 usual afternoon highs (whole degrees C) and 12 monthly rain totals (mm), as [[highs], [rain]].
"--only new" keeps what is on file and adds hotels that are missing. A hotel whose pin moved: delete its row, run again.
This is step 1 and writes ~/stayodds-builds/climate-data/climate_raw.json. Step 2 (fin.py in that folder) sets the figures to the
weather stations nearby (WMO Climatological Normals 1991-2020 and GHCN, NOAA NCEI) and writes data/climate-year.json, the
file the app and the website read. Its paths point at the scratch folder of 26 Dec 2026: set them first.
Reads the maps strip by strip with the standard library only (no GDAL needed).
"""
import json, math, struct, sys, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path.home() / "stayodds-builds" / "climate-data" / "climate_raw.json"
W, H = 43200, 20880


class Map:
    def __init__(self, path):
        self.f = open(path, "rb")
        assert self.f.read(4) == b"II*\0", path
        off = struct.unpack("<I", self.f.read(4))[0]
        self.f.seek(off)
        n = struct.unpack("<H", self.f.read(2))[0]
        t = {}
        for _ in range(n):
            k, ty, c, v = struct.unpack("<HHI4s", self.f.read(12))
            t[k] = (ty, c, struct.unpack("<H", v[:2])[0] if ty == 3 and c == 1 else struct.unpack("<I", v)[0])
        assert (t[256][2], t[257][2], t[258][2], t[278][2], t[339][2]) == (W, H, 16, 1, 1), (path, t)
        self.comp, self.pred = t[259][2], t.get(317, (0, 0, 1))[2]
        assert self.comp in (8, 32946), self.comp
        self.off = self.arr(t[273], "I"); self.len = self.arr(t[279], "I")
        self.scale = self.arr(t[33550], "d"); self.tie = self.arr(t[33922], "d")
        self.f.seek(t[42112][2]); self.meta = self.f.read(t[42112][1]).decode("latin1")
        self.f.seek(t[42113][2]); self.nodata = float(self.f.read(t[42113][1]).strip(b"\0 "))
        g = lambda role, d: float(self.meta.split(f'role="{role}"')[1].split(">")[1].split("<")[0]) if f'role="{role}"' in self.meta else d
        self.k, self.b = g("scale", 1.0), g("offset", 0.0)
        self.rows = {}

    def arr(self, tag, fmt):
        self.f.seek(tag[2]); size = struct.calcsize(fmt)
        return struct.unpack(f"<{tag[1]}{fmt}", self.f.read(tag[1] * size))

    def row(self, y):
        if y not in self.rows:
            self.f.seek(self.off[y]); raw = zlib.decompress(self.f.read(self.len[y]))
            v = list(struct.unpack(f"<{W}H", raw))
            if self.pred == 2:
                a = 0
                for i in range(W):
                    a = (a + v[i]) & 65535; v[i] = a
            self.rows[y] = v
        return self.rows[y]

    def cell(self, lat, lng):
        return int((lng - self.tie[3]) / self.scale[0]) % W, int((self.tie[4] - lat) / self.scale[1])

    def at(self, lat, lng):
        """the hotel's own square, or the nearest one with a figure (small islands, piers) within about 20 km"""
        x, y = self.cell(lat, lng)
        for r in range(0, 21):
            best = None
            for dy in range(-r, r + 1):
                if not 0 <= y + dy < H:
                    continue
                for dx in (range(-r, r + 1) if abs(dy) == r else (-r, r)):
                    v = self.row(y + dy)[(x + dx) % W]
                    if v != self.nodata:
                        d = dx * dx + dy * dy
                        if best is None or d < best[0]:
                            best = (d, v)
            if best:
                return best[1] * self.k + self.b
        return None


def month(job):
    kind, m, folder, hotels = job
    g = Map(Path(folder) / f"{kind}_{m:02d}.tif")
    out = {}
    # by row, so each strip is opened once and then let go
    for hid, lat, lng in sorted(hotels, key=lambda h: -h[1]):
        y = g.cell(lat, lng)[1]
        for k in [k for k in g.rows if k < y - 25]:
            del g.rows[k]
        out[hid] = g.at(lat, lng)
    return kind, m, out, (g.k, g.b, g.nodata)


def main():
    from multiprocessing import Pool
    folder, new = sys.argv[1], "--only" in sys.argv
    d = json.loads((ROOT / "data" / "stayodds-directory.json").read_text(encoding="utf-8"))
    hs = [(h["id"], h["lat"], h["lng"]) for h in (d.get("hotels") or d) if isinstance(h.get("lat"), (int, float)) and isinstance(h.get("lng"), (int, float))]
    old = json.loads(OUT.read_text())["h"] if new and OUT.exists() else {}
    todo = [h for h in hs if h[0] not in old]
    rows = {h[0]: [[None] * 12, [None] * 12] for h in todo}
    with Pool(8) as p:
        for kind, m, out, info in p.imap_unordered(month, [(k, m, folder, todo) for m in range(1, 13) for k in ("tasmax", "pr")]):
            print(kind, m, info, flush=True)
            for i, v in out.items():
                if v is not None:
                    rows[i][0 if kind == "tasmax" else 1][m - 1] = round(v)
    good = {i: r for i, r in rows.items() if None not in r[0] and None not in r[1] and all(-45 <= t <= 52 for t in r[0]) and all(0 <= x <= 2500 for x in r[1])}
    print(len(hs), "hotels,", len(good), "read,", sorted(set(rows) - set(good))[:20], "without")
    good.update({i: r for i, r in old.items() if i in {h[0] for h in hs}})
    OUT.write_text(json.dumps({"source": "CHELSA V2.1, 1981-2010, CC0", "h": dict(sorted(good.items()))}, separators=(",", ":")) + "\n")
    print(OUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
