"""2018 시군구 GeoJSON(250개) → 표준 시군구(229개) 매핑 · 병합 · 위상 보존 단순화.

명세서 3-3 규칙을 그대로 구현합니다.
  1) properties.code[:2]로 시도 판별 (중구·서구 등 동명 구 오매핑 방지)
  2) 도 지역 일반시 하위 구 → 시 단위 통합 (수원시장안구 → 수원시) 후 공유 경계 제거(dissolve)
  3) 세종시 → 세종특별자치시, 인천 남구 → 미추홀구, 군위군(37xxx) → 대구광역시 군위군

원본은 44만 개 꼭짓점(18MB)이라 브라우저에 그대로 보내면 매우 느립니다.
인접한 두 지역이 공유하는 경계선(arc)을 한 번만 단순화해서 두 지역에 똑같이 쓰므로
단순화 후에도 지역 사이에 틈이나 겹침이 생기지 않습니다(TopoJSON과 같은 원리).
외곽 링은 시계 방향(d3-geo/plotly 규칙), 구멍은 반시계 방향으로 맞춥니다.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from typing import Iterable

import numpy as np

from common import paths
from common.constants import SIDO_ROWS

ALGO_VERSION = "geo-v4"
SNAP_DECIMALS = 5        # ≈1 m 격자 스냅 → 인접 경계의 미세한 좌표 차이 통일
OUT_DECIMALS = 4         # 출력 좌표 ≈10 m
TOLERANCE_M = 110.0      # Douglas–Peucker 허용 오차 (m)
MIN_ISLAND_M2 = 350_000  # 다른 지역과 경계를 공유하지 않는 0.35 km² 미만 섬은 생략

_KX = 111_320.0 * math.cos(math.radians(36.0))  # 경도 1° ≈ m (북위 36°)
_KY = 110_574.0                                 # 위도 1° ≈ m

GEO_PREFIX_TO_SIDO = {geo: name for _, geo, name, _, _ in SIDO_ROWS}
NAME_FIXES = {
    ("세종특별자치시", "세종시"): ("세종특별자치시", "세종특별자치시"),
    ("인천광역시", "남구"): ("인천광역시", "미추홀구"),
}
_SUBGU_RE = re.compile(r"^(\S+?시)\s*\S+구$")

Point = tuple[float, float]
Ring = list[Point]            # 닫힌 링 (첫 점 == 마지막 점)
Polygon = list[Ring]          # [외곽, 구멍...]


def normalize_feature_name(code: str, name: str) -> tuple[str, str]:
    """GeoJSON (code, name) → 표준 (시도명, 시군구명)."""
    sido = GEO_PREFIX_TO_SIDO[code[:2]]
    if name == "군위군":                       # 2023-07-01 경북 → 대구 편입
        return "대구광역시", "군위군"
    if sido.endswith("도"):                    # 도 지역 일반시 하위 구만 통합
        m = _SUBGU_RE.match(name)
        if m:
            name = m.group(1)
    return NAME_FIXES.get((sido, name), (sido, name))


# ─────────────────────────────────────────────────────────────────────────────
# 기하 유틸
# ─────────────────────────────────────────────────────────────────────────────
def _snap_ring(ring: Iterable[Iterable[float]]) -> Ring:
    out: Ring = []
    prev = None
    for x, y in ring:
        p = (round(x, SNAP_DECIMALS), round(y, SNAP_DECIMALS))
        if p != prev:
            out.append(p)
            prev = p
    if len(out) > 1 and out[0] != out[-1]:
        out.append(out[0])
    return out


def _signed_area(ring: Ring) -> float:
    """평면(경위도) 부호 면적. 음수 = 시계 방향."""
    a = np.asarray(ring, dtype=float)
    if len(a) < 4:
        return 0.0
    return 0.5 * float(np.sum(a[:-1, 0] * a[1:, 1] - a[1:, 0] * a[:-1, 1]))


def _area_m2(ring: Ring) -> float:
    return abs(_signed_area(ring)) * _KX * _KY


def _point_in_ring(pt: Point, ring: Ring) -> bool:
    x, y = pt
    inside = False
    for (x1, y1), (x2, y2) in zip(ring[:-1], ring[1:]):
        if (y1 > y) != (y2 > y):
            xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xin:
                inside = not inside
    return inside


def _dissolve(polygons: list[Polygon]) -> list[Polygon] | None:
    """같은 시에 속한 일반구 폴리곤들의 공유 경계를 지우고 다시 이어 붙인다.

    방향이 반대인 같은 선분은 내부 경계이므로 제거하고, 남은 방향 선분을 이어 링을 만든다.
    링이 닫히지 않으면(위상 불일치) None을 돌려 호출부가 단순 합치기로 대체한다.
    """
    directed: list[tuple[Point, Point]] = []
    count: Counter = Counter()
    for poly in polygons:
        for ring in poly:
            for a, b in zip(ring[:-1], ring[1:]):
                if a == b:
                    continue
                directed.append((a, b))
                count[(a, b) if a < b else (b, a)] += 1
    nxt: dict[Point, list[Point]] = defaultdict(list)
    for a, b in directed:
        if count[(a, b) if a < b else (b, a)] == 1:
            nxt[a].append(b)
    rings: list[Ring] = []
    while nxt:
        start = next(iter(nxt))
        ring = [start]
        cur = start
        while True:
            lst = nxt.get(cur)
            if not lst:
                return None
            b = lst.pop()
            if not lst:
                del nxt[cur]
            ring.append(b)
            cur = b
            if cur == start:
                break
        if len(ring) >= 4:
            rings.append(ring)
    exteriors = [r for r in rings if _signed_area(r) < 0]
    holes = [r for r in rings if _signed_area(r) > 0]
    if not exteriors:
        return None
    result: list[Polygon] = [[e] for e in exteriors]
    ext_area = [abs(_signed_area(e)) for e in exteriors]
    for h in holes:
        owners = [i for i, e in enumerate(exteriors) if _point_in_ring(h[0], e)]
        if owners:
            i = min(owners, key=lambda k: ext_area[k])
            result[i].append(h)
    return result


def _dp_keep(arr: np.ndarray, tol: float) -> np.ndarray:
    """Douglas–Peucker. arr는 미터 좌표 (n,2). 양 끝점은 항상 유지. 남길 인덱스 반환."""
    n = len(arr)
    keep = np.zeros(n, dtype=bool)
    keep[0] = keep[-1] = True
    if n <= 2:
        return np.nonzero(keep)[0]
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        seg = arr[i + 1:j]
        a, b = arr[i], arr[j]
        d = b - a
        l2 = float(d @ d)
        if l2 == 0.0:
            diff = seg - a
        else:
            t = np.clip(((seg - a) @ d) / l2, 0.0, 1.0)
            diff = seg - (a + np.outer(t, d))
        dist2 = np.einsum("ij,ij->i", diff, diff)
        k = int(np.argmax(dist2))
        if dist2[k] > tol * tol:
            m = i + 1 + k
            keep[m] = True
            stack.append((i, m))
            stack.append((m, j))
    return np.nonzero(keep)[0]


# ─────────────────────────────────────────────────────────────────────────────
# 위상 보존 단순화
# ─────────────────────────────────────────────────────────────────────────────
def _simplify_regions(regions: dict[str, list[Polygon]], tol_m: float, min_island_m2: float) -> tuple[dict[str, list[Polygon]], dict]:
    # 1) 점 → 정수 id
    pt_id: dict[Point, int] = {}
    coords: list[Point] = []
    ring_refs: list[tuple[str, int, int]] = []
    ring_ids: list[np.ndarray] = []
    for code, polys in regions.items():
        for pi, poly in enumerate(polys):
            for ri, ring in enumerate(poly):
                pts = ring[:-1] if ring[0] == ring[-1] else ring
                ids = np.empty(len(pts), dtype=np.int64)
                for k, p in enumerate(pts):
                    i = pt_id.get(p)
                    if i is None:
                        i = len(coords)
                        pt_id[p] = i
                        coords.append(p)
                    ids[k] = i
                ring_refs.append((code, pi, ri))
                ring_ids.append(ids)
    n_pts = len(coords)
    xy = np.asarray(coords, dtype=float)
    xy_m = xy * np.array([_KX, _KY])

    # 2) 교차점(junction): 서로 다른 이웃이 3개 이상인 점
    pairs = []
    for r in ring_ids:
        pairs.append(r * n_pts + np.roll(r, 1))
        pairs.append(r * n_pts + np.roll(r, -1))
    uniq = np.unique(np.concatenate(pairs))
    nb_count = np.bincount(uniq // n_pts, minlength=n_pts)
    junction = nb_count > 2
    ring_membership = np.bincount(np.concatenate([np.unique(r) for r in ring_ids]), minlength=n_pts)

    # 3) 링 → 아크 분할, 아크별 1회 단순화 (정방향/역방향 공유)
    simplified: dict[tuple, np.ndarray] = {}

    def simplify_arc(arc: np.ndarray) -> np.ndarray:
        fwd = tuple(arc.tolist())
        rev = fwd[::-1]
        canon, flipped = (fwd, False) if fwd <= rev else (rev, True)
        res = simplified.get(canon)
        if res is None:
            base = np.asarray(canon, dtype=np.int64)
            res = base[_dp_keep(xy_m[base], tol_m)]
            simplified[canon] = res
        return res[::-1] if flipped else res

    out_rings: dict[tuple[str, int, int], np.ndarray] = {}
    isolated: dict[tuple[str, int, int], bool] = {}
    for ref, r in zip(ring_refs, ring_ids):
        isolated[ref] = bool(np.all(ring_membership[r] == 1))
        jmask = junction[r]
        if not jmask.any():
            k = int(np.argmin(r))
            rr = np.roll(r, -k)
            arcs = [np.append(rr, rr[0])]
        else:
            idx = np.nonzero(jmask)[0]
            rr = np.roll(r, -idx[0])
            idx = idx - idx[0]
            closed = np.append(rr, rr[0])
            bounds = list(idx) + [len(r)]
            arcs = [closed[bounds[k]:bounds[k + 1] + 1] for k in range(len(bounds) - 1)]
        parts = [simplify_arc(a) for a in arcs]
        ring = np.concatenate([parts[0]] + [p[1:] for p in parts[1:]])
        out_rings[ref] = ring

    # 4) 재조립 + 방향 보정 + 작은 고립 섬 제거
    v_out = 0
    dropped_islands = 0
    result: dict[str, list[Polygon]] = {}
    for code, polys in regions.items():
        new_polys: list[tuple[float, Polygon]] = []
        for pi, poly in enumerate(polys):
            ext_ids = out_rings[(code, pi, 0)]
            ext = _ids_to_ring(ext_ids, xy)
            if ext is None:
                continue
            area = _area_m2(ext)
            if isolated[(code, pi, 0)] and area < min_island_m2:
                dropped_islands += 1
                continue
            if _signed_area(ext) > 0:
                ext = ext[::-1]
            rings = [ext]
            for ri in range(1, len(poly)):
                h = _ids_to_ring(out_rings[(code, pi, ri)], xy)
                if h is None:
                    continue
                if _signed_area(h) < 0:
                    h = h[::-1]
                rings.append(h)
            new_polys.append((area, rings))
        if not new_polys:  # 모든 조각이 작은 섬이면 가장 큰 원본 조각을 살린다
            biggest = max(polys, key=lambda p: _area_m2(p[0]))
            new_polys = [(_area_m2(biggest[0]), [_round_ring(biggest[0])])]
        new_polys.sort(key=lambda t: -t[0])
        result[code] = [rings for _, rings in new_polys]
        v_out += sum(len(r) for _, rings in new_polys for r in rings)
    stats = {"vertices_snapped": n_pts, "vertices_out": v_out, "unique_arcs": len(simplified),
             "dropped_islands": dropped_islands}
    return result, stats


def _ids_to_ring(ids: np.ndarray, xy: np.ndarray) -> Ring | None:
    pts = np.round(xy[ids], OUT_DECIMALS)
    ring: Ring = []
    prev = None
    for x, y in pts.tolist():
        p = (x, y)
        if p != prev:
            ring.append(p)
            prev = p
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring = ring[:-1]
    if len(set(ring)) < 3:
        return None
    ring.append(ring[0])
    return ring


def _round_ring(ring: Ring) -> Ring:
    return [(round(x, OUT_DECIMALS), round(y, OUT_DECIMALS)) for x, y in ring]


# ─────────────────────────────────────────────────────────────────────────────
# 공개 API
# ─────────────────────────────────────────────────────────────────────────────
def build_region_geojson(region_lookup: dict[tuple[str, str], str],
                         region_names: dict[str, str]) -> dict:
    """region_lookup: (시도명, 시군구명) → region_code. 반환: {"geojson":…, "meta":…}"""
    raw = json.loads(paths.F_GEOJSON.read_text(encoding="utf-8"))
    features = raw["features"]
    groups: dict[str, list[dict]] = defaultdict(list)
    unmatched: list[str] = []
    mapping_rows = []
    for f in features:
        code, name = f["properties"]["code"], f["properties"]["name"]
        sido, sgg = normalize_feature_name(code, name)
        rc = region_lookup.get((sido, sgg))
        mapping_rows.append({"geo_code": code, "geo_name": name, "sido_name": sido, "sigungu_name": sgg,
                             "region_code": rc})
        if rc is None:
            unmatched.append(f"{code} {name} → {sido} {sgg}")
            continue
        groups[rc].append(f)

    regions: dict[str, list[Polygon]] = {}
    dissolved, dissolve_fallback = [], []
    v_in = 0
    for rc, feats in groups.items():
        polys: list[Polygon] = []
        for f in feats:
            for poly in f["geometry"]["coordinates"]:
                v_in += sum(len(r) for r in poly)
                snapped = [_snap_ring(r) for r in poly]
                snapped = [r for r in snapped if len(r) >= 4]
                if snapped:
                    polys.append(snapped)
        if len(feats) > 1:
            merged = _dissolve(polys)
            if merged is None:
                dissolve_fallback.append(rc)
            else:
                polys = merged
                dissolved.append(rc)
        regions[rc] = polys

    simplified, stats = _simplify_regions(regions, TOLERANCE_M, MIN_ISLAND_M2)
    out_features = []
    label_points = {}
    for rc in sorted(simplified):
        polys = simplified[rc]
        coords = [[[list(p) for p in ring] for ring in poly] for poly in polys]
        out_features.append({
            "type": "Feature",
            "id": rc,
            "properties": {"region_code": rc, "name": region_names.get(rc, rc)},
            "geometry": {"type": "MultiPolygon", "coordinates": coords},
        })
        ext = np.asarray(polys[0][0][:-1])
        label_points[rc] = [float(ext[:, 0].mean()), float(ext[:, 1].mean())]
    covered = set(simplified)
    meta = {
        "algo": ALGO_VERSION,
        "source_features": len(features),
        "regions": len(covered),
        "expected_regions": len(set(region_lookup.values())),
        "missing_regions": sorted(set(region_lookup.values()) - covered),
        "unmatched_features": unmatched,
        "dissolved_regions": sorted(dissolved),
        "dissolve_fallback": sorted(dissolve_fallback),
        "vertices_in": v_in,
        **stats,
        "label_points": label_points,
        "mapping": mapping_rows,
    }
    return {"geojson": {"type": "FeatureCollection", "features": out_features}, "meta": meta}


def load_region_geojson(region_lookup: dict[tuple[str, str], str],
                        region_names: dict[str, str]) -> dict:
    """디스크 캐시(.cache/)를 거쳐 단순화 GeoJSON을 돌려준다. 원본·규칙이 바뀌면 캐시 키가 바뀐다."""
    src = paths.F_GEOJSON
    st_ = src.stat()
    sig = json.dumps([ALGO_VERSION, st_.st_size, int(st_.st_mtime), TOLERANCE_M, MIN_ISLAND_M2,
                      SNAP_DECIMALS, OUT_DECIMALS, sorted((f"{k[0]}|{k[1]}", v) for k, v in region_lookup.items()),
                      sorted(region_names.items())], ensure_ascii=False)
    key = hashlib.sha1(sig.encode("utf-8")).hexdigest()[:12]
    cache_file = paths.CACHE_DIR / f"sigungu229_{key}.json"
    if cache_file.exists():
        try:
            return json.loads(cache_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    result = build_region_geojson(region_lookup, region_names)
    try:
        paths.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    except OSError:
        pass
    return result
