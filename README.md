# GDP–GNI–FDI Country Summary Toolkit

Ez a projekt egy egyszerű, de informatív elemző eszköz, amely az Eurostat adatai alapján mutatja meg országok gazdasági teljesítményét és jövedelmi szerkezetét.

A cél nem pusztán a GDP növekedésének vizsgálata, hanem annak megértése is, hogy a megtermelt jövedelem mekkora része marad az adott országban.

---

## Mit mér a rendszer?

Az eszköz két dimenzióban vizsgálja a gazdaságot:

### 1. Gazdasági teljesítmény
- **GDP (nominális)** – pénzben mért növekedés  
- **GDP (reál)** – inflációtól tisztított növekedés  

### 2. Jövedelmi szerkezet
- **GNI (nominális)** – az országban maradó jövedelem  
- **GNI/GDP arány** – a belföldön maradó rész  
- **Kiáramlás (GDP - GNI)** – külföldre kerülő jövedelem  

---

## Fájlok

### Python script
```

hu_gdp_gni_fdi_sim_v3_4.py

```

Funkciók:
- Eurostat adatok letöltése (cache-eléssel)
- nominális és reál GDP külön kezelése
- GNI számítás
- CSV export

---

### Batch script (terminál + HTML)
```

country_summary_batch_v3_color_html.sh

```

Funkciók:
- több ország összehasonlítása
- színezett terminál output
- opcionális HTML riport (Sakura CSS)

---

## Telepítés

Nincs szükség külön telepítésre, csak:

- Python 3
- internetkapcsolat (Eurostat API miatt)

---

## Használat

### 1. Python script futtatása

```bash
python3 hu_gdp_gni_fdi_sim_v3_4.py --country HU
```

Évszűréssel:

```bash
python3 hu_gdp_gni_fdi_sim_v3_4.py --country HU --start-year 2010 --end-year 2024
```

CSV export:

```bash
python3 hu_gdp_gni_fdi_sim_v3_4.py --country HU --export hu.csv
```

---

### 2. Batch script futtatása

```bash
chmod +x country_summary_batch_v3_color_html.sh
./country_summary_batch_v3_color_html.sh --start-year 2020 --end-year 2024 HU PL CZ
```

---

### 3. HTML riport generálása

```bash
./country_summary_batch_v3_color_html.sh \
  --start-year 2020 \
  --end-year 2024 \
  --html report.html \
  HU PL CZ
```

---

## Kimenet értelmezése

### Oszlopok

| Oszlop       | Jelentés                             |
| ------------ | ------------------------------------ |
| GDP nom.     | nominális GDP változás               |
| GDP reál     | inflációtól tisztított növekedés     |
| GNI nom.     | belföldön maradó jövedelem változása |
| Bent maradt  | GNI / GDP arány                      |
| Kiáramlás    | GDP - GNI (arányosan)                |
| Δ millió €   | kiáramlás abszolút változása         |
| Jöv. helyzet | jövedelmi arány változása            |

---

## Színezés (terminál és HTML)

| Állapot             | Jelentés                      |
| ------------------- | ----------------------------- |
| **zöld (javult)**   | nagyobb arány marad belföldön |
| **sárga (stabil)**  | nincs érdemi változás         |
| **piros (romlott)** | nőtt a kiáramlás aránya       |

---

## Fontos megjegyzések

* A GDP növekedés lehet magas nominálisan, miközben reál értelemben gyenge.
* A GNI/GDP arány a jövedelmi szerkezet egyik kulcsmutatója.
* A „kiáramlás” itt **nettó jövedelemkiáramlás**, nem klasszikus FDI statisztika.

---

## Adatforrás

Eurostat API:

```
https://ec.europa.eu/eurostat/api/
```

Használt datasetek:

* `nama_10_gdp`
* `nasa_10_nf_tr`

---

## Miért hasznos?

Az eszköz segít megválaszolni például:

* Nőtt-e a gazdaság reál értelemben?
* A növekedésből mennyi maradt az országban?
* Javult vagy romlott a jövedelmi szerkezet?

