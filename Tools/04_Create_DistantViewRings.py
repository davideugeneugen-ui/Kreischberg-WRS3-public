import json
import math
import os

import unreal


PLUGIN_NAME = "Kreischberg_1zu1"
PLUGIN_DIR = os.path.join(
    unreal.Paths.project_plugins_dir(),
    "WRS_Extern",
    PLUGIN_NAME,
)
SOURCE_DIR = os.path.join(PLUGIN_DIR, "Import", "GeneratedDistantRings")
REPORT_PATH = os.path.join(PLUGIN_DIR, "Reports", "04_distant_view_rings.json")
DESTINATION_PATH = f"/{PLUGIN_NAME}/Content/04_DistantView"
ANGULAR_SEGMENTS = 64
RADIAL_SEGMENTS = 8
METERS_PER_LANDSCAPE_HALF_EXTENT = 5120.0
RING_DEFINITIONS = (
    {
        "name": "SM_Kreischberg_DistantRing_Near",
        "inner_factor": 1.02,
        "outer_factor": 1.65,
        "height_min_m": 180.0,
        "height_max_m": 950.0,
        "phase": 0.61,
        "materials": ("NearForest", "NearRidge", "NearRock"),
        "colors": ((0.08, 0.18, 0.12), (0.12, 0.24, 0.18), (0.28, 0.32, 0.30)),
    },
    {
        "name": "SM_Kreischberg_DistantRing_Far",
        "inner_factor": 1.65,
        "outer_factor": 3.20,
        "height_min_m": 450.0,
        "height_max_m": 1850.0,
        "phase": 1.87,
        "materials": ("FarForest", "FarRidge", "FarRock"),
        "colors": ((0.12, 0.20, 0.24), (0.20, 0.28, 0.34), (0.36, 0.42, 0.48)),
    },
)


def fail(message):
    raise RuntimeError(message)


def ridge_height(theta, phase, height_min_m, height_max_m, radial_fraction):
    broad = 0.5 + 0.26 * math.sin(3.0 * theta + phase)
    medium = 0.16 * math.sin(7.0 * theta - phase * 0.7)
    fine = 0.08 * math.sin(13.0 * theta + phase * 1.4)
    profile = max(0.0, min(1.0, broad + medium + fine))
    radial_shape = 0.76 + 0.24 * math.sin(math.pi * radial_fraction)
    return (height_min_m + profile * (height_max_m - height_min_m)) * radial_shape


def write_ring_obj(definition, world_units_per_meter):
    os.makedirs(SOURCE_DIR, exist_ok=True)
    obj_path = os.path.join(SOURCE_DIR, definition["name"] + ".obj")
    mtl_name = definition["name"] + ".mtl"
    mtl_path = os.path.join(SOURCE_DIR, mtl_name)

    with open(mtl_path, "w", encoding="ascii", newline="\n") as mtl:
        for material_name, color in zip(definition["materials"], definition["colors"]):
            mtl.write(f"newmtl {material_name}\n")
            mtl.write("Ka 0.03 0.04 0.05\n")
            mtl.write("Kd {:.4f} {:.4f} {:.4f}\n".format(*color))
            mtl.write("Ks 0.0 0.0 0.0\n")
            mtl.write("d 1.0\n")
            mtl.write("illum 1\n\n")

    vertices = []
    for radial_index in range(RADIAL_SEGMENTS + 1):
        fraction = radial_index / RADIAL_SEGMENTS
        radius_m = METERS_PER_LANDSCAPE_HALF_EXTENT * (
            definition["inner_factor"]
            + (definition["outer_factor"] - definition["inner_factor"]) * fraction
        )
        for angular_index in range(ANGULAR_SEGMENTS):
            theta = math.tau * angular_index / ANGULAR_SEGMENTS
            height_m = ridge_height(
                theta,
                definition["phase"],
                definition["height_min_m"],
                definition["height_max_m"],
                fraction,
            )
            vertices.append((
                radius_m * world_units_per_meter * math.cos(theta),
                radius_m * world_units_per_meter * math.sin(theta),
                height_m * world_units_per_meter,
            ))

    with open(obj_path, "w", encoding="ascii", newline="\n") as obj:
        obj.write(f"mtllib {mtl_name}\n")
        for x, y, z in vertices:
            obj.write(f"v {x:.3f} {y:.3f} {z:.3f}\n")

        material_band = len(definition["materials"])
        for band in range(material_band):
            obj.write(f"usemtl {definition['materials'][band]}\n")
            start = round(band * RADIAL_SEGMENTS / material_band)
            end = round((band + 1) * RADIAL_SEGMENTS / material_band)
            for radial_index in range(start, end):
                inner_row = radial_index * ANGULAR_SEGMENTS
                outer_row = (radial_index + 1) * ANGULAR_SEGMENTS
                for angular_index in range(ANGULAR_SEGMENTS):
                    next_index = (angular_index + 1) % ANGULAR_SEGMENTS
                    a = inner_row + angular_index + 1
                    b = outer_row + angular_index + 1
                    c = outer_row + next_index + 1
                    d = inner_row + next_index + 1
                    obj.write(f"f {a} {b} {c}\n")
                    obj.write(f"f {a} {c} {d}\n")

    return obj_path


def import_mesh(obj_path, asset_name):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", obj_path)
    task.set_editor_property("destination_path", DESTINATION_PATH)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", False)
    task.set_editor_property("save", False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])

    mesh_path = f"{DESTINATION_PATH}/{asset_name}"
    mesh = unreal.EditorAssetLibrary.load_asset(mesh_path)
    if mesh is None:
        fail(f"Import fehlgeschlagen: {mesh_path}")
    return mesh, mesh_path


def main():
    if "Kreischberg" not in unreal.EditorLevelLibrary.get_editor_world().get_name():
        fail("Bitte zuerst LV_Kreischberg_WP im Editor öffnen.")

    subsystem = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if subsystem is None:
        fail("EditorActorSubsystem ist nicht verfügbar.")

    landscapes = [
        actor for actor in subsystem.get_all_level_actors()
        if isinstance(actor, unreal.LandscapeProxy)
    ]
    if not landscapes:
        fail("Im geöffneten Level wurde kein LandscapeProxy gefunden.")

    landscape = landscapes[0]
    origin, extent = landscape.get_actor_bounds(False)
    if extent.x <= 0 or extent.y <= 0:
        fail("Landscape-Bounds sind ungültig.")

    world_units_per_meter = extent.x / METERS_PER_LANDSCAPE_HALF_EXTENT
    if not math.isfinite(world_units_per_meter) or world_units_per_meter <= 0:
        fail("Die Skalierung aus Landscape-Bounds konnte nicht bestimmt werden.")

    spawn_z = origin.z - extent.z
    report_rings = []
    actors = []

    for definition in RING_DEFINITIONS:
        obj_path = write_ring_obj(definition, world_units_per_meter)
        mesh, mesh_path = import_mesh(obj_path, definition["name"])
        if mesh.get_num_materials() < len(definition["materials"]):
            fail(
                f"Material-Slots fehlen für {definition['name']}: "
                f"erwartet {len(definition['materials'])}, gefunden {mesh.get_num_materials()}"
            )
        actor = subsystem.spawn_actor_from_object(
            mesh,
            unreal.Vector(origin.x, origin.y, spawn_z),
            unreal.Rotator(0.0, 0.0, 0.0),
        )
        if actor is None:
            for created_actor in actors:
                subsystem.destroy_actor(created_actor)
            fail(f"Actor konnte nicht erzeugt werden: {definition['name']}")

        actor.set_actor_label(definition["name"])
        actor.set_actor_enable_collision(False)
        for component in actor.get_components_by_class(unreal.StaticMeshComponent):
            component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            component.set_generate_overlap_events(False)

        actors.append(actor)
        report_rings.append({
            "asset": mesh_path,
            "actor": actor.get_name(),
            "inner_radius_m": round(METERS_PER_LANDSCAPE_HALF_EXTENT * definition["inner_factor"], 1),
            "outer_radius_m": round(METERS_PER_LANDSCAPE_HALF_EXTENT * definition["outer_factor"], 1),
            "height_range_m": [definition["height_min_m"], definition["height_max_m"]],
            "material_slots": mesh.get_num_materials(),
            "collision": False,
            "source": "stylized_assumption_not_geographic_data",
        })

    report = {
        "status": "UNSAVED_EDITOR_PREVIEW",
        "world": unreal.EditorLevelLibrary.get_editor_world().get_name(),
        "visual_only": True,
        "landscape_asset_modified": False,
        "savegames_modified": False,
        "world_units_per_meter_from_landscape_bounds": world_units_per_meter,
        "rings": report_rings,
        "undo": "Ctrl+Z removes the two spawned actors. Imported meshes remain unsaved assets.",
        "geography_warning": "Die Silhouetten sind stilisierte Platzhalter und stellen keine reale Kreischberg-Topografie dar.",
    }

    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
        handle.write("\n")

    print("CONTROL OK - EDITOR PREVIEW ONLY; NICHT SPEICHERN BIS SICHTPRÜFUNG")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
