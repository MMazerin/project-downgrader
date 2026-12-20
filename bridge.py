"""Runs inside the editor, once per engine and once more to verify from disk."""
import json
import os
import traceback
import re
import unreal as u

root = os.environ["PD_ROOT"]
stage = os.environ["PD_STAGE"]
assets = u.EditorAssetLibrary
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
report = []


def msg(fr, en):
    return en if os.environ.get("PD_LANG") == "en" else fr


def shader_text(obj, suffix):
    task = u.AssetExportTask()
    task.object = obj
    task.filename = file("shader-" + str(suffix) + ".t3d")
    task.automated = True
    task.prompt = False
    task.exporter = u.ObjectExporterT3D()
    check(u.Exporter.run_asset_export_task(task), obj.get_name())
    with open(task.filename, "rb") as stream:
        raw = stream.read()
    return raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf-8-sig")


def parse_shader(text):
    nodes, fields, stack = {}, [], []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("Begin Object "):
            key = re.search(r'Name="([^"]+)"', s)
            stack.append(key.group(1) if key else "")
            cls = re.search(r"Class=/Script/Engine\.(MaterialExpression\w+)\b", s)
            if len(stack) == 2 and cls and cls[1] != "MaterialExpressionComment":
                nodes[stack[-1]] = cls[1]
        elif s == "End Object":
            if stack:
                stack.pop()
        elif len(stack) in (1, 2):
            target = "" if len(stack) == 1 else stack[-1]
            if target.endswith("EditorOnlyData"):
                target = "@"
            if target not in ("", "@") and target not in nodes:
                continue
            match = re.fullmatch(r"(\w+)(?:\((\d+)\))?=(.*)", s)
            if not match:
                continue
            key, index, value = match.groups()
            if key in ("ExpressionCollection", "EditorOnlyData", "Material", "Function",
                       "GraphNode", "ThumbnailInfo", "AssetImportData", "LightingGuid",
                       "StateId", "ParameterOverviewExpansion", "CachedExpressionData"):
                continue
            if target in nodes or "Expression=" in value or key in (
                    "BlendMode", "ShadingModel", "ShadingModels", "TwoSided", "MaterialDomain",
                    "OpacityMaskClipValue", "bUseMaterialAttributes", "bTangentSpaceNormal",
                    "TranslucencyLightingMode", "StaticParametersRuntime", "StaticParameters", "bIsSky",
                    "bDisableDepthTest", "bExposeToLibrary", "DitheredLODTransition"):
                fields.append([target, key, int(index or -1), value])
    return dict(nodes=nodes, fields=fields)


def shader_order(rows):
    by_name = {r["path"]: r for r in rows}
    ordered, seen = [], set()
    def visit(row):
        if row["path"] in seen:
            return
        seen.add(row["path"])
        for dep in row.get("deps", []) + [row.get("parent")]:
            if dep in by_name:
                visit(by_name[dep])
        ordered.append(row)
    for row in rows:
        visit(row)
    return ordered


def switch_values(text):
    # Unreal omits default False fields. Retain the parameter ID for layered materials.
    result = []
    for entry in re.split(r"\),\((?=Value=|ParameterInfo=)", text or ""):
        key = re.search(r'ParameterInfo=\(Name="([^"]+)"', entry)
        if key:
            guid = re.search(r"ExpressionGUID=([a-fA-F0-9]+)", entry)
            result.append((key[1], guid[1] if guid else "", "Value=True" in entry, "bOverride=True" in entry))
    return sorted(result)


def restore_shader(row):
    name = row["path"]
    folder, label = name.rsplit("/", 1)
    fn = row["kind"] == "MaterialFunction"
    edit = u.MaterialEditingLibrary
    obj = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
        label, folder, getattr(u, row["kind"]),
        u.MaterialFunctionFactoryNew() if fn else u.MaterialFactoryNew()), name)
    if fn:
        edit.delete_all_material_expressions_in_function(obj)
    make = edit.create_material_expression_in_function if fn else edit.create_material_expression
    nodes = {}
    for key, cls in row["shader"]["nodes"].items():
        # UE 5.1 UpdateDynamicParameterProperties asserts Material != nullptr
        # when the editor creates this expression inside a function.
        if fn and cls == "MaterialExpressionDynamicParameter":
            report.append([name, key, msg("Paramètre dynamique ignoré dans la fonction UE 5.1",
                                         "Skipped dynamic parameter in UE 5.1 function")])
            continue
        typ = getattr(u, cls, None)
        if typ and issubclass(typ, u.MaterialExpression):
            nodes[key] = make(obj, typ, 0, 0)
        if not nodes.get(key):
            report.append([name, key, msg("Nœud indisponible", "Unavailable node")])
    for target, key, index, value in row["shader"]["fields"]:
        owner = obj if target in ("", "@") else nodes.get(target)
        if not owner:
            continue
        def remap(m):
            node = nodes.get(m[1])
            return "'" + node.get_path_name() + "'" if node else m[0]
        value = re.sub(r"""'[^'/]*:(MaterialExpression\w+)"?'""", remap, value)
        # UE 5.1 imports top-level FName properties literally, including quotes.
        if key in ("ParameterName", "InputName", "OutputName", "Group", "RerouteName") and value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        if not u.PDGraphLibrary.set_shader_field(owner, target == "@", key, index, value):
            report.append([name, target, key, msg("Propriété non transférée", "Field not transferred")])
    if fn:
        edit.update_material_function(obj)
    else:
        edit.recompile_material(obj)
    check(assets.save_loaded_asset(obj, False), name)
    row["aliases"] = {v.get_name(): k for k, v in nodes.items() if v}


def material_inputs(mat):
    result = {}
    for prop in ("MP_BASE_COLOR", "MP_METALLIC", "MP_SPECULAR", "MP_ROUGHNESS",
                 "MP_EMISSIVE_COLOR", "MP_NORMAL", "MP_AMBIENT_OCCLUSION"):
        node = u.MaterialEditingLibrary.get_material_property_input_node(mat, getattr(u.MaterialProperty, prop))
        if not node:
            continue
        kind = node.get_class().get_name()
        data = {"node": kind}
        if kind == "MaterialExpressionConstant3Vector":
            color = node.get_editor_property("constant")
            data["rgb"] = [color.r, color.g, color.b]
        elif kind == "MaterialExpressionConstant":
            data["r"] = node.get_editor_property("r")
        elif kind in ("MaterialExpressionScalarParameter", "MaterialExpressionVectorParameter"):
            data["parameter_name"] = str(node.get_editor_property("parameter_name"))
            value = node.get_editor_property("default_value")
            data["default_value"] = value if isinstance(value, float) else [value.r, value.g, value.b, value.a]
        elif kind == "MaterialExpressionTextureSample":
            tex = node.get_editor_property("texture")
            if not tex:
                continue
            data["texture"] = tex.get_path_name().split(".")[0]
        else:
            continue
        result[prop] = data
    return check(result, msg("Aucune entrée simple du matériau", "No supported direct material inputs"))


def parameters(instance):
    values = {}
    for kind in ("scalar", "vector", "texture"):
        entries = instance.get_editor_property(kind + "_parameter_values")
        for entry in entries:
            info = entry.get_editor_property("parameter_info")
            name = str(info.get_editor_property("name"))
            value = entry.get_editor_property("parameter_value")
            if kind == "vector":
                value = [value.r, value.g, value.b, value.a]
            elif kind == "texture":
                value = value.get_path_name().split(".")[0] if value else None
            values.setdefault(kind, {})[name] = value
    return values


def slots(mesh):
    return [slot.material_interface.get_path_name().split(".")[0] if slot.material_interface else None
            for slot in mesh.get_editor_property("static_materials")]


def paint(row):
    folder, label = row["path"].rsplit("/", 1)
    mat = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
        label, folder, u.Material, u.MaterialFactoryNew()), label)
    edit = u.MaterialEditingLibrary
    for index, (prop, data) in enumerate(row["inputs"].items()):
        node = edit.create_material_expression(mat, getattr(u, data["node"]), -400, index*240)
        if "rgb" in data:
            node.set_editor_property("constant", u.LinearColor(*data["rgb"], 1))
        if "r" in data:
            node.set_editor_property("r", data["r"])
        if "parameter_name" in data:
            node.set_editor_property("parameter_name", data["parameter_name"])
            value = data["default_value"]
            node.set_editor_property("default_value", u.LinearColor(*value) if isinstance(value, list) else value)
        if "texture" in data:
            node.set_editor_property("texture", check(assets.load_asset(data["texture"]), data["texture"]))
        check(edit.connect_material_property(node, "", getattr(u.MaterialProperty, prop)), prop)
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


lights = {"PointLight": ["attenuation_radius", "source_radius"],
          "SpotLight": ["attenuation_radius", "inner_cone_angle", "outer_cone_angle"],
          "RectLight": ["attenuation_radius", "source_width", "source_height"],
          "DirectionalLight": []}
supported = set(lights) | {"CameraActor", "StaticMeshActor"}


def actor_kind(actor):
    cls = actor.get_class()
    if cls.get_path_name().startswith("/Game/") and cls.get_name().endswith("_C"):
        return "Blueprint"
    return cls.get_name()


def snapshot(a):
    kind = actor_kind(a)
    r = a.get_actor_rotation()
    data = dict(kind=kind, label=a.get_actor_label(), location=xyz(a.get_actor_location()),
                scale=xyz(a.get_actor_scale3d()), rotation=[r.roll, r.pitch, r.yaw])
    if kind == "StaticMeshActor":
        mesh = check(a.static_mesh_component.static_mesh, msg("Mesh manquant", "Missing mesh"))
        data["mesh"] = mesh.get_path_name().split(".")[0]
        data["overrides"] = [m.get_path_name().split(".")[0] if m else None
                             for m in a.static_mesh_component.get_editor_property("override_materials")]
    elif kind == "Blueprint":
        data["blueprint"] = a.get_class().get_path_name().split(".")[0]
    elif kind in lights:
        c = a.get_component_by_class(u.LightComponent)
        data["settings"] = {p: c.get_editor_property(p) for p in ["intensity", "cast_shadows"] + lights[kind]}
        color = c.get_editor_property("light_color")
        data["color"] = [color.r, color.g, color.b, color.a]
    elif kind == "CameraActor":
        c = a.get_component_by_class(u.CameraComponent)
        data["settings"] = {p: c.get_editor_property(p) for p in
                            ("field_of_view", "aspect_ratio", "constrain_aspect_ratio")}
    return data


def spawn(data):
    kind = data["kind"]
    cls = (assets.load_blueprint_class(data["blueprint"]) if kind == "Blueprint" else getattr(u, kind))
    check(cls, data.get("blueprint", kind))
    a = check(actors.spawn_actor_from_class(cls, u.Vector(*data["location"]),
                                            u.Rotator(*data["rotation"])), data["label"])
    a.set_actor_scale3d(u.Vector(*data["scale"]))
    a.set_actor_label(data["label"])
    if kind == "StaticMeshActor":
        a.static_mesh_component.set_static_mesh(check(assets.load_asset(data["mesh"]), data["mesh"]))
        for index, path in enumerate(data["overrides"]):
            if path:
                a.static_mesh_component.set_material(index, check(assets.load_asset(path), path))
    elif kind in lights or kind == "CameraActor":
        c = a.get_component_by_class(u.LightComponent if kind in lights else u.CameraComponent)
        for key, value in data["settings"].items():
            c.set_editor_property(key, value)
        if "color" in data:
            c.set_editor_property("light_color", u.Color(*data["color"]))


def helper():
    return check(getattr(u, "PDGraphLibrary", None),
                 msg("Module Blueprint incompatible ou absent", "Missing or incompatible Blueprint helper"))


def graph_signature(text):
    classes = sorted(re.findall(r"Begin Object Class=[^\n]*?\.([A-Za-z0-9_]+) Name=", text))
    return classes, text.count("LinkedTo=")


def blueprint_data(obj, name):
    pd = helper()
    fields = list(pd.describe_actor(obj))
    check(fields, msg("Seuls les enfants directs de Actor sont gérés", "Only direct Actor subclasses are supported"))
    for i in range(1, len(fields), 6):
        if fields[i] == "skip":
            report.append([name, fields[i+1], fields[i+2], msg("À recréer", "Recreate manually")])
    graphs = [pd.read_graph(obj, flag) for flag in (False, True)]
    report.append([name, msg("Tester les événements en jeu. Fonctions, macros et paramètres avancés à contrôler.",
                             "Test events in play mode. Review functions, macros and advanced settings.")])
    return dict(path=name, kind="Blueprint", fields=fields, graphs=graphs, functions=list(pd.read_functions(obj)))


def check_blueprint(bp, row):
    pd = helper()
    check(pd.compile_checked(bp), msg("Erreur ou avertissement de compilation", "Compile error or warning"))
    for index, text in enumerate(row["graphs"]):
        if text:
            check(graph_signature(pd.read_graph(bp, bool(index))) == graph_signature(text),
                  msg("Nœuds ou connexions différents", "Nodes or connections differ"))
    restored = list(pd.describe_actor(bp))
    funcs = list(pd.read_functions(bp))
    for i in range(0, len(row["functions"]), 3):
        label, guid, text = row["functions"][i:i+3]
        check(any(funcs[j] == label and graph_signature(funcs[j+2]) == graph_signature(text)
                  for j in range(0, len(funcs), 3)), msg("Fonction différente · ", "Function mismatch · ") + label)
    for i in range(1, len(row["fields"]), 6):
        field = row["fields"][i:i+6]
        if field[0] != "skip":
            check(any(restored[j:j+6] == field for j in range(1, len(restored), 6)),
                  msg("Champ différent · ", "Field mismatch · ") + field[1])


def rebuild_blueprint(row):
    pd = helper()
    folder, label = row["path"].rsplit("/", 1)
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor)
    bp = check(u.AssetToolsHelpers.get_asset_tools().create_asset(label, folder, u.Blueprint, factory), label)
    check(pd.restore_actor(bp, row["fields"]), msg("Variable ou composant absent", "Missing field or component"))
    check(pd.write_functions(bp, row["functions"]), msg("Fonction refusée", "Function rejected"))
    for index, text in enumerate(row["graphs"]):
        if text:
            check(pd.write_graph(bp, bool(index), text) > 0, msg("Graphe refusé", "Graph rejected"))
    check_blueprint(bp, row)
    check(assets.save_loaded_asset(bp, False), label)


def channels(section):
    return section.get_all_channels() if hasattr(section, "get_all_channels") else section.get_channels()


def sequence_data(seq):
    rate = seq.get_display_rate()
    bindings = []
    for binding in seq.get_bindings():
        sections = []
        for track in binding.get_tracks():
            if not isinstance(track, u.MovieScene3DTransformTrack):
                continue
            for section in track.get_sections():
                values = []
                for channel in channels(section):
                    keys = [[k.get_time().frame_number.value, k.get_value()] for k in channel.get_keys()]
                    values.append(dict(default=channel.get_default() if channel.has_default() else None, keys=keys))
                sections.append(dict(start=section.get_start_frame(), end=section.get_end_frame(), values=values))
        if sections:
            bindings.append(dict(label=str(binding.get_name()), sections=sections))
    return dict(rate=[rate.numerator, rate.denominator], start=seq.get_playback_start(),
                end=seq.get_playback_end(), bindings=bindings)


def restore_sequence(row):
    name = row["path"]
    data = row["animation"]
    labels = [b["label"] for b in data["bindings"]]
    matches = [r for r in rows if r["kind"] == "World" and all(
        sum(a["label"] == label for a in r["actors"]) == 1 for label in labels)]
    check(len(matches) == 1 and len(labels) == len(set(labels)),
          msg("Carte ou acteurs ambigus", "Missing or ambiguous map or actors"))
    check(levels.load_level(matches[0]["path"]), name)
    scene = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
    folder, label = name.rsplit("/", 1)
    seq = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
        label, folder, u.LevelSequence, u.LevelSequenceFactoryNew()), name)
    seq.set_display_rate(u.FrameRate(*data["rate"]))
    seq.set_playback_start(data["start"])
    seq.set_playback_end(data["end"])
    for item in data["bindings"]:
        binding = seq.add_possessable(scene[item["label"]])
        track = binding.add_track(u.MovieScene3DTransformTrack)
        for source in item["sections"]:
            section = track.add_section()
            section.set_range(source["start"], source["end"])
            for channel, values in zip(channels(section), source["values"]):
                if values["default"] is not None:
                    channel.set_default(values["default"])
                elif channel.has_default():
                    channel.remove_default()
                for frame, value in values["keys"]:
                    channel.add_key(u.FrameNumber(frame), value)
    check(assets.save_loaded_asset(seq, False), name)


def compatible_packages(files):
    if "PD_MINOR" not in os.environ or not hasattr(u, "PDGraphLibrary"):
        return set()
    limit = int(os.environ["PD_MINOR"])
    reg = u.AssetRegistryHelpers.get_asset_registry()
    reg.search_all_assets(True)
    opts = u.AssetRegistryDependencyOptions()
    for field in ("include_soft_package_references", "include_hard_package_references"):
        opts.set_editor_property(field, True)
    candidates = {}
    for path in files:
        if not path.endswith(".uasset"):
            continue
        filename = os.path.join(u.Paths.project_content_dir(), path[6:])
        if 0 <= u.PDGraphLibrary.saved_minor(filename) < limit:
            package = path[:-7]
            deps = reg.get_dependencies(package, opts)
            if deps is not None:
                candidates[package] = {str(d) for d in deps if not str(d).startswith(("/Engine/", "/Script/"))}
    while True:
        rejected = [p for p, deps in candidates.items() if not deps.issubset(candidates)]
        if not rejected:
            return set(candidates)
        for p in rejected:
            del candidates[p]


def export(path, index):
    if path.endswith(".umap"):
        name = path[:-5]
        check(levels.load_level(name), name)
        items = []
        for a in actors.get_all_level_actors():
            kind = actor_kind(a)
            if kind in supported or kind == "Blueprint":
                try:
                    items.append(snapshot(a))
                except Exception as exc:
                    report.append([name, a.get_actor_label(), str(exc)])
            elif kind not in ("WorldSettings", "Brush", "DefaultPhysicsVolume"):
                report.append([name, a.get_actor_label(), kind + msg(" ignoré", " skipped")])
        return dict(path=name, kind="World", actors=items)
    name = path[:-7]
    if name in originals:
        return dict(path=name, kind="Original")
    obj = check(assets.load_asset(name), name)
    kind = obj.get_class().get_name()
    if kind == "LevelSequence":
        data = sequence_data(obj)
        check(data["bindings"], msg("Aucune transformation liée", "No bound transforms"))
        report.append([name, msg("Transformations uniquement. Vérifier les courbes et les coupes.",
                                 "Transforms only. Check curves and cuts.")])
        return dict(path=name, kind=kind, animation=data)
    if kind == "Blueprint":
        return blueprint_data(obj, name)
    if os.getenv("PD_SHADER") and kind in ("Material", "MaterialFunction"):
        text = shader_text(obj, index)
        shader = parse_shader(text)
        check(shader["nodes"], msg("Graphe vide", "Empty graph"))
        deps = sorted(set(re.findall(r"MaterialFunction'(/Game/[^.']+)\.", text)))
        report.append([name, msg("Graphe transféré sans validation du rendu", "Graph transferred without render validation")])
        return dict(path=name, kind=kind, shader=shader, deps=deps)
    if kind == "MaterialInstanceConstant":
        parent = check(obj.get_editor_property("parent"), name)
        values = parameters(obj)
        report.append([name, msg("Paramètres transférés · ", "Parameters transferred · ") +
                       str(sum(map(len, values.values()))), msg("Vérifier les commutateurs statiques", "Check static switches")])
        switches = None
        if os.getenv("PD_SHADER"):
            switches = next((v for _, k, _, v in parse_shader(shader_text(obj, index))["fields"]
                             if k == "StaticParametersRuntime"), None)
        return dict(path=name, kind=kind, parent=parent.get_path_name().split(".")[0], values=values, switches=switches)
    if kind == "Material":
        inputs = material_inputs(obj)
        report.append([name, msg("Entrées directes reprises · ", "Direct inputs transferred · ") + ", ".join(inputs) + msg(" · vérifier les autres canaux", " · check other channels")])
        return dict(path=name, kind=kind, inputs=inputs)
    ext = {"StaticMesh": ".fbx", "Texture2D": ".tga", "SoundWave": ".wav"}.get(kind)
    check(ext, kind + msg(" non pris en charge", " unsupported"))
    task = u.AssetExportTask()
    task.object = obj
    # UE 5.1 Interchange can ignore destination_name and use the file stem.
    directory = file(str(index))
    os.makedirs(directory, exist_ok=True)
    task.filename = os.path.join(directory, name.rsplit("/", 1)[-1] + ext)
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
    if row["kind"] == "Original":
        check(assets.load_asset(name), name)
    elif row["kind"] == "LevelSequence":
        restore_sequence(row)
    elif row["kind"] == "Blueprint":
        rebuild_blueprint(row)
    elif row["kind"] == "MaterialInstanceConstant":
        if (row["parent"] == "/InterchangeAssets/Materials/FBXLegacyPhongSurfaceMaterial"
                and not assets.does_asset_exist(row["parent"])
                and u.load_asset("/Interchange/Materials/PhongSurfaceMaterial")):
            row["parent"] = "/Interchange/Materials/PhongSurfaceMaterial"
            report.append([name, msg("Parent Phong substitué. Contrôler les couleurs et la réfraction.",
                                     "Substituted Phong parent. Check colors and refraction.")])
        parent = check(assets.load_asset(row["parent"]), row["parent"])
        folder, label = name.rsplit("/", 1)
        instance = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
            label, folder, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()), name)
        u.MaterialEditingLibrary.set_material_instance_parent(instance, parent)
        if row.get("switches") and not u.PDGraphLibrary.set_shader_field(
                instance, False, "StaticParametersRuntime", -1, row["switches"]):
            report.append([name, msg("Commutateurs refusés", "Static switches rejected")])
        for kind, entries in row["values"].items():
            setter = getattr(u.MaterialEditingLibrary, "set_material_instance_" + kind + "_parameter_value")
            for key, value in entries.items():
                if kind == "vector":
                    value = u.LinearColor(*value)
                elif kind == "texture":
                    value = assets.load_asset(value) if value else None
                if value is not None:
                    setter(instance, key, value)
                if value is None or parameters(instance).get(kind, {}).get(key) != entries[key]:
                    report.append([name, key, msg("Paramètre refusé", "Parameter rejected")])
        check(assets.save_loaded_asset(instance, False), name)
    elif "shader" in row:
        restore_shader(row)
    elif row["kind"] == "Material":
        paint(row)
    elif row["kind"] == "World":
        check(levels.new_level(name), name)
        for data in row["actors"]:
            try:
                spawn(data)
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
                 if actor_kind(a) in supported or actor_kind(a) == "Blueprint"]
        def normalized(d):
            def rounded(v):
                if isinstance(v, list):
                    return [rounded(x) for x in v]
                if isinstance(v, dict):
                    return {k: rounded(x) for k, x in v.items()}
                return round(v, 3) or 0 if isinstance(v, float) else v
            return json.dumps(rounded(d), sort_keys=True)
        check(sorted(map(normalized, found)) == sorted(map(normalized, row["actors"])),
              msg("Acteurs, références ou transformations différents", "Actors, references or transforms differ"))
    else:
        obj = check(assets.load_asset(name), name)
        if row["kind"] == "Original":
            return name
        if row["kind"] == "LevelSequence":
            check(sequence_data(obj) == row["animation"], msg("Clés différentes", "Key mismatch"))
        check(obj.get_class().get_name() == row["kind"], msg("Classe différente", "Class mismatch"))
        if row["kind"] == "Blueprint":
            check_blueprint(obj, row)
        if row["kind"] == "MaterialInstanceConstant":
            check(obj.get_editor_property("parent").get_path_name().split(".")[0] == row["parent"], name)
            if row.get("switches"):
                current = parse_shader(shader_text(obj, "instance-" + str(i)))
                actual = next((v for _, k, _, v in current["fields"] if k in ("StaticParametersRuntime", "StaticParameters") and "StaticSwitchParameters=" in v), None)
                expected = switch_values(row["switches"])
                if not expected or expected != switch_values(actual):
                    report.append([name, msg("Commutateurs différents ou illisibles", "Static switches differ or unreadable")])
            check(parameters(obj) == row["values"], msg("Paramètres différents", "Parameter mismatch"))
        if "shader" in row:
            current = parse_shader(shader_text(obj, "check-" + str(i)))
            aliases = row["aliases"]
            def edges(graph, mapping):
                return sorted((mapping.get(owner, owner), key, index, mapping.get(node, node))
                              for owner, key, index, value in graph["fields"]
                              for node in re.findall(r""":(MaterialExpression\w+)"?'""", value))
            if {aliases.get(k, k): v for k, v in current["nodes"].items()} != row["shader"]["nodes"]:
                report.append([name, msg("Nœuds différents", "Node mismatch")])
            if edges(current, aliases) != edges(row["shader"], {}):
                report.append([name, msg("Connexions différentes", "Connection mismatch")])
        elif row["kind"] == "Material":
            check(material_inputs(obj) == row["inputs"], msg("Entrées différentes", "Material inputs differ"))
        if row["kind"] == "StaticMesh" and slots(obj) != row["slots"]:
            report.append([name, msg("Affectations de matériaux différentes", "Material assignments differ")])
    return name


result = []
if stage == "export":
    rows = read("inventory.json")
    originals = compatible_packages(rows)
else:
    rows = read("export.json" if stage == "import" else "import.json")
    rows.sort(key=lambda row: {"Original": -1, "Texture2D": 0, "Material": 1, "MaterialInstanceConstant": 2, "StaticMesh": 3, "Blueprint": 4, "World": 5, "LevelSequence": 6}.get(row["kind"], 1))
if stage == "import":
    rows = shader_order(rows)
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
