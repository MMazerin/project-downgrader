import unreal as u
lib = u.EditorAssetLibrary
mesh = lib.load_asset('/Game/Shapes/Block') if lib.does_asset_exist('/Game/Shapes/Block') else lib.duplicate_asset('/Engine/BasicShapes/Cube', '/Game/Shapes/Block')
assert mesh and lib.save_loaded_asset(mesh, False)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
assert level.load_level('/Game/Maps/Studio') if lib.does_asset_exist('/Game/Maps/Studio') else level.new_level('/Game/Maps/Studio')
a = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.StaticMeshActor, u.Vector(150, 25, 50))
a.static_mesh_component.set_static_mesh(mesh)
a.set_actor_label('Bloc test')
assert level.save_current_level()
u.log('FIXTURE_OK')
