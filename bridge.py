"""Runs inside the editor, once per engine and once more to verify from disk."""
import json
import math
import os
import traceback
import re
import struct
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
supported = set(lights) | {"CameraActor", "StaticMeshActor", "DecalActor", "ExponentialHeightFog"}
decal_props = ("sort_order", "fade_screen_size", "fade_start_delay", "fade_duration", "visible")
fog_props = ("fog_density", "fog_height_falloff", "fog_max_opacity", "start_distance",
             "fog_cutoff_distance", "enable_volumetric_fog")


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
    elif kind == "DecalActor":
        c = a.get_component_by_class(u.DecalComponent)
        mat = c.get_editor_property("decal_material")
        data["material"] = mat.get_path_name().split(".")[0] if mat else ""
        data["size"] = xyz(c.get_editor_property("decal_size"))
        data["settings"] = {p: c.get_editor_property(p) for p in decal_props}
    elif kind == "ExponentialHeightFog":
        c = a.get_component_by_class(u.ExponentialHeightFogComponent)
        data["settings"] = {p: c.get_editor_property(p) for p in fog_props}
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


def spawn(data, current_world):
    kind = data["kind"]
    def load_reference(path):
        # Engine content may be absent from the editor asset registry in commandlets.
        return u.load_asset(path) if path.startswith("/Engine/") else assets.load_asset(path)
    if kind == "StaticMeshActor":
        mesh = check(load_reference(data["mesh"]), data["mesh"])
    if kind == "DecalActor" and data["material"]:
        mat = check(u.load_asset(data["material"]), data["material"])
    cls = (assets.load_blueprint_class(data["blueprint"]) if kind == "Blueprint" else getattr(u, kind))
    check(cls, data.get("blueprint", kind))
    a = check(actors.spawn_actor_from_class(cls, u.Vector(*data["location"]),
                                            u.Rotator(*data["rotation"])), data["label"])
    a.set_actor_scale3d(u.Vector(*data["scale"]))
    a.set_actor_label(data["label"])
    if kind == "StaticMeshActor":
        a.static_mesh_component.set_static_mesh(mesh)
        for index, path in enumerate(data["overrides"]):
            if path:
                material = load_reference(path)
                if material:
                    a.static_mesh_component.set_material(index, material)
                else:
                    report.append([current_world, data["label"], msg("Matériau absent", "Missing material"), str(index), path])
    elif kind in ("DecalActor", "ExponentialHeightFog"):
        c = a.get_component_by_class(u.DecalComponent if kind == "DecalActor" else u.ExponentialHeightFogComponent)
        if kind == "DecalActor":
            if data["material"]:
                c.set_decal_material(mat)
            c.set_editor_property("decal_size", u.Vector(*data["size"]))
        for key, value in data["settings"].items():
            c.set_editor_property(key, value)
    elif kind in lights or kind == "CameraActor":
        c = a.get_component_by_class(u.LightComponent if kind in lights else u.CameraComponent)
        for key, value in data["settings"].items():
            c.set_editor_property(key, value)
        if "color" in data:
            red, green, blue, alpha = data["color"]
            c.set_editor_property("light_color", u.Color(r=red, g=green, b=blue, a=alpha))


def helper():
    return check(getattr(u, "PDGraphLibrary", None),
                 msg("Module Blueprint incompatible ou absent", "Missing or incompatible Blueprint helper"))


def graph_signature(text):
    classes = sorted(re.findall(r"Begin Object Class=[^\n]*?\.([A-Za-z0-9_]+) Name=", text))
    return classes, text.count("LinkedTo=")


def type_data(name, kind, text):
    def prop(key, fallback=""):
        match = re.search(r"(?m)^[ \t]*" + key + r"=([^\r\n]+)", text)
        return match[1] if match else fallback
    if kind == "UserDefinedEnum":
        identity = prop("DisplayNameMap")
        entries = re.findall(r'\("?(\bNewEnumerator\d+)"?,', identity)
        next_id = int(prop("UniqueNameIndex", "0"))
        deps = []
    else:
        identity = prop("Guid")
        entries = re.findall(r"VariablesDescriptions\(\d+\)=([^\r\n]+)", text)
        next_id = int(prop("UniqueNameId", "0"))
        deps = sorted(set(re.findall(r"UserDefined(?:Struct|Enum)'(/Game/[^.']+)\.", text)))
    check(entries and identity, name)
    return dict(path=name, kind=kind, identity=identity, entries=entries, next_id=next_id, deps=deps)


def rebuild_type(row):
    name = row["path"]
    folder, label = name.rsplit("/", 1)
    factory = u.EnumFactory() if row["kind"] == "UserDefinedEnum" else u.StructureFactory()
    obj = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
        label, folder, getattr(u, row["kind"]), factory), name)
    check(helper().restore_type(obj, row["identity"], row["entries"], row["next_id"]),
          msg("Définition de type incompatible", "Incompatible type definition"))
    check(u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()], False), name)



def interface_data(name, text, library=False, names=None):
    if names is None:
        names = re.findall(r"""FunctionGraphs\(\d+\)=.*?EdGraph'"?([^'"]+)""", text)
    graphs, stack, body, classes = {}, [], None, {}
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith("Begin Object "):
            key = re.search(r'Name="([^"]+)"', s)
            stack.append(key[1] if key else "")
            if len(stack) == 2 and stack[-1] in names:
                graphs.setdefault(stack[-1], {"guid": "", "nodes": []})
            if len(stack) == 3 and stack[1] in graphs:
                cls = re.search(r'Class=(\S+)', s)
                if cls:
                    classes[tuple(stack)] = cls[1]
                elif tuple(stack) in classes:
                    typ = classes[tuple(stack)]
                    check((library and typ.startswith("/Script/BlueprintGraph.K2Node_")) or
                          typ in ("/Script/BlueprintGraph.K2Node_FunctionEntry",
                                  "/Script/BlueprintGraph.K2Node_FunctionResult",
                                  "/Script/UnrealEd.EdGraphNode_Comment"), typ)
                    body = ['Begin Object Class=%s Name="%s"' % (typ, stack[-1])]
        elif s == "End Object":
            if body is not None and len(stack) == 3:
                graphs[stack[1]]["nodes"].append("\r\n".join(body + ["End Object", ""]))
                body = None
            if stack:
                stack.pop()
        elif body is not None and s:
            body.append("   " + s)
        elif len(stack) == 2 and stack[-1] in graphs and s.startswith("GraphGuid="):
            graphs[stack[-1]]["guid"] = s.split("=")[1]
    functions = []
    for label in names:
        g = graphs[label]
        check(g["guid"] and g["nodes"], label)
        functions.extend([label, g["guid"], "".join(g["nodes"])])
    check(functions, name)
    deps = sorted(set(re.findall(r"UserDefined(?:Struct|Enum)'(/Game/[^.']+)\.", text)))
    return dict(path=name, kind="Blueprint", interface=not library, library=library,
                functions=functions, deps=deps)


def interface_signature(functions):
    result = []
    for i in range(0, len(functions), 3):
        label, guid, text = functions[i:i+3]
        pins = []
        for line in text.splitlines():
            if "CustomProperties UserDefinedPin" in line:
                pins.append(tuple(re.findall(r'(?:PinName|PinCategory|PinSubCategory|DesiredPinDirection)="?([^",)]+)', line)))
        result.append((label, guid, sorted(pins)))
    return sorted(result)



resource_factories = {
    "MaterialParameterCollection": "MaterialParameterCollectionFactoryNew",
    "TextureRenderTarget2D": "TextureRenderTargetFactoryNew",
    "TextureRenderTargetCube": "TextureRenderTargetCubeFactoryNew",
    "TextureRenderTargetVolume": "TextureRenderTargetVolumeFactoryNew",
    "PhysicalMaterial": "PhysicalMaterialFactoryNew",
    "AudioBus": "AudioBusFactory", "SoundClass": "SoundClassFactory",
    "RuntimeVirtualTexture": "RuntimeVirtualTextureFactory"}
resource_props = set("""StateId ScalarParameters VectorParameters SizeX SizeY SizeZ AddressX AddressY
    ClearColor RenderTargetFormat SRGB bHDR bSupportsUAV TargetGamma MipGenSettings
    TileCount TileSize TileBorderSize MaterialType Properties ParentClass ChildClasses
    Friction Density Restitution SurfaceType AudioBusChannels""".split())
control_props = set("""Text ColorAndOpacity Font ShadowOffset ShadowColorAndOpacity Justification
    AutoWrapText WrapTextAt MinDesiredWidth Brush Visibility RenderOpacity RenderTransform
    RenderTransformPivot bIsEnabled bIsVariable Clipping Padding HorizontalAlignment VerticalAlignment
    Size LayoutData bAutoSize ZOrder WidthOverride HeightOverride bOverride_WidthOverride
    bOverride_HeightOverride Stretch StretchDirection Background BrushColor ContentColorAndOpacity
    WidgetStyle Value MinValue MaxValue StepSize IsChecked CheckedState FlowDirectionPreference
    bFlipForRightToLeftFlowDirection bIsVolatile BackgroundColor Style""".split())


def fields_from_text(lines, allowed):
    result = []
    for line in lines:
        match = re.fullmatch(r"(\w+)(?:\((\d+)\))?=(.+)", line.strip())
        if match and match[1] in allowed:
            result.append([match[1], int(match[2] or -1), match[3]])
    return result


def widget_tree(text):
    classes, controls, slots = {}, {}, {}
    root, stack = "", []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("Begin Object "):
            key = re.search(r'Name="([^"]+)"', s)
            stack.append(key[1] if key else "")
            if len(stack) >= 3 and stack[1] == "WidgetTree":
                typ = re.search(r"Class=(\S+)", s)
                if typ:
                    classes[tuple(stack)] = typ[1]
            continue
        if s == "End Object":
            if stack:
                stack.pop()
            continue
        if len(stack) < 2 or stack[1] != "WidgetTree":
            continue
        ref = re.search(r"""'(?:[^']*:WidgetTree\.)?"?([^'"]+)"?'""", s)
        if len(stack) == 2 and s.startswith("RootWidget=") and ref:
            root = ref[1]
        elif len(stack) == 3 and tuple(stack) in classes:
            node = controls.setdefault(stack[2], dict(cls=classes[tuple(stack)], props=[], children=[]))
            if s.startswith("Slots(") and ref:
                node["children"].append(ref[1].split(".")[-1])
            node["props"].extend(fields_from_text([s], control_props))
        elif len(stack) == 4:
            slot = slots.setdefault((stack[2], stack[3]), dict(props=[], child=""))
            if s.startswith("Content=") and ref:
                slot["child"] = ref[1].split(".")[-1]
            slot["props"].extend(fields_from_text([s], control_props))
    ordered, visited = [], set()
    def visit(label, parent, props):
        if label in visited or label not in controls:
            return
        visited.add(label)
        entry = controls[label]
        if not entry["cls"].startswith("/Script/UMG."):
            return
        ordered.append([label, entry["cls"].split(".")[-1], parent, entry["props"], props])
        for child in entry["children"]:
            slot = slots.get((label, child))
            if slot:
                visit(slot["child"], label, slot["props"])
    visit(root, "", [])
    return ordered, sorted(controls.keys() - {n[0] for n in ordered})


def extra_data(name, kind, text):
    if kind == "WidgetBlueprint":
        tree, skipped = widget_tree(text)
        check(tree, msg("Arbre UMG absent", "Missing UMG hierarchy"))
        return dict(path=name, kind=kind, tree=tree, skipped=skipped)
    props = fields_from_text([x[3:] for x in text.splitlines() if re.match(r"^   \w", x)], resource_props)
    deps = re.findall(r"ParentClass=.*?SoundClass'(/Game/[^.']+)\.", text)
    return dict(path=name, kind=kind, props=props, deps=deps)


def comparable_fields(props):
    normalized = {}
    for key, index, value in props:
        # UE 5.1 quotes the asset path rather than the full object reference.
        value = re.sub(r"""(/Script/[\w.]+)'"([^"]+)"'""", lambda m: '"'+m[1]+"'"+m[2]+"'"+'"', value)
        if key == "Text":
            value = re.sub(r'^NSLOCTEXT\("[^"]*",\s*"[^"]*",\s*', 'LABEL(', value)
        if key == "Font":
            value = re.sub(r'(\bSize=\d+)\.0+(?=[,)])', r'\1', value)
        normalized[(key, index)] = value
    return normalized


def finish_sound_classes(rows):
    # Children cannot be resolved during initial parent creation.
    for row in rows:
        if row["kind"] != "SoundClass":
            continue
        links = [p for p in row["props"] if p[0] == "ChildClasses"]
        if not links:
            continue
        try:
            obj = check(assets.load_asset(row["path"]), row["path"])
            for key, index, value in links:
                check(helper().set_asset_field(obj, False, key, index, value), value)
            check(assets.save_loaded_asset(obj, False), row["path"])
        except Exception as exc:
            report.append([row["path"], msg("Classe audio enfant absente", "Missing child sound class"), str(exc)])


def rebuild_extra(row):
    name, kind = row["path"], row["kind"]
    folder, label = name.rsplit("/", 1)
    factory = "WidgetBlueprintFactory" if kind == "WidgetBlueprint" else resource_factories[kind]
    obj = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
        label, folder, getattr(u, kind), getattr(u, factory)()), name)
    pd = helper()
    def assign(owner, fields, slot=False):
        for key, index, value in fields:
            if not pd.set_asset_field(owner, slot, key, index, value):
                report.append([name, owner.get_name(), key, msg("Propriété refusée", "Property rejected")])
    if kind == "WidgetBlueprint":
        items = {}
        for label, cls, parent, fields, slot in row["tree"]:
            item = check(pd.create_control(obj, items[parent] if parent else None, cls, label), label)
            items[label] = item
            assign(item, fields)
            assign(item, slot, True)
        check(pd.compile_checked(obj), name)
    else:
        assign(obj, [p for p in row["props"] if p[0] != "ChildClasses"])
    check(assets.save_loaded_asset(obj, False), name)



def curve_lines(text):
    return [s.strip() for s in text.splitlines() if re.match(
        r"^\s*(?:FloatCurves?(?:\(\d+\))?|bIsEventCurve|Adjust\w+|bClampColor)=", s)]


def canonical_curve(lines):
    # UE 5.1 omits a zero key value when exporting rich curves.
    return [re.sub(r'([,(])Value=-?0\.000000(?=[,)])', r'\1', s)
            .replace("(,", "(").replace(",,", ",").replace(",)", ")") for s in lines]


def archive_actor(obj, name, text, index):
    row = component_blueprint(obj, name, text, index)
    if "LinkedTo=" not in text:
        return row
    try:
        cls = check(obj.generated_class(), name)
        serial = []
        def fetch(key):
            part = u.get_default_object(cls) if key == "Defaults" else u.find_object(cls, key)
            serial.append(key)
            return shader_text(check(part, key), "actor-%s-%s" % (index, len(serial)))
        # Skip graphs using classes from a studio runtime not installed on the target.
        modules = set(re.findall(r"/Script/(\w+)\.", text))
        unknown = modules - {"CoreUObject", "Engine", "BlueprintGraph", "UnrealEd", "Kismet",
                             "KismetCompiler", "InputCore", "SlateCore", "MediaAssets", "MediaUtils"}
        check(not unknown, msg("Modules manquants", "Missing modules") + " " + ", ".join(sorted(unknown)))
        row["logic"] = actor_logic(name, text, fetch)
    except Exception as error:
        report.append([name, msg("Composants seuls", "Components only"), str(error)])
    return row


def actor_logic(name, text, fetch):
    check(not re.search(r"(?m)^   (?:ImplementedInterfaces|MacroGraphs)\(", text), name)
    graph_names = re.findall(r"""(?:FunctionGraphs|UbergraphPages)\(\d+\)=.*?EdGraph'"?([^'"]+)""", text)
    data = interface_data(name, text, library=True, names=graph_names)
    functions, graphs = [], ["", ""]
    for i in range(0, len(data["functions"]), 3):
        label, guid, nodes = data["functions"][i:i+3]
        if label in ("EventGraph", "UserConstructionScript"):
            graphs[int(label == "UserConstructionScript")] = nodes
        else:
            functions.extend([label, guid, nodes])
    variables = re.findall(r"(?m)^   NewVariables\(\d+\)=([^\r\n]+)", text)
    defaults = dict(re.findall(r"(?m)^   ([^=\r\n]+)=([^\r\n]*)", fetch("Defaults")))
    values = []
    for field in variables:
        key = re.search(r'VarName="([^"]+)"', field)[1]
        value = defaults.get(key, "")
        if 'PinCategory="string"' in field and value.startswith('"'):
            value = json.loads(value)
        values.append(value)
    timelines = []
    for key in re.findall(r"Timelines\(\d+\)=.*?TimelineTemplate'[^:]+:([^']+)'", text):
        t = fetch(key)
        check(not re.search(r"(?:Event|Vector|LinearColor)Tracks\(", t), key)
        label = re.search(r'VariableName="([^"]+)"', t)[1]
        settings = re.findall(r"(?m)^   ((?:TimelineGuid|LengthMode|TimelineLength|bAutoPlay|bLoop|bIgnoreTimeDilation)=[^\r\n]+)", t)
        tracks = []
        for track in re.findall(r"FloatTracks\(\d+\)=([^\r\n]+)", t):
            path = re.search(r"CurveFloat'([^']+)'", track)[1]
            curve = path if path.startswith("/Game/") else curve_lines(fetch(path.split(":")[1]))[0]
            tracks.extend([re.search(r'TrackName="([^"]+)"', track)[1], curve])
        check(tracks, label)
        timelines.append([label, settings, tracks])
    return dict(graphs=graphs, functions=functions, variables=variables, defaults=values, timelines=timelines)


def media_options_51(graph):
    # KismetMathLibrary.FromSeconds accepted a float in UE 5.1.
    graph = "End Object".join(
        node.replace('PinName="Seconds",PinType.PinCategory="real",PinType.PinSubCategory="double"',
                     'PinName="Seconds",PinType.PinCategory="real",PinType.PinSubCategory="float"')
        if "/Script/Engine.KismetMathLibrary" in node and 'MemberName="FromSeconds"' in node else node
        for node in graph.split("End Object"))
    if "/Script/MediaUtils.MediaPlayerOptions" not in graph:
        return graph
    removed = set()
    lines = []
    for line in graph.splitlines():
        if re.search(r'PinName="Options_(TracksByLanguage|TrackSelection|SeekTimeType)"', line):
            values = re.findall(r'(?:DefaultValue|AutogeneratedDefaultValue)="((?:\\.|[^"\\])*)"', line)
            check("LinkedTo=" not in line and len(values) == 2 and values[0] == values[1],
                  msg("Options média personnalisées incompatibles", "Unsupported media options"))
            removed.add(re.search(r'PinId=([A-F0-9]+)', line)[1])
        else:
            lines.append(line)
    return re.sub(r'\w+ ([A-F0-9]{32}),', lambda m: "" if m[1] in removed else m[0],
                  "\r\n".join(lines)+"\r\n")



def shared_call(graph, missing):
    """Retain a shared terminal call only for the exact optional-cast diamond."""
    blocks = re.findall(r'(?ms)^Begin Object .*?^End Object', graph)
    if len(blocks) != 8 or len(missing) != 1:
        return None
    by_kind, pins = {}, {}
    for block in blocks:
        head = re.match(r'Begin Object Class=/Script/BlueprintGraph.K2Node_(\w+) Name="(\w+)"', block)
        if not head:
            return None
        kind, node = head.groups()
        by_kind.setdefault(kind, []).append(node)
        pins[node] = {}
        for line in block.splitlines():
            p = re.search(r'PinId=([A-F0-9]{32}),PinName="([^"]+)"', line)
            targets = re.search(r'LinkedTo=\(([^)]*)\)', line)
            if p and targets:
                pins[node][p[2]] = (p[1], re.findall(r'(\w+) ([A-F0-9]{32})', targets[1]))
    if {k: len(v) for k, v in by_kind.items()} != dict(
            FunctionEntry=1, IfThenElse=1, VariableGet=3, DynamicCast=1, CallFunction=2):
        return None
    entry, branch, cast = (by_kind[k][0] for k in ("FunctionEntry", "IfThenElse", "DynamicCast"))
    def dest(node, pin):
        links = pins[node].get(pin, ("", []))[1]
        return links[0][0] if len(links) == 1 else None
    common, optional = dest(branch, "else"), dest(cast, "then")
    if (dest(entry, "then") != branch or dest(branch, "then") != cast or
            {common, optional} != set(by_kind["CallFunction"]) or dest(optional, "then") != common or
            set(pins[entry]) != {"then"} or set(pins[common]) != {"execute"} or
            {n for n, _ in pins[common]["execute"][1]} != {branch, optional}):
        return None
    indexed = dict(zip(pins, blocks))
    if missing[0] not in indexed[cast] or missing[0] not in indexed[optional]:
        return None
    def connect(node, peer, pin):
        link = "LinkedTo=(%s %s,)" % (peer, pins[peer][pin][0])
        return re.sub(r"LinkedTo=\([^)]*\)", link, indexed[node])
    return connect(entry, common, "execute") + "\r\n" + connect(common, entry, "then") + "\r\n"



def apply_logic(bp, row):
    pd = helper()
    logic = row["logic"]
    logic["graphs"] = [media_options_51(g) for g in logic["graphs"]]
    kept = []
    for j in range(0, len(logic["functions"]), 3):
        label, guid, graph = logic["functions"][j:j+3]
        missing = [path for path in set(re.findall(r"BlueprintGeneratedClass'(/Game/[^.']+)\.", graph))
                   if path != row["path"] and not assets.does_asset_exist(path)]
        if missing:
            reduced = shared_call(graph, missing)
            if reduced:
                report.append([row["path"], label, msg("Appel commun conservé. Branche absente",
                                                      "Shared call retained. Missing branch"), *missing])
                kept.extend([label, guid, reduced])
                continue
            report.append([row["path"], label, msg("Fonction exclue, classes absentes", "Skipped function, missing classes"), *missing])
            continue
        kept.extend([label, guid, media_options_51(graph)])
    logic["functions"] = kept
    check(pd.restore_members(bp, logic["variables"], logic["defaults"]), "Variables")
    for label, settings, curves in logic["timelines"]:
        check(pd.restore_timeline(bp, label, settings, curves), label)
    check(pd.write_functions(bp, ["PD_FULL_GRAPH\n"+v if j%3==2 else v
                                  for j,v in enumerate(kept)]), "Functions")
    for i, graph in enumerate(logic["graphs"]):
        if graph:
            check(pd.write_graph(bp, bool(i), "PD_FULL_GRAPH\n"+graph) > 0, "Graph")
    check_blueprint(bp, dict(row, **logic))
    check(assets.save_loaded_asset(bp, False), row["path"])



def component_blueprint(obj, name, text, index):
    inherited = "/Script/Engine.StaticMeshActor'" in next(
        (s for s in text.splitlines() if s.startswith("   ParentClass=")), "")
    base = {}
    if inherited:
        component = u.get_default_object(obj.generated_class()).static_mesh_component
        mesh = component.static_mesh
        base = dict(base_mesh=mesh.get_path_name() if mesh else "",
                    base_materials=[m.get_path_name() if m else None for m in
                                    component.get_editor_property("override_materials")])
    lib = u.SubobjectDataBlueprintFunctionLibrary
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    components = {}
    for handle in sub.k2_gather_subobject_data_for_blueprint(obj):
        data = lib.get_data(handle)
        part = lib.get_object_for_blueprint(data, obj)
        key = str(lib.get_variable_name(data))
        if inherited and key in ("StaticMeshComponent", "StaticMeshComponent0"):
            continue
        if not part or key in ("None", "DefaultSceneRoot") or key in components:
            continue
        cls = part.get_class().get_name()
        if cls not in ("SceneComponent", "StaticMeshComponent"):
            report.append([name, key, cls, msg("Composant exclu", "Component excluded")])
            continue
        parent = str(lib.get_variable_name(lib.get_data(lib.get_parent_handle(data))))
        if parent == "None":
            parent = ""
        if inherited and parent in ("StaticMeshComponent", "StaticMeshComponent0"):
            parent = ""
        mesh = part.get_editor_property("static_mesh") if cls == "StaticMeshComponent" else None
        r = part.get_editor_property("relative_rotation")
        transform = "|".join(",".join("%.6f" % n for n in group) for group in (
            xyz(part.get_editor_property("relative_location")), (r.pitch, r.yaw, r.roll),
            xyz(part.get_editor_property("relative_scale3d"))))
        components[key] = [cls, parent, transform, mesh.get_path_name() if mesh else ""]
    fields, valid = ["Actor"], {"", "DefaultSceneRoot"}
    for _ in range(len(components)):
        before = len(valid)
        for key, values in components.items():
            if key not in valid and values[1] in valid:
                fields.extend(["component", key] + values)
                valid.add(key)
        if len(valid) == before:
            break
    for key in components.keys() - valid:
        report.append([name, key, msg("Parent absent", "Missing parent")])
    check(base.get("base_mesh") or any(fields[i+5] for i in range(1, len(fields), 6)),
          msg("Aucun maillage récupérable", "No recoverable mesh"))
    report.append([name, msg("Composants compatibles. Contrôler les événements et les réglages. Archive locale",
                             "Compatible components. Check events and settings. Local archive"),
                   "shader-%s.t3d" % index])
    return dict(path=name, kind="Blueprint", fields=fields, graphs=["", ""],
                functions=[], visual_only=True, **base)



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
    if "base_mesh" in row:
        c = u.get_default_object(bp.generated_class()).static_mesh_component
        check((c.static_mesh.get_path_name() if c.static_mesh else "") == row["base_mesh"], row["path"])
        for slot, path in enumerate(row["base_materials"]):
            if path:
                check(c.get_material(slot) and c.get_material(slot).get_path_name() == path, path)
    if row.get("interface") or row.get("library"):
        check(interface_signature(pd.read_functions(bp)) == interface_signature(row["functions"]),
              msg("Signature d’interface différente", "Interface signature differs"))
        if row.get("library"):
            def shapes(data):
                return {data[j]: graph_signature(data[j+2]) for j in range(0,len(data),3)}
            check(shapes(pd.read_functions(bp)) == shapes(row["functions"]),
                  msg("Connexions de fonctions différentes", "Function graph mismatch"))
        return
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
        if row.get("visual_only"):
            candidate = next((restored[j:j+6] for j in range(1, len(restored), 6)
                              if restored[j+1] == field[1]), None)
            check(candidate and candidate[:4] == field[:4] and candidate[5] == field[5], field[1])
            expected = [float(x) for x in re.split(r"[,|]", field[4])]
            found = [float(x) for x in re.split(r"[,|]", candidate[4])]
            if len(found) != 9 or any(abs(a-b) > 0.001 for a, b in zip(expected, found)):
                report.append([row["path"], field[1], msg("Transformation à contrôler", "Check transform")])
            continue
        if field[0] != "skip":
            check(any(restored[j:j+6] == field for j in range(1, len(restored), 6)),
                  msg("Champ différent · ", "Field mismatch · ") + field[1])


def rebuild_blueprint(row):
    pd = helper()
    folder, label = row["path"].rsplit("/", 1)
    if row.get("interface") or row.get("library"):
        bp = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
            label, folder, u.Blueprint,
            u.BlueprintFunctionLibraryFactory() if row.get("library") else u.BlueprintInterfaceFactory()), label)
        check(pd.write_functions(bp, row["functions"]), label)
        check_blueprint(bp, row)
        check(assets.save_loaded_asset(bp, False), label)
        return
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.StaticMeshActor if "base_mesh" in row else u.Actor)
    bp = check(u.AssetToolsHelpers.get_asset_tools().create_asset(label, folder, u.Blueprint, factory), label)
    check(pd.restore_actor(bp, row["fields"]), msg("Variable ou composant absent", "Missing field or component"))
    if "base_mesh" in row:
        c = u.get_default_object(bp.generated_class()).static_mesh_component
        if row["base_mesh"]:
            c.set_static_mesh(check(u.load_asset(row["base_mesh"]), row["base_mesh"]))
        for slot, path in enumerate(row["base_materials"]):
            if path:
                c.set_material(slot, check(u.load_asset(path), path))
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


def collection_data(text, suffix):
    parent = check(re.search(r"""(?m)^   SourceMaterialCollection=.*?'"?(/Game/[^.']+)\.""", text),
                   msg("Collection Niagara autonome", "Standalone Niagara collection"))[1]
    namespace = check(re.search(r'(?m)^   Namespace="([^"]+)"', text), parent)[1]
    mpc = shader_text(check(assets.load_asset(parent), parent), "mpc-"+str(suffix))
    return dict(deps=[parent], namespace=namespace, parameters=collection_values(text, namespace, mpc))


def collection_values(text, namespace, mpc):
    # Type indices are process-local. Infer their meanings from the linked MPC.
    known = {key: "float" if kind == "Scalar" else "color" for kind, key in re.findall(
        r'(?m)^   (Scalar|Vector)Parameters\(\d+\)=.*?ParameterName="([^"]+)"', mpc)}
    params = re.findall(r'(?m)^   Parameters\(\d+\)=\(VarData=\(([\d,]+)\),Name="([^"]+)",'
                        r'TypeDefHandle=\(RegisteredTypeIndex=(\d+)\)', text)
    check(params and len(params) == len(re.findall(r"(?m)^   Parameters\(", text)), namespace)
    types, result = {}, []
    prefix = "NPC." + namespace + "."
    for raw, name, ident in params:
        check(name.startswith(prefix), name)
        kind = known.get(name[len(prefix):])
        if kind:
            check(types.setdefault(ident, kind) == kind, name)
    for raw, name, ident in sorted(params, key=lambda p:p[1]):
        kind = check(types.get(ident), name)
        numbers = struct.unpack("<f" if kind=="float" else "<4f", bytes(map(int,raw.split(","))))
        check(all(math.isfinite(x) for x in numbers), name)
        result.extend([name, kind, "%.9g" % numbers if kind=="float" else "(R=%.9g,G=%.9g,B=%.9g,A=%.9g)" % numbers])
    return result


def graph_archive(name, kind, text, index):
    archive = "shader-%s.t3d" % index
    deps = sorted(set(re.findall(r"'/Game/[^'\"\r\n.]+", text)))
    details = dict(path=name, kind=kind, archive=archive,
                   references=[p[1:] for p in deps if p[1:] != name])
    if kind.startswith("Niagara"):
        details["emitters"] = re.findall(r'(?m)^   EmitterHandles\(\d+\)=\(Name="([^"]+)"', text)
    else:
        details["waves"] = sorted(set(re.findall(r"SoundWave'(/Game/[^.'\"\r\n]+\.[^'\"\r\n]+)'", text)))
    manifest = "graph-%s.json" % index
    write(manifest, details)
    if kind == "NiagaraParameterCollection":
        report.append([name, kind, msg("Collection liée au matériau. Vérifier les effets utilisateurs",
                                       "Material-linked collection. Check dependent effects"), archive, manifest])
        return dict(path=name, kind=kind, **collection_data(text, index))
    report.append([name, kind, msg("Graphe source et références archivés. Logique non transférée",
                                    "Source graph and references archived. Logic not transferred"), archive, manifest])
    if kind == "MetaSoundSource" and details["waves"]:
        cue = "/Game/PD_Audio" + name[5:]
        return dict(path=name, kind=kind, cue=cue, waves=details["waves"],
                    deps=[w.split(".")[0] for w in details["waves"]])
    count = len(details.get("emitters", []))
    raise ValueError(kind + (msg(" · Émetteurs · ", " · Emitters · ") + str(count) if count else ""))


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
    if os.getenv("PD_SHADER") and kind in ("NiagaraScript", "NiagaraEmitter", "NiagaraSystem",
                                           "NiagaraParameterCollection", "MetaSoundSource", "MetaSoundPatch"):
        return graph_archive(name, kind, shader_text(obj, index), index)
    if os.getenv("PD_SHADER") and (kind in resource_factories or kind=="WidgetBlueprint"):
        row = extra_data(name, kind, shader_text(obj,index))
        if kind=="WidgetBlueprint":
            report.append([name, msg("Mise en page UMG. Événements, liaisons et animations exclus.",
                                     "UMG layout. Events, bindings and animations excluded.")])
            for label in row["skipped"]:
                report.append([name, label, msg("Contrôle exclu", "Control skipped")])
        else:
            report.append([name, msg("Réglages transférés. Vérifier le comportement.",
                                     "Settings transferred. Check behavior.")])
        return row
    if os.getenv("PD_SHADER") and kind in ("CurveFloat", "CurveVector", "CurveLinearColor"):
        return dict(path=name, kind=kind, lines=check(curve_lines(shader_text(obj,index)),name))
    if os.getenv("PD_SHADER") and kind in ("UserDefinedEnum", "UserDefinedStruct"):
        row = type_data(name, kind, shader_text(obj, index))
        report.append([name, msg("Vérifier l’ordre des valeurs et les données par défaut",
                                 "Check value order and defaults")])
        return row
    if kind == "LevelSequence":
        data = sequence_data(obj)
        check(data["bindings"], msg("Aucune transformation liée", "No bound transforms"))
        report.append([name, msg("Transformations uniquement. Vérifier les courbes et les coupes.",
                                 "Transforms only. Check curves and cuts.")])
        return dict(path=name, kind=kind, animation=data)
    if kind == "Blueprint":
        if os.getenv("PD_SHADER") and not hasattr(u, "PDGraphLibrary"):
            text = shader_text(obj, index)
            if "BlueprintType=BPTYPE_FunctionLibrary" in text:
                report.append([name, msg("Bibliothèque de fonctions. Tester les appels.",
                                         "Function library. Test calls.")])
                return interface_data(name, text, library=True)
            if "BlueprintType=BPTYPE_Interface" in text:
                report.append([name, msg("Contrôler les implémentations de l’interface",
                                         "Check interface implementations")])
                return interface_data(name, text)
            if any("ParentClass=\"/Script/CoreUObject.Class'/Script/Engine.%s'\"" % parent in text
                   for parent in ("Actor", "StaticMeshActor")):
                return archive_actor(obj, name, text, index)
            report.append([name, msg("Graphe archivé dans Transit", "Graph archived in Transit"), "shader-%s.t3d" % index])
        return blueprint_data(obj, name)
    if kind == "DataTable" and os.getenv("PD_SHADER"):
        table = u.DataTableFunctionLibrary
        struct = check(obj.get_editor_property("row_struct"), name).get_path_name().split(".")[0]
        check(struct.startswith("/Game/"), struct)
        report.append([name, msg("Vérifier le contenu des cellules", "Check cell values")])
        return dict(path=name, kind=kind, deps=[struct], data=table.export_data_table_to_json_string(obj),
                    keys=sorted(str(x) for x in table.get_data_table_row_names(obj)))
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
    elif row["kind"] == "NiagaraParameterCollection":
        parent = check(assets.load_asset(row["deps"][0]), row["deps"][0])
        folder, label = name.rsplit("/", 1)
        obj = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
            label, folder, u.NiagaraParameterCollection, u.NiagaraParameterCollectionFactoryNew()), name)
        check(helper().fill_collection(obj, parent, row["namespace"], row["parameters"]), name)
        check(assets.save_loaded_asset(obj, False), name)
    elif row["kind"] == "MetaSoundSource":
        folder, label = row["cue"].rsplit("/", 1)
        check(not assets.does_asset_exist(row["cue"]), row["cue"])
        cue = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
            label, folder, u.SoundCue, u.SoundCueFactoryNew()), name)
        check(helper().wave_selector(cue, row["waves"], False), msg("Sélecteur audio incomplet", "Incomplete audio selector"))
        check(assets.save_loaded_asset(cue, False), row["cue"])
    elif row["kind"] in resource_factories or row["kind"]=="WidgetBlueprint":
        rebuild_extra(row)
    elif row["kind"] in ("UserDefinedEnum", "UserDefinedStruct"):
        rebuild_type(row)
    elif row["kind"] in ("CurveFloat", "CurveVector", "CurveLinearColor"):
        folder, label = name.rsplit("/", 1)
        obj = check(u.AssetToolsHelpers.get_asset_tools().create_asset(
            label, folder, getattr(u, row["kind"]), getattr(u, row["kind"]+"Factory")()), name)
        check(helper().restore_curve(obj, row["lines"]), name)
        check(assets.save_loaded_asset(obj, False), name)
    elif row["kind"] == "DataTable":
        folder, label = name.rsplit("/", 1)
        factory = u.DataTableFactory()
        factory.set_editor_property("struct", check(assets.load_asset(row["deps"][0]), name))
        obj = check(u.AssetToolsHelpers.get_asset_tools().create_asset(label, folder, u.DataTable, factory), name)
        check(u.DataTableFunctionLibrary.fill_data_table_from_json_string(obj, row["data"]), name)
        check(assets.save_loaded_asset(obj, False), name)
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
                spawn(data, name)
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


def same_orientation(left, right):
    def quaternion(rotation):
        roll, pitch, yaw = [math.radians(angle) / 2 for angle in rotation]
        sr, sp, sy = map(math.sin, (roll, pitch, yaw))
        cr, cp, cy = map(math.cos, (roll, pitch, yaw))
        return (sr*cp*cy-cr*sp*sy, cr*sp*cy+sr*cp*sy,
                cr*cp*sy-sr*sp*cy, cr*cp*cy+sr*sp*sy)
    dot = sum(a*b for a,b in zip(quaternion(left), quaternion(right)))
    return abs(dot) >= math.cos(math.radians(0.001) / 2)


def scene_differences(expected, actual):
    def rounded(v):
        if isinstance(v, list):
            return [rounded(x) for x in v]
        if isinstance(v, dict):
            return {k: rounded(x) for k, x in v.items()}
        return round(v, 3) or 0 if isinstance(v, float) else v
    pool = {}
    for actor in actual:
        pool.setdefault((actor["kind"], actor["label"]), []).append(actor)
    for actor in expected:
        candidates = pool.get((actor["kind"], actor["label"]), [])
        if not candidates:
            yield actor["label"], msg("Acteur absent", "Missing actor")
            continue
        def diff(other):
            return [k for k in sorted(set(actor) | set(other)) if
                    (not same_orientation(actor[k], other[k]) if k == "rotation"
                     else rounded(actor.get(k)) != rounded(other.get(k)))]
        best = min(candidates, key=lambda a: len(diff(a)))
        candidates.remove(best)
        fields = diff(best)
        if fields:
            yield actor["label"], msg("Écarts", "Differences") + " · " + ", ".join(fields)
    for (_, label), unmatched in pool.items():
        for _ in unmatched:
            yield label, msg("Acteur supplémentaire", "Extra actor")


def verify(row):
    name = row["path"]
    if row["kind"] == "MetaSoundSource":
        cue = check(assets.load_asset(row["cue"]), row["cue"])
        check(helper().wave_selector(cue, row["waves"], True), row["cue"])
        report.append([name, msg("Sound Cue de secours relu. Échantillons seuls",
                                 "Fallback Sound Cue reloaded. Samples only"), str(len(row["waves"])), row["cue"]])
        return None
    if row["kind"] == "World":
        check(levels.load_level(name), name)
        found, errors = [], []
        for a in actors.get_all_level_actors():
            if actor_kind(a) in supported or actor_kind(a) == "Blueprint":
                try:
                    found.append(snapshot(a))
                except Exception as exc:
                    errors.append((a.get_actor_label(), str(exc)))
        errors.extend(scene_differences(row["actors"], found))
        report.extend([[name, label, detail] for label, detail in errors])
        check(not errors,
              msg("Acteurs, références ou transformations différents", "Actors, references or transforms differ"))
    else:
        obj = check(assets.load_asset(name), name)
        if row["kind"] == "Original":
            return name
        if row["kind"] == "LevelSequence":
            check(sequence_data(obj) == row["animation"], msg("Clés différentes", "Key mismatch"))
        check(obj.get_class().get_name() == row["kind"], msg("Classe différente", "Class mismatch"))
        if row["kind"] == "NiagaraParameterCollection":
            actual = collection_data(shader_text(obj, "collection-" + str(i)), "check-" + str(i))
            check(all(row[k] == v for k, v in actual.items()),
                  msg("Paramètres Niagara différents", "Niagara parameter mismatch"))
        if row["kind"] in resource_factories or row["kind"]=="WidgetBlueprint":
            actual = extra_data(name, row["kind"], shader_text(obj,"resource-"+str(i)))
            if "tree" in row:
                check(helper().compile_checked(obj), name)
                check([n[:3] for n in actual["tree"]] == [n[:3] for n in row["tree"]],
                      msg("Hiérarchie UMG différente", "UMG hierarchy differs"))
                for source_node, target_node in zip(row["tree"], actual["tree"]):
                    for j in (3, 4):
                        before = comparable_fields(source_node[j])
                        after = comparable_fields(target_node[j])
                        diff = sorted({k[0] for k in before.keys() | after.keys() if before.get(k) != after.get(k)})
                        if diff:
                            report.append([name, source_node[0], msg("Style à vérifier", "Check style"), ", ".join(diff)])
            elif comparable_fields(actual["props"]) != comparable_fields(row["props"]):
                report.append([name, msg("Réglages différents", "Settings differ")])
        if "lines" in row:
            check(canonical_curve(curve_lines(shader_text(obj,"curve-"+str(i)))) == canonical_curve(row["lines"]),
                  msg("Clés de courbe différentes", "Curve keys differ"))
        if row["kind"] == "DataTable":
            keys = sorted(str(x) for x in u.DataTableFunctionLibrary.get_data_table_row_names(obj))
            check(keys == row["keys"], msg("Lignes différentes", "Row names differ"))
        if row["kind"] in ("UserDefinedEnum", "UserDefinedStruct"):
            actual = type_data(name, row["kind"], shader_text(obj, "type-" + str(i)))
            if row["kind"] == "UserDefinedEnum":
                check(actual["entries"] == row["entries"], msg("Énumérateurs différents", "Enumerator mismatch"))
                def labels(value):
                    return re.sub(r'NSLOCTEXT\("[^"]*",\s*"[^"]*",\s*', 'LABEL(', value)
                if labels(actual["identity"]) != labels(row["identity"]):
                    report.append([name, msg("Libellés à vérifier", "Review display labels")])
            else:
                def signature(data):
                    return [re.findall(r'(?:VarGuid|FriendlyName|Category|ContainerType)="?([^",)]+)', x)
                            for x in data["entries"]]
                check(actual["identity"] == row["identity"] and signature(actual) == signature(row),
                      msg("Champs de structure différents", "Struct field mismatch"))
                if actual["entries"] != row["entries"]:
                    report.append([name, msg("Valeurs ou métadonnées à vérifier", "Check defaults or metadata")])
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
    if stage == "verify" and os.path.exists(file("logic.json")):
        updates = {x["path"]: x for x in read("logic.json")}
        rows = [updates.get(x["path"], x) for x in rows]
    rows.sort(key=lambda row: {"Original": -1, "Texture2D": 0, "Material": 1, "MaterialInstanceConstant": 2, "StaticMesh": 3, "Blueprint": 4, "World": 5, "LevelSequence": 6}.get(row["kind"], 1))
if stage == "import":
    rows = shader_order(rows)
for i, item in enumerate(rows):
    try:
        if stage == "export":
            result.append(export(item, i))
        elif stage == "logic":
            if item.get("logic"):
                bp = check(assets.load_asset(item["path"]), item["path"])
                apply_logic(bp, item)
                item.update(item["logic"])
                result.append(item)
                report.append([item["path"], msg("Graphes compilés. Fonctions transférées",
                                                 "Compiled graphs. Functions transferred"),
                               str(len(item["functions"])//3)])
        else:
            entry = rebuild(item) if stage == "import" else verify(item)
            if entry is not None:
                result.append(entry)
    except Exception as error:
        package = item.rsplit(".", 1)[0] if isinstance(item, str) else item["path"]
        reason = msg("Composants seuls", "Components only") if stage == "logic" else stage
        report.append([package, reason, str(error)] if stage == "logic" else [package, str(error)])
        u.log_warning(traceback.format_exc())
if stage == "import":
    finish_sound_classes(result)
if stage == "import" and any(r.get("logic") for r in result):
    write("logic-request.json", True)
write(stage + "-issues.json", report)
write(stage + ".json", result)
u.log("PD_OK_" + stage)
