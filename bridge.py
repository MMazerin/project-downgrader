"""Runs inside the editor, once per engine and once more to verify from disk."""
import json
import os
import traceback
import unreal as u

root = os.environ["PD_ROOT"]
stage = os.environ["PD_STAGE"]
assets = u.EditorAssetLibrary
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
report = []


def msg(fr, en):
    return en if os.environ.get("PD_LANG") == "en" else fr


def material_color(mat):
    node = u.MaterialEditingLibrary.get_material_property_input_node(
        mat, u.MaterialProperty.MP_BASE_COLOR)
    check(node and node.get_class().get_name() == "MaterialExpressionConstant3Vector",
          msg("Couleur de base non constante", "Base color is not a constant RGB value"))
    color = node.get_editor_property("constant")
    return [color.r, color.g, color.b]


def slots(mesh):
    return [slot.material_interface.get_path_name().split(".")[0] if slot.material_interface else None
            for slot in mesh.get_editor_property("static_materials")]


def paint(row):
    folder, label = row["path"].rsplit("/", 1)
    mat = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
        label, folder, u.Material, u.MaterialFactoryNew()), label)
    edit = u.MaterialEditingLibrary
    node = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -320, 0)
    node.set_editor_property("constant", u.LinearColor(*row["color"], 1))
    check(edit.connect_material_property(node, "", u.MaterialProperty.MP_BASE_COLOR), label)
    check(assets.save_loaded_asset(mat, False), label)


def file(name):
    return os.path.join(root, name)


def write(name, data):
    with open(file(name), "w", encoding="utf-8") as out:
        json.dump(data, out, ensure_ascii=False, indent=2)


def read(name):
    with open(file(name), encoding="utf-8") as src:
        return json.load(src)


def check(value, context):
    if not value:
        raise RuntimeError(context)
    return value


def xyz(v):
    return [v.x, v.y, v.z]


def snapshot(a):
    r = a.get_actor_rotation()
    mesh = check(a.static_mesh_component.static_mesh, msg("Mesh manquant", "Missing mesh"))
    return dict(label=a.get_actor_label(), mesh=mesh.get_path_name().split(".")[0],
                location=xyz(a.get_actor_location()), scale=xyz(a.get_actor_scale3d()),
                rotation=[r.roll, r.pitch, r.yaw])


def export(path, index):
    if path.endswith(".umap"):
        name = path[:-5]
        check(levels.load_level(name), name)
        items = []
        for a in actors.get_all_level_actors():
            kind = a.get_class().get_name()
            if kind == "StaticMeshActor":
                try:
                    items.append(snapshot(a))
                except Exception as exc:
                    report.append([name, a.get_actor_label(), str(exc)])
            elif kind not in ("WorldSettings", "Brush", "DefaultPhysicsVolume"):
                report.append([name, a.get_actor_label(), kind + msg(" ignoré", " skipped")])
        return dict(path=name, kind="World", actors=items)
    name = path[:-7]
    obj = check(assets.load_asset(name), name)
    kind = obj.get_class().get_name()
    if kind == "Material":
        color = material_color(obj)
        report.append([name, msg("Seule la couleur de base est reprise", "Only base color is transferred")])
        return dict(path=name, kind=kind, color=color)
    ext = {"StaticMesh": ".fbx", "Texture2D": ".tga", "SoundWave": ".wav"}.get(kind)
    check(ext, kind + msg(" non pris en charge", " unsupported"))
    task = u.AssetExportTask()
    task.object = obj
    task.filename = file(str(index) + ext)
    task.automated = True
    task.prompt = False
    if kind == "StaticMesh":
        task.options = u.FbxExportOption()
        task.options.level_of_detail = False
    check(u.Exporter.run_asset_export_task(task) and os.path.getsize(task.filename), name)
    row = dict(path=name, kind=kind, source=task.filename)
    if kind == "StaticMesh":
        row["slots"] = slots(obj)
    return row


def rebuild(row):
    name = row["path"]
    if row["kind"] == "Material":
        paint(row)
    elif row["kind"] == "World":
        check(levels.new_level(name), name)
        for data in row["actors"]:
            try:
                mesh = check(assets.load_asset(data["mesh"]), data["mesh"])
                a = check(actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*data["location"]),
                                                        u.Rotator(*data["rotation"])), name)
                a.static_mesh_component.set_static_mesh(mesh)
                a.set_actor_scale3d(u.Vector(*data["scale"]))
                a.set_actor_label(data["label"])
            except Exception as exc:
                report.append([name, data["label"], str(exc)])
        check(levels.save_current_level(), name)
    else:
        task = u.AssetImportTask()
        task.filename = row["source"]
        task.destination_path, task.destination_name = name.rsplit("/", 1)
        task.automated = True
        task.save = True
        if row["kind"] == "StaticMesh":
            opts = u.FbxImportUI()
            opts.import_materials = False
            opts.import_textures = False
            opts.import_as_skeletal = False
            task.options = opts
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        check(assets.does_asset_exist(name), msg("Import absent ou renommé", "Missing or renamed import"))
        if row["kind"] == "StaticMesh":
            mesh = check(assets.load_asset(name), name)
            for index, path in enumerate(row["slots"]):
                if not path:
                    continue
                mat = assets.load_asset(path) if assets.does_asset_exist(path) else None
                if mat and index < len(slots(mesh)):
                    mesh.set_material(index, mat)
                else:
                    report.append([name, path, msg("Matériau à réaffecter", "Reassign material manually")])
            check(assets.save_loaded_asset(mesh, False), name)
    return row


def verify(row):
    name = row["path"]
    if row["kind"] == "World":
        check(levels.load_level(name), name)
        found = [snapshot(a) for a in actors.get_all_level_actors()
                 if a.get_class().get_name() == "StaticMeshActor"]
        def key(d):
            return json.dumps(d, sort_keys=True, default=str)
        def normalized(d):
            return key([d["label"], d["mesh"]] + [round(v, 3) or 0
                       for k in ("location", "rotation", "scale") for v in d[k]])
        check(sorted(map(normalized, found)) == sorted(map(normalized, row["actors"])),
              msg("Acteurs, références ou transformations différents", "Actors, references or transforms differ"))
    else:
        obj = check(assets.load_asset(name), name)
        check(obj.get_class().get_name() == row["kind"], msg("Classe différente", "Class mismatch"))
        if row["kind"] == "Material":
            check(material_color(obj) == row["color"], msg("Couleur différente", "Base color mismatch"))
        if row["kind"] == "StaticMesh" and slots(obj) != row["slots"]:
            report.append([name, msg("Affectations de matériaux différentes", "Material assignments differ")])
    return name


result = []
if stage == "export":
    rows = read("inventory.json")
else:
    rows = read("export.json" if stage == "import" else "import.json")
    rows.sort(key=lambda row: {"Material": 0, "World": 2}.get(row["kind"], 1))
for i, item in enumerate(rows):
    try:
        if stage == "export":
            result.append(export(item, i))
        else:
            result.append(rebuild(item) if stage == "import" else verify(item))
    except Exception as error:
        package = item.rsplit(".", 1)[0] if isinstance(item, str) else item["path"]
        report.append([package, str(error)])
        u.log_warning(traceback.format_exc())
write(stage + "-issues.json", report)
write(stage + ".json", result)
u.log("PD_OK_" + stage)
