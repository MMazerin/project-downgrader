import unreal as u
assert u.get_editor_subsystem(u.LevelEditorSubsystem).load_level("/Game/Maps/Animation")
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
seq = u.EditorAssetLibrary.load_asset("/Game/Shots/Move")
assert seq.get_display_rate().numerator == 25
binding, = seq.get_bindings()
camera, = seq.locate_bound_objects(binding, world)
assert camera.get_actor_label() == "CameraDemo"
track, = binding.get_tracks()
section, = track.get_sections()
keys = section.get_all_channels()[0].get_keys()
assert [(k.get_time().frame_number.value, k.get_value()) for k in keys] == [(0,100.), (50,250.), (99,550.)]
u.log("SEQUENCE_VERIFIED")
