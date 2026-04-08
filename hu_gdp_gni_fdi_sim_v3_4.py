#!/usr/bin/env python3
"""
hu_gdp_gni_fdi_sim_v3_4.py

Eurostat-alapú GDP–GNI–FDI szimulátor, országonkénti elemzéssel.

V3.4 újdonságok
- külön kezeli a nominális és a reál GDP-t
- a GNI továbbra is nominális, mert a GDP–GNI rés és a "belföldön maradó rész"
  alapvetően jövedelmi / nominális összehasonlítás
- exportban is külön szerepel:
  - actual_gdp_nominal_million_eur
  - actual_gdp_real_million_eur
  - actual_gni_nominal_million_eur

ADATFORRÁS-LOGIKA
- GDP nominális: nama_10_gdp / unit=CP_MEUR / na_item=B1GQ
- GDP reál:      nama_10_gdp / unit=CLV10_MEUR / na_item=B1GQ
- GNI nominális: nasa_10_nf_tr / unit=CP_MEUR / na_item=B5GQ / sector=S1 / direct=PAID

HASZNÁLAT

Alap futtatás:
    python3 hu_gdp_gni_fdi_sim_v3_4.py --country HU

Évszűrés:
    python3 hu_gdp_gni_fdi_sim_v3_4.py --country HU --start-year 2010 --end-year 2024

CSV export:
    python3 hu_gdp_gni_fdi_sim_v3_4.py --country HU --export hu_results.csv

Grafikon:
    python3 hu_gdp_gni_fdi_sim_v3_4.py --country HU --plot

Debug:
    python3 hu_gdp_gni_fdi_sim_v3_4.py --country HU --refresh-cache --debug

MEGJEGYZÉS
- A reál GDP itt láncolt volumenérték (CLV10_MEUR), nem "aktuális euró".
- A GDP–GNI arány és a kiáramlás továbbra is nominális nézetben értelmezendő.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

GDP_DATASET = "nama_10_gdp"
GNI_DATASET = "nasa_10_nf_tr"

EUROSTAT_BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
CACHE_DIR = Path.home() / ".cache" / "hu_gdp_gni_fdi_sim_v3_4"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


@dataclass
class Record:
    year: int
    gdp_nominal_million_eur: float
    gdp_real_million_eur: float
    gni_nominal_million_eur: float

    @property
    def ratio_pct(self) -> float:
        if self.gdp_nominal_million_eur == 0:
            return 0.0
        return (self.gni_nominal_million_eur / self.gdp_nominal_million_eur) * 100.0

    @property
    def outflow_million_eur(self) -> float:
        return self.gdp_nominal_million_eur - self.gni_nominal_million_eur


def build_url(dataset: str, country: str, unit: str, start_year: int | None, end_year: int | None) -> str:
    params: list[tuple[str, str]] = [
        ("format", "JSON"),
        ("lang", "EN"),
        ("freq", "A"),
        ("unit", unit),
        ("geo", country.upper()),
    ]

    if dataset == GDP_DATASET:
        params.append(("na_item", "B1GQ"))
    elif dataset == GNI_DATASET:
        params.append(("na_item", "B5GQ"))
    else:
        raise ValueError(f"Ismeretlen dataset: {dataset}")

    if start_year is not None:
        params.append(("sinceTimePeriod", str(start_year)))
    if end_year is not None:
        params.append(("untilTimePeriod", str(end_year)))

    return f"{EUROSTAT_BASE}/{dataset}?" + urllib.parse.urlencode(params, doseq=True)


def cache_path(dataset: str, country: str, unit: str, start_year: int | None, end_year: int | None) -> Path:
    suffix = f"{dataset}_{unit}_{country.upper()}_{start_year or 'min'}_{end_year or 'max'}.json"
    return CACHE_DIR / suffix


def download_text(url: str, timeout: int = 30) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; hu_gdp_gni_fdi_sim_v3_4)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read()
        charset = response.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, errors="replace")


def load_json_with_cache(
    dataset: str,
    country: str,
    unit: str,
    start_year: int | None,
    end_year: int | None,
    *,
    refresh_cache: bool,
    offline: bool,
    debug: bool,
) -> dict[str, Any]:
    path = cache_path(dataset, country, unit, start_year, end_year)

    if path.exists() and not refresh_cache:
        if debug:
            print(f"[DEBUG] Cache használatban ({dataset}, {unit}): {path}")
        return json.loads(path.read_text(encoding="utf-8"))

    if offline:
        raise RuntimeError(f"Nincs cache fájl ehhez a lekéréshez: {path}")

    url = build_url(dataset, country, unit, start_year, end_year)
    if debug:
        print(f"[DEBUG] Eurostat URL ({dataset}, {unit}): {url}")

    text = download_text(url)
    data = json.loads(text)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if debug:
        print(f"[DEBUG] Cache mentve ({dataset}, {unit}): {path}")
    return data


def category_order(dim: dict[str, Any]) -> list[str]:
    cat = dim["category"]
    idx = cat["index"]
    if isinstance(idx, list):
        return idx
    return [code for code, _ in sorted(idx.items(), key=lambda kv: kv[1])]


def debug_dims(data: dict[str, Any], label: str) -> None:
    ids = data.get("id", [])
    sizes = data.get("size", [])
    dims = data.get("dimension", {})
    print(f"[DEBUG] {label} ids: {ids}")
    print(f"[DEBUG] {label} sizes: {sizes}")
    print(f"[DEBUG] {label} dimenziók sorrendje:")
    for dim_id in ids:
        try:
            order = category_order(dims[dim_id])
        except Exception:
            order = ["<nem olvasható>"]
        print(f"   {dim_id}: {order}")


def build_value_accessor(data: dict[str, Any]):
    ids = data.get("id", [])
    sizes = data.get("size", [])
    dims = data.get("dimension", {})
    values = data.get("value", [])

    dim_orders: dict[str, list[str]] = {dim_id: category_order(dims[dim_id]) for dim_id in ids}

    multipliers = []
    running = 1
    for size in reversed(sizes):
        multipliers.insert(0, running)
        running *= size

    dim_pos = {dim_id: i for i, dim_id in enumerate(ids)}
    values_dict = values if isinstance(values, dict) else {i: v for i, v in enumerate(values)}

    def get_value_by_codes(code_selector: dict[str, str]) -> float | None:
        selector_idx: dict[str, int] = {}
        for dim_id in ids:
            choices = dim_orders[dim_id]
            if dim_id not in code_selector:
                if len(choices) != 1:
                    raise ValueError(f"A(z) {dim_id} dimenzió többértékű, de nincs explicit kiválasztva.")
                selector_idx[dim_id] = 0
                continue
            code = code_selector[dim_id]
            if code not in choices:
                return None
            selector_idx[dim_id] = choices.index(code)

        linear_index = 0
        for dim_id in ids:
            linear_index += selector_idx[dim_id] * multipliers[dim_pos[dim_id]]

        raw = values_dict.get(str(linear_index)) if isinstance(values, dict) else values_dict.get(linear_index)
        if raw is None:
            return None
        try:
            return float(raw)
        except (TypeError, ValueError):
            return None

    return ids, dim_orders, get_value_by_codes


def extract_gdp_series(data: dict[str, Any], label: str, debug: bool = False) -> dict[int, float]:
    if data.get("class") != "dataset":
        raise ValueError(f"A {label} válasz nem JSON-stat dataset.")

    if debug:
        debug_dims(data, label)

    ids, dim_orders, getter = build_value_accessor(data)
    if "time" not in ids or "na_item" not in ids:
        raise ValueError(f"A {label} datasetből hiányzik a time vagy na_item dimenzió.")
    if "B1GQ" not in dim_orders["na_item"]:
        raise ValueError(f"A {label} dataset nem tartalmazza a B1GQ sort.")

    years = dim_orders["time"]
    series: dict[int, float] = {}
    for year_str in years:
        try:
            year = int(year_str)
        except ValueError:
            continue
        val = getter({"na_item": "B1GQ", "time": year_str})
        if val is not None:
            series[year] = val

    if not series:
        raise ValueError(f"Nem sikerült {label} idősorokat kinyerni.")
    return series


def extract_gni_series(data: dict[str, Any], debug: bool = False) -> dict[int, float]:
    if data.get("class") != "dataset":
        raise ValueError("A GNI-válasz nem JSON-stat dataset.")

    if debug:
        debug_dims(data, "GNI")

    ids, dim_orders, getter = build_value_accessor(data)

    for required in ("time", "na_item", "sector", "direct"):
        if required not in ids:
            raise ValueError(f"A GNI datasetből hiányzik a kötelező dimenzió: {required}")

    years = dim_orders["time"]
    series: dict[int, float] = {}
    for year_str in years:
        try:
            year = int(year_str)
        except ValueError:
            continue
        val = getter({
            "na_item": "B5GQ",
            "sector": "S1",
            "direct": "PAID",
            "time": year_str,
        })
        if val is not None:
            series[year] = val

    if not series:
        raise ValueError("Nem sikerült GNI idősorokat kinyerni a B5GQ/S1/PAID sorból.")
    return series


def join_series(
    gdp_nominal_series: dict[int, float],
    gdp_real_series: dict[int, float],
    gni_nominal_series: dict[int, float],
) -> list[Record]:
    common_years = sorted(set(gdp_nominal_series) & set(gdp_real_series) & set(gni_nominal_series))
    if not common_years:
        raise ValueError("Nincs közös év a nominális GDP, reál GDP és nominális GNI idősorok között.")

    return [
        Record(
            year=year,
            gdp_nominal_million_eur=gdp_nominal_series[year],
            gdp_real_million_eur=gdp_real_series[year],
            gni_nominal_million_eur=gni_nominal_series[year],
        )
        for year in common_years
    ]


def simulate(record: Record, fdi_share: float, replacement: float, residual: float) -> dict[str, float]:
    fdi_part = record.gdp_nominal_million_eur * fdi_share
    domestic = record.gdp_nominal_million_eur - fdi_part
    replaced = fdi_part * replacement

    sim_gdp = domestic + replaced
    sim_outflow = record.outflow_million_eur * replacement * residual
    sim_gni = sim_gdp - sim_outflow

    return {
        "sim_gdp": sim_gdp,
        "sim_gni": sim_gni,
        "sim_outflow": sim_outflow,
    }


def fmt(x: float) -> str:
    return f"{x:,.1f}".replace(",", " ").replace(".", ",")


def growth_pct(a: float, b: float) -> float:
    if a == 0:
        return float("nan")
    return (b / a - 1.0) * 100.0


def export_csv(path: str, rows: list[dict[str, float | int]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "year",
            "actual_gdp_nominal_million_eur",
            "actual_gdp_real_million_eur",
            "actual_gni_nominal_million_eur",
            "actual_outflow_million_eur",
            "gni_gdp_ratio_pct",
            "simulated_gdp_nominal_million_eur",
            "simulated_gni_nominal_million_eur",
            "simulated_outflow_million_eur",
        ])
        for row in rows:
            writer.writerow([
                row["year"],
                row["gdp_nominal"],
                row["gdp_real"],
                row["gni_nominal"],
                row["outflow"],
                row["ratio"],
                row["sim_gdp"],
                row["sim_gni"],
                row["sim_outflow"],
            ])


def maybe_plot(rows: list[dict[str, float | int]], country: str) -> None:
    import matplotlib.pyplot as plt

    years = [int(r["year"]) for r in rows]
    gdp_nominal = [float(r["gdp_nominal"]) for r in rows]
    gdp_real = [float(r["gdp_real"]) for r in rows]
    gni_nominal = [float(r["gni_nominal"]) for r in rows]

    plt.figure(figsize=(11, 6.5))
    plt.plot(years, gdp_nominal, label="Tényleges GDP (nominális)")
    plt.plot(years, gdp_real, label="Tényleges GDP (reál)")
    plt.plot(years, gni_nominal, label="Tényleges GNI (nominális)")
    plt.xlabel("Év")
    plt.ylabel("Millió euró")
    plt.title(f"GDP–GNI idősor ({country.upper()}, Eurostat)")
    plt.legend()
    plt.tight_layout()
    plt.show()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Eurostat-alapú GDP–GNI–FDI szimuláció országonként.")
    p.add_argument("--country", required=True, help="Országkód, pl. HU, PL, IE, DE")
    p.add_argument("--start-year", type=int, default=2000)
    p.add_argument("--end-year", type=int, default=None)
    p.add_argument("--fdi-share", type=float, default=0.40)
    p.add_argument("--replacement", type=float, default=0.35)
    p.add_argument("--residual", type=float, default=0.15)
    p.add_argument("--export", help="CSV export fájl")
    p.add_argument("--plot", action="store_true")
    p.add_argument("--refresh-cache", action="store_true")
    p.add_argument("--offline", action="store_true")
    p.add_argument("--debug", action="store_true")
    return p


def main() -> int:
    args = build_parser().parse_args()

    for name in ("fdi_share", "replacement", "residual"):
        value = getattr(args, name)
        if not (0.0 <= value <= 1.0):
            print(f"Hiba: a(z) {name} értéke 0 és 1 közé essen.", file=sys.stderr)
            return 1

    try:
        gdp_nominal_data = load_json_with_cache(
            GDP_DATASET, args.country, "CP_MEUR", args.start_year, args.end_year,
            refresh_cache=args.refresh_cache, offline=args.offline, debug=args.debug,
        )
        gdp_real_data = load_json_with_cache(
            GDP_DATASET, args.country, "CLV10_MEUR", args.start_year, args.end_year,
            refresh_cache=args.refresh_cache, offline=args.offline, debug=args.debug,
        )
        gni_nominal_data = load_json_with_cache(
            GNI_DATASET, args.country, "CP_MEUR", args.start_year, args.end_year,
            refresh_cache=args.refresh_cache, offline=args.offline, debug=args.debug,
        )

        gdp_nominal_series = extract_gdp_series(gdp_nominal_data, "GDP nominális", debug=args.debug)
        gdp_real_series = extract_gdp_series(gdp_real_data, "GDP reál", debug=args.debug)
        gni_nominal_series = extract_gni_series(gni_nominal_data, debug=args.debug)
        records = join_series(gdp_nominal_series, gdp_real_series, gni_nominal_series)

    except Exception as exc:
        print(f"Hiba az Eurostat adatok feldolgozása közben: {exc}", file=sys.stderr)
        return 1

    rows: list[dict[str, float | int]] = []
    for record in records:
        sim = simulate(record, args.fdi_share, args.replacement, args.residual)
        rows.append({
            "year": record.year,
            "gdp_nominal": record.gdp_nominal_million_eur,
            "gdp_real": record.gdp_real_million_eur,
            "gni_nominal": record.gni_nominal_million_eur,
            "outflow": record.outflow_million_eur,
            "ratio": record.ratio_pct,
            "sim_gdp": sim["sim_gdp"],
            "sim_gni": sim["sim_gni"],
            "sim_outflow": sim["sim_outflow"],
        })

    if not rows:
        print("Nincs megjeleníthető adat.", file=sys.stderr)
        return 1

    first = rows[0]
    last = rows[-1]

    print("=== GDP–GNI–FDI szimuláció V3.4 (nominális + reál GDP) ===")
    print(f"Ország: {args.country.upper()}")
    print(f"Évek: {first['year']}–{last['year']}")
    print("GNI selector: nasa_10_nf_tr / na_item=B5GQ / sector=S1 / direct=PAID")
    print(f"FDI-kötött GDP-rész: {args.fdi_share:.0%}")
    print(f"Hazai pótlási ráta: {args.replacement:.0%}")
    print(f"Maradék kiáramlás a pótlott szerkezetben: {args.residual:.0%}")
    print()

    for row in (first, last):
        print(f"[{row['year']}]")
        print(f"  Tényleges GDP (nominális): {fmt(float(row['gdp_nominal']))} millió euró")
        print(f"  Tényleges GDP (reál):      {fmt(float(row['gdp_real']))} millió euró")
        print(f"  Tényleges GNI (nominális): {fmt(float(row['gni_nominal']))} millió euró")
        print(f"  GNI/GDP arány: {fmt(float(row['ratio']))}%")
        print(f"  Tényleges kiáramlás: {fmt(float(row['outflow']))} millió euró")
        print(f"  Szimulált GDP (nominális): {fmt(float(row['sim_gdp']))} millió euró")
        print(f"  Szimulált GNI (nominális): {fmt(float(row['sim_gni']))} millió euró")
        print()

    print("Időszaki változás:")
    print(f"  GDP növekedés (nominális): {fmt(growth_pct(float(first['gdp_nominal']), float(last['gdp_nominal'])))}%")
    print(f"  GDP növekedés (reál):      {fmt(growth_pct(float(first['gdp_real']), float(last['gdp_real'])))}%")
    print(f"  GNI növekedés (nominális): {fmt(growth_pct(float(first['gni_nominal']), float(last['gni_nominal'])))}%")
    print(f"  Kiáramlás aránya:          {fmt(100.0 - float(first['ratio']))}% -> {fmt(100.0 - float(last['ratio']))}%")

    if args.export:
        export_csv(args.export, rows)
        print(f"CSV export kész: {args.export}")

    if args.plot:
        maybe_plot(rows, args.country)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
