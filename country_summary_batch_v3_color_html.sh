#!/usr/bin/env bash
set -euo pipefail

# country_summary_batch_v3_color_html.sh
#
# Összefoglaló a hu_gdp_gni_fdi_sim_v3_4.py exportjára építve.
# Külön mutatja a nominális és reál GDP-változást.
# Színezett terminálkimenet + opcionális HTML export Sakura CSS-sel.
#
# HASZNÁLAT:
#   chmod +x country_summary_batch_v3_color_html.sh
#   ./country_summary_batch_v3_color_html.sh --start-year 2020 --end-year 2024 HU PL CZ
#   ./country_summary_batch_v3_color_html.sh --start-year 2020 --end-year 2024 --html report.html HU PL CZ
#   ./country_summary_batch_v3_color_html.sh --script ./hu_gdp_gni_fdi_sim_v3_4.py --start-year 2000 --end-year 2024 --html eu.html HU PL CZ
#
# HTML CSS:
#   Sakura CSS CDN:
#   https://cdn.jsdelivr.net/npm/sakura.css/css/sakura.css

SIM_SCRIPT="./hu_gdp_gni_fdi_sim_v3_4.py"
START_YEAR=""
END_YEAR=""
HTML_OUT=""

usage() {
  cat <<'EOF'
Használat:
  ./country_summary_batch_v3_color_html.sh --start-year 2020 --end-year 2024 HU PL
  ./country_summary_batch_v3_color_html.sh --start-year 2020 --end-year 2024 --html report.html HU PL CZ
  ./country_summary_batch_v3_color_html.sh --script ./hu_gdp_gni_fdi_sim_v3_4.py --start-year 2000 --end-year 2024 --html eu.html HU PL CZ

Kimenet:
  - terminálon színezett táblázat
  - opcionálisan HTML összefoglaló Sakura CSS-sel
EOF
}

COUNTRIES=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --script)
      SIM_SCRIPT="$2"
      shift 2
      ;;
    --start-year)
      START_YEAR="$2"
      shift 2
      ;;
    --end-year)
      END_YEAR="$2"
      shift 2
      ;;
    --html)
      HTML_OUT="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    --)
      shift
      while [[ $# -gt 0 ]]; do
        COUNTRIES+=("$1")
        shift
      done
      ;;
    -*)
      echo "Ismeretlen opció: $1" >&2
      usage
      exit 1
      ;;
    *)
      COUNTRIES+=("$1")
      shift
      ;;
  esac
done

if [[ -z "$START_YEAR" || -z "$END_YEAR" ]]; then
  echo "Hiba: add meg a --start-year és --end-year értékeket." >&2
  exit 1
fi

if [[ ${#COUNTRIES[@]} -lt 2 ]]; then
  echo "Hiba: legalább két országkódot adj meg." >&2
  exit 1
fi

if [[ ! -f "$SIM_SCRIPT" ]]; then
  echo "Hiba: a szimulációs fájl nem található: $SIM_SCRIPT" >&2
  exit 1
fi

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

RESULTS_CSV="$TMP_DIR/results.csv"
{
  echo "country,start_year,end_year,gdp_nominal_growth_pct,gdp_real_growth_pct,gni_nominal_growth_pct,gni_gdp_start_pct,gni_gdp_end_pct,outflow_start_pct,outflow_end_pct,outflow_change_pp,outflow_change_meur,assessment"
} > "$RESULTS_CSV"

for COUNTRY in "${COUNTRIES[@]}"; do
  OUT_CSV="$TMP_DIR/${COUNTRY}.csv"

  python3 "$SIM_SCRIPT" \
    --country "$COUNTRY" \
    --start-year "$START_YEAR" \
    --end-year "$END_YEAR" \
    --export "$OUT_CSV" \
    >/dev/null

  python3 - "$COUNTRY" "$OUT_CSV" "$RESULTS_CSV" <<'PY'
import csv
import math
import sys

country = sys.argv[1]
infile = sys.argv[2]
results_csv = sys.argv[3]

with open(infile, newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

if len(rows) < 2:
    raise SystemExit(f"Nincs elég adat ehhez az országhoz: {country}")

first = rows[0]
last = rows[-1]

def f(row, key):
    return float(row[key])

def growth_pct(a, b):
    if a == 0:
        return math.nan
    return (b / a - 1.0) * 100.0

gdp_nom0 = f(first, "actual_gdp_nominal_million_eur")
gdp_nom1 = f(last, "actual_gdp_nominal_million_eur")
gdp_real0 = f(first, "actual_gdp_real_million_eur")
gdp_real1 = f(last, "actual_gdp_real_million_eur")
gni_nom0 = f(first, "actual_gni_nominal_million_eur")
gni_nom1 = f(last, "actual_gni_nominal_million_eur")
out0 = f(first, "actual_outflow_million_eur")
out1 = f(last, "actual_outflow_million_eur")

ratio0 = f(first, "gni_gdp_ratio_pct")
ratio1 = f(last, "gni_gdp_ratio_pct")

outflow_pct0 = 100.0 - ratio0
outflow_pct1 = 100.0 - ratio1
outflow_change_pp = outflow_pct1 - outflow_pct0
outflow_change_meur = out1 - out0
ratio_change = ratio1 - ratio0

if ratio_change > 0.5:
    assessment = "javult"
elif ratio_change < -0.5:
    assessment = "romlott"
else:
    assessment = "stabil"

with open(results_csv, "a", newline="", encoding="utf-8") as fcsv:
    w = csv.writer(fcsv)
    w.writerow([
        country,
        int(first["year"]),
        int(last["year"]),
        growth_pct(gdp_nom0, gdp_nom1),
        growth_pct(gdp_real0, gdp_real1),
        growth_pct(gni_nom0, gni_nom1),
        ratio0,
        ratio1,
        outflow_pct0,
        outflow_pct1,
        outflow_change_pp,
        outflow_change_meur,
        assessment,
    ])
PY
done

python3 - "$RESULTS_CSV" "$HTML_OUT" <<'PY'
import csv
import html
import math
import os
import sys

path = sys.argv[1]
html_out = sys.argv[2]

def supports_color() -> bool:
    return sys.stdout.isatty() and os.environ.get("TERM", "") != "dumb"

USE_COLOR = supports_color()
GREEN = "\033[32m" if USE_COLOR else ""
YELLOW = "\033[33m" if USE_COLOR else ""
RED = "\033[31m" if USE_COLOR else ""
RESET = "\033[0m" if USE_COLOR else ""

def colorize_assessment(text: str) -> str:
    if text == "javult":
        return f"{GREEN}javult{RESET}"
    if text == "romlott":
        return f"{RED}romlott{RESET}"
    return f"{YELLOW}stabil{RESET}"

def fmt_pct(x, width=8):
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if math.isnan(x) or math.isinf(x):
        return "n/a"
    return f"{x:>{width}.1f}%"

def fmt_pp(x, width=6):
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if math.isnan(x) or math.isinf(x):
        return "n/a"
    sign = "+" if x >= 0 else ""
    return f"{sign}{x:>{width}.1f} pp"

def fmt_meur(x, width=10):
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if math.isnan(x) or math.isinf(x):
        return "n/a"
    sign = "+" if x >= 0 else ""
    return f"{sign}{x:>{width},.0f}".replace(",", " ")

def fmt_pct_plain(x):
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if math.isnan(x) or math.isinf(x):
        return "n/a"
    return f"{x:.1f}%"

def fmt_pp_plain(x):
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if math.isnan(x) or math.isinf(x):
        return "n/a"
    sign = "+" if x >= 0 else ""
    return f"{sign}{x:.1f} pp"

def fmt_meur_plain(x):
    try:
        x = float(x)
    except Exception:
        return "n/a"
    if math.isnan(x) or math.isinf(x):
        return "n/a"
    sign = "+" if x >= 0 else ""
    return f"{sign}{x:,.0f}".replace(",", " ")

with open(path, newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))

period = f"{rows[0]['start_year']}–{rows[0]['end_year']}"

print()
print(f"ÖSSZEFOGLALÓ {period}")
print("-" * 148)
print(
    f"{'Ország':<8} {'GDP nom.':>10} {'GDP reál':>10} {'GNI nom.':>10} "
    f"{'Bent maradt':>12} {'Bent maradt':>12} "
    f"{'Kiáramlás':>11} {'Kiáramlás':>11} {'Változás':>10} "
    f"{'Δ millió €':>12} {'Jöv. helyzet':>16}"
)
print(
    f"{'':<8} {'nőtt':>10} {'változott':>10} {'nőtt':>10} "
    f"{'kezdet':>12} {'vég':>12} "
    f"{'kezdet':>11} {'vég':>11} {'pp':>10} "
    f"{'':>12} {'':>16}"
)
print("-" * 148)

for r in rows:
    assessment = colorize_assessment(r['assessment'])
    print(
        f"{r['country']:<8} "
        f"{fmt_pct(r['gdp_nominal_growth_pct']):>10} "
        f"{fmt_pct(r['gdp_real_growth_pct']):>10} "
        f"{fmt_pct(r['gni_nominal_growth_pct']):>10} "
        f"{fmt_pct(r['gni_gdp_start_pct'], 10):>12} "
        f"{fmt_pct(r['gni_gdp_end_pct'], 10):>12} "
        f"{fmt_pct(r['outflow_start_pct'], 9):>11} "
        f"{fmt_pct(r['outflow_end_pct'], 9):>11} "
        f"{fmt_pp(r['outflow_change_pp'], 6):>10} "
        f"{fmt_meur(r['outflow_change_meur'], 10):>12} "
        f"{assessment:>16}"
    )

print("-" * 148)
print("GDP nom. = nominális GDP változás.")
print("GDP reál = reál GDP változás (láncolt volumenérték).")
print("Bent maradt = GNI/GDP arány.")
print("Kiáramlás = GDP - GNI, a GDP arányában.")
print("Jöv. helyzet = változott-e a belföldön maradó jövedelem aránya.")
print()

if html_out:
    def assessment_class(value: str) -> str:
        return {
            "javult": "good",
            "romlott": "bad",
        }.get(value, "neutral")

    html_rows = []
    for r in rows:
        html_rows.append(f"""
        <tr>
          <td>{html.escape(r['country'])}</td>
          <td>{html.escape(fmt_pct_plain(r['gdp_nominal_growth_pct']))}</td>
          <td>{html.escape(fmt_pct_plain(r['gdp_real_growth_pct']))}</td>
          <td>{html.escape(fmt_pct_plain(r['gni_nominal_growth_pct']))}</td>
          <td>{html.escape(fmt_pct_plain(r['gni_gdp_start_pct']))}</td>
          <td>{html.escape(fmt_pct_plain(r['gni_gdp_end_pct']))}</td>
          <td>{html.escape(fmt_pct_plain(r['outflow_start_pct']))}</td>
          <td>{html.escape(fmt_pct_plain(r['outflow_end_pct']))}</td>
          <td>{html.escape(fmt_pp_plain(r['outflow_change_pp']))}</td>
          <td>{html.escape(fmt_meur_plain(r['outflow_change_meur']))}</td>
          <td><strong class="{assessment_class(r['assessment'])}">{html.escape(r['assessment'])}</strong></td>
        </tr>
        """)

    doc = f"""<!doctype html>
<html lang="hu">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Összefoglaló {html.escape(period)}</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/sakura.css/css/sakura.css" type="text/css">
  <style>
    :root {{
      --good: #1b7f3b;
      --bad: #b42318;
      --neutral: #8a6d1d;
    }}
    table {{
      font-size: 0.95rem;
      display: table;
      overflow-x: auto;
      width: 100%;
    }}
    .good {{ color: var(--good); }}
    .bad {{ color: var(--bad); }}
    .neutral {{ color: var(--neutral); }}
    .meta {{
      margin: 1rem 0 2rem;
      padding: 1rem;
      border: 1px solid #ddd;
      border-radius: 6px;
    }}
    small, .note {{
      opacity: 0.85;
    }}
    code {{
      white-space: nowrap;
    }}
  </style>
</head>
<body>
  <header>
    <h1>Összefoglaló {html.escape(period)}</h1>
    <p>A táblázat országonként mutatja a nominális és reál GDP-változást, a nominális GNI-változást, a belföldön maradó jövedelem arányát, valamint a GDP–GNI rés változását.</p>
  </header>

  <section class="meta">
    <p><strong>Bent maradt</strong> = GNI/GDP arány.</p>
    <p><strong>Kiáramlás</strong> = GDP - GNI, a GDP arányában.</p>
    <p><strong>Jöv. helyzet</strong> = változott-e a belföldön maradó jövedelem aránya.</p>
    <p class="note">A HTML a Sakura classless CSS frameworköt használja jsDelivr CDN-ről.</p>
  </section>

  <table>
    <thead>
      <tr>
        <th>Ország</th>
        <th>GDP nom.</th>
        <th>GDP reál</th>
        <th>GNI nom.</th>
        <th>Bent maradt<br>kezdet</th>
        <th>Bent maradt<br>vég</th>
        <th>Kiáramlás<br>kezdet</th>
        <th>Kiáramlás<br>vég</th>
        <th>Változás</th>
        <th>Δ millió €</th>
        <th>Jöv. helyzet</th>
      </tr>
    </thead>
    <tbody>
      {''.join(html_rows)}
    </tbody>
  </table>

  <footer>
    <p><small>Forrás: <code>hu_gdp_gni_fdi_sim_v3_4.py</code> által lekért és exportált Eurostat adatok.</small></p>
  </footer>
</body>
</html>
"""
    with open(html_out, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"HTML export kész: {html_out}")
PY
