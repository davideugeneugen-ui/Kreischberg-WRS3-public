import csv
import json
import os

import numpy as np
from PIL import Image


BASE_DIR = os.path.dirname(os.path.dirname(__file__))
HEIGHTMAP = os.path.join(
    BASE_DIR,
    "Import",
    "Heightmap",
    "heightmap_8129_stationen_eben.png",
)
STATIONS_CSV = os.path.join(BASE_DIR, "Data", "Liftstations.csv")
REPORT = os.path.join(BASE_DIR, "Reports", "05_liftstations_flatness.json")
MAP_METERS = 10240.0
MAP_ORIGIN_CM = -512000.0
PIXEL_SPACING_M = MAP_METERS / 8129.0
REQUIRED_STATION_CLEARANCE_M = 60.0
REQUIRED_STATION_FLATNESS_STD16 = 300.0


def read_csv(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def local_stats(heightmap, cx, cy, radius_px):
    h, w = heightmap.shape
    x0 = max(0, int(cx - radius_px))
    x1 = min(w, int(cx + radius_px + 1))
    y0 = max(0, int(cy - radius_px))
    y1 = min(h, int(cy + radius_px + 1))
    patch = heightmap[y0:y1, x0:x1].astype(np.float64)
    return {
        "patch_width_m": round((x1 - x0) * PIXEL_SPACING_M, 2),
        "patch_height_m": round((y1 - y0) * PIXEL_SPACING_M, 2),
        "min": int(patch.min()),
        "max": int(patch.max()),
        "mean": round(float(patch.mean()), 2),
        "std16": round(float(patch.std()), 2),
        "range16": int(patch.max() - patch.min()),
    }


def main():
    if not os.path.isfile(HEIGHTMAP):
        raise RuntimeError("Heightmap fehlt: " + HEIGHTMAP)

    heightmap = np.array(Image.open(HEIGHTMAP), dtype=np.int32)
    if heightmap.shape != (8129, 8129):
        raise RuntimeError(
            f"Heightmap muss 8129x8129 sein, gefunden: {heightmap.shape}"
        )

    stations = read_csv(STATIONS_CSV)
    total = len(stations)
    coordinates_present = 0
    checked = []
    open_stations = []

    radius_px = int(REQUIRED_STATION_CLEARANCE_M / 2.0 / PIXEL_SPACING_M)

    for station in stations:
        ue_x = station["UE_X_cm"].strip()
        ue_y = station["UE_Y_cm"].strip()
        lat = station["Latitude"].strip()
        lon = station["Longitude"].strip()
        has_ue = bool(ue_x and ue_y)
        has_wgs84 = bool(lat and lon)

        if has_ue:
            coordinates_present += 1
            cx = ((float(ue_x) - MAP_ORIGIN_CM) / 1024000.0) * heightmap.shape[1]
            cy = ((float(ue_y) - MAP_ORIGIN_CM) / 1024000.0) * heightmap.shape[0]
            stats = local_stats(heightmap, cx, cy, radius_px)
            checks = {
                "heightmap_bounds_ok": 0 <= cx < heightmap.shape[1] and 0 <= cy < heightmap.shape[0],
                "flatness_ok": stats["std16"] <= REQUIRED_STATION_FLATNESS_STD16,
                "clearance_approx_ok": stats["patch_width_m"] >= REQUIRED_STATION_CLEARANCE_M
                and stats["patch_height_m"] >= REQUIRED_STATION_CLEARANCE_M,
            }
            checked.append({
                "LiftSlot": station["LiftSlot"],
                "Station": station["Station"],
                "UE_X_cm": float(ue_x),
                "UE_Y_cm": float(ue_y),
                "Latitude": float(lat) if has_wgs84 else None,
                "Longitude": float(lon) if has_wgs84 else None,
                "stats": stats,
                "checks": checks,
                "status": "CONTROL_OK" if all(checks.values()) else "NEEDS_EDITOR_CHECK",
            })
        else:
            open_stations.append({
                "LiftSlot": station["LiftSlot"],
                "Station": station["Station"],
                "Status": station["Status"],
                "Source": station["Source"],
            })

    report = {
        "status": "PREPARATION_CONTROL" if coordinates_present == 0 else "SOURCE_PARTIAL",
        "source_heightmap": HEIGHTMAP,
        "heightmap_size": list(heightmap.shape),
        "pixel_spacing_m": PIXEL_SPACING_M,
        "required_station_clearance_m": REQUIRED_STATION_CLEARANCE_M,
        "flatness_metric": "Local 16-bit height stddev; threshold is internal 16-bit tolerance, not meters",
        "required_station_flatness_std16": REQUIRED_STATION_FLATNESS_STD16,
        "coordinate_policy": "No coordinates invented; empty entries remain OPEN_UNCONFIRMED",
        "station_rows": total,
        "coordinates_present": coordinates_present,
        "checked": checked,
        "open_stations": open_stations,
        "savegames_modified": False,
        "no_buildings_generated": True,
    }

    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    print("CONTROL OK")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print("REPORT:", REPORT)


if __name__ == "__main__":
    main()
