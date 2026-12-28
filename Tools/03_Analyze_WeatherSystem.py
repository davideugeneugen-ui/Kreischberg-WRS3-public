import json
import os
import unreal


PLUGIN_DIR = os.path.join(
    unreal.Paths.project_plugins_dir(),
    "WRS_Extern",
    "Kreischberg_1zu1",
)
REPORT = os.path.join(PLUGIN_DIR, "Reports", "03_weather_system.json")
TARGET_LEVEL = "/Kreischberg_1zu1/Content/01_Level/LV_Kreischberg_WP"


def actor_record(actor):
    cls = actor.get_class()
    return {
        "name": actor.get_name(),
        "class": cls.get_name(),
        "full_class": cls.get_full_name(),
        "location": [actor.get_actor_location().x,
                     actor.get_actor_location().y,
                     actor.get_actor_location().z],
    }


def main():
    actor_subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if actor_subsystem is None:
        raise RuntimeError("EditorActorSubsystem ist nicht verfügbar")

    actors = actor_subsystem.get_all_level_actors()
    records = [actor_record(actor) for actor in actors]

    snow_system = [r for r in records if "SnowSystem" in r["full_class"] or "SnowSystem" in r["class"]]
    rw_manager = [r for r in records if "RWManager" in r["full_class"] or "RWManager" in r["class"]]
    weather = [r for r in records if "Weather" in r["full_class"] or "Weather" in r["class"]]
    sky = [
        r for r in records
        if any(token in r["full_class"] or token in r["class"]
               for token in ("Sky", "Atmosphere"))
    ]

    report = {
        "status": "DIAGNOSTIC_ONLY",
        "target_level": TARGET_LEVEL,
        "opened_world": unreal.EditorLevelLibrary.get_editor_world().get_name(),
        "actor_count": len(records),
        "snow_system_actors": snow_system,
        "rw_manager_actors": rw_manager,
        "weather_actors": weather,
        "sky_actors": sky,
        "checks": {
            "snow_system_found": bool(snow_system),
            "rw_manager_found": bool(rw_manager),
            "weather_actor_found": bool(weather),
            "sky_actor_found": bool(sky),
        },
        "limitations": [
            "Dieses Skript liest keine Wetter-Savegame-Werte und löst keinen Schneefall aus.",
            "Das SDK-Sample-Savegame ist kein Beleg für den Zustand der Kreischberg-Map.",
            "RVT- und Landscape-Material-Verbindungen müssen im Editor separat kontrolliert werden.",
        ],
        "modified_assets": [],
        "savegames_modified": False,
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
