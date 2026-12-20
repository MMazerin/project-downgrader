import unreal as u
lib = u.EditorAssetLibrary
mesh = lib.load_asset('/Game/Shapes/Block') if lib.does_asset_exist('/Game/Shapes/Block') else lib.duplicate_asset('/Engine/BasicShapes/Cube', '/Game/Shapes/Block')
tools = u.AssetToolsHelpers.get_asset_tools()
mat = tools.create_asset("Paint", "/Game/Looks", u.Material, u.MaterialFactoryNew())
edit = u.MaterialEditingLibrary
node = edit.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -300, 0)
node.set_editor_property("constant", u.LinearColor(0.125, 0.5, 0.75, 1))
assert edit.connect_material_property(node, "", u.MaterialProperty.MP_BASE_COLOR)
assert lib.save_loaded_asset(mat, False)
instance = tools.create_asset("Unsupported", "/Game/Looks", u.MaterialInstanceConstant,
                              u.MaterialInstanceConstantFactoryNew())
edit.set_material_instance_parent(instance, mat)
assert lib.save_loaded_asset(instance, False)
mesh.set_material(0, mat)
assert mesh and lib.save_loaded_asset(mesh, False)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
assert level.load_level('/Game/Maps/Studio') if lib.does_asset_exist('/Game/Maps/Studio') else level.new_level('/Game/Maps/Studio')
a = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.StaticMeshActor, u.Vector(150, 25, 50))
a.static_mesh_component.set_static_mesh(mesh)
a.set_actor_label('Bloc test')
assert level.save_current_level()
u.log('FIXTURE_OK')
