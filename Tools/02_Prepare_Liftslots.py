import csv
import json
import os
import unreal


PLUGIN_ROOT = "/Kreischberg_1zu1"
PLUGIN_DIR = os.path.join(
    unreal.Paths.project_plugins_dir(),
    "WRS_Extern",
    "Kreischberg_1zu1",
)
LIFT_CSV = os.path.join(PLUGIN_DIR, "Data", "Liftslots.csv")
PISTE_CSV = os.path.join(PLUGIN_DIR, "Data", "Pisten.csv")
REPORT = os.path.join(PLUGIN_DIR, "Reports", "02_liftslots_and_pistes.json")


def read_csv(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def fail(message):
    raise RuntimeError(message)


def main():
    lifts = read_csv(LIFT_CSV)
    pistes = read_csv(PISTE_CSV)

    names = [row["SlotName"] for row in lifts]
    if len(lifts) != 13:
        fail(f"Erwarte 13 Liftslots, gefunden: {len(lifts)}")
    if len(names) != len(set(names)):
        fail("Doppelte Liftslot-Namen gefunden")

    if any(row["SlotName"] == "Kreischberg_10er_Sektion_I" for row in lifts) is False:
        fail("Kreischberg_10er_Sektion_I fehlt")
    if any(row["SlotName"] == "Kreischberg_10er_Sektion_II" for row in lifts) is False:
        fail("Kreischberg_10er_Sektion_II fehlt")
    if "6a" in [row["Piste"] for row in pistes]:
        fail("Piste 6a ist nicht erlaubt")

    report = {
        "status": "CONTROL_OK_SOURCE_PENDING",
        "lift_count": len(lifts),
        "lift_slot_names": names,
        "piste_count": len(pistes),
        "numbered_pistes": len([row for row in pistes if row["Piste"][0].isdigit()]),
        "experience_routes": len([row for row in pistes if not row["Piste"][0].isdigit()]),
        "known_constraints": {
            "no_savegame_edits": True,
            "garage_station": "Mittelstation",
            "source_policy": "Keine erfundenen Geodaten",
        },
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
