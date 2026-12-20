import unreal as u

paint = u.EditorAssetLibrary.load_asset("/Game/Looks/Paint")
rough = u.MaterialEditingLibrary.get_material_property_input_node(paint, u.MaterialProperty.MP_ROUGHNESS)
assert str(rough.get_editor_property("parameter_name")) == "Finish"
assert abs(rough.get_editor_property("default_value") - 0.375) < 0.0001

levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
assert levels.load_level("/Game/Maps/Test")
actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
a = next(x for x in actors if x.get_actor_label() == "Logic")
assert a.get_editor_property("Score") == 42
block = a.get_component_by_class(u.StaticMeshComponent)
assert block.static_mesh.get_name() == "Cube"
assert block.get_editor_property("relative_location").z == 40
assert not a.get_editor_property("hidden")
a.call_method("HideTest")
assert a.get_editor_property("hidden")
a.call_method("ShowTest")
assert not a.get_editor_property("hidden")
a.call_method("HideAgain")
assert a.get_editor_property("hidden")
mi = u.EditorAssetLibrary.load_asset("/Game/Looks/PaintInstance")
assert u.MaterialEditingLibrary.get_material_instance_scalar_parameter_value(mi, "Finish") == 0.75
lamp = next(x for x in actors if isinstance(x, u.PointLight))
assert lamp.light_component.get_editor_property("intensity") == 2468
color = lamp.light_component.get_editor_property("light_color")
assert (color.r, color.g, color.b, color.a) == (231, 127, 38, 255)
camera = next(x for x in actors if isinstance(x, u.CameraActor))
assert camera.camera_component.get_editor_property("field_of_view") == 62
u.log("PD_BEHAVIOR_OK")
