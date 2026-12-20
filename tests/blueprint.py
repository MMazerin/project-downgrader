"""Run in GraphHost with PDGraph loaded. A custom event should hide the actor."""
import unreal as u
lib = u.EditorAssetLibrary
pd = u.PDGraphLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
factory = u.BlueprintFactory()
factory.set_editor_property("parent_class", u.Actor)
bp = tools.create_asset("BP_Test", "/Game/Actors", u.Blueprint, factory)
assert bp
assert pd.restore_actor(bp, ["Actor", "var", "Score", "int", "None", "42",
                             "13245678123456781234567812345678",
                             "component", "Block", "StaticMeshComponent", "DefaultSceneRoot",
                             "20,10,40|0,0,0|1,1,1", "/Engine/BasicShapes/Cube.Cube"])
graph = """Begin Object Class=/Script/BlueprintGraph.K2Node_CustomEvent Name="K2Node_CustomEvent_0"
   CustomFunctionName="HideTest"
   NodeGuid=10000000000000000000000000000001
   CustomProperties Pin (PinId=10000000000000000000000000000002,PinName="then",Direction="EGPD_Output",PinType.PinCategory="exec",LinkedTo=(K2Node_CallFunction_0 10000000000000000000000000000003,),)
End Object
Begin Object Class=/Script/BlueprintGraph.K2Node_CallFunction Name="K2Node_CallFunction_0"
   FunctionReference=(MemberParent="/Script/CoreUObject.Class'/Script/Engine.Actor'",MemberName="SetActorHiddenInGame")
   NodePosX=320
   NodeGuid=10000000000000000000000000000004
   CustomProperties Pin (PinId=10000000000000000000000000000003,PinName="execute",PinType.PinCategory="exec",LinkedTo=(K2Node_CustomEvent_0 10000000000000000000000000000002,),)
   CustomProperties Pin (PinId=10000000000000000000000000000005,PinName="then",Direction="EGPD_Output",PinType.PinCategory="exec",)
   CustomProperties Pin (PinId=10000000000000000000000000000006,PinName="self",PinType.PinCategory="object",PinType.PinSubCategoryObject="/Script/CoreUObject.Class'/Script/Engine.Actor'",)
   CustomProperties Pin (PinId=10000000000000000000000000000007,PinName="bNewHidden",PinType.PinCategory="bool",DefaultValue="true",)
End Object
"""
assert pd.write_graph(bp, False, graph) == 2
function = graph.replace("K2Node_CustomEvent", "K2Node_FunctionEntry").replace(
    'CustomFunctionName="HideTest"', 'FunctionReference=(MemberName="ShowTest")\n   ExtraFlags=201457664')
function = function.replace('DefaultValue="true"', 'DefaultValue="false"').replace("10000000", "20000000")
assert pd.write_functions(bp, ["ShowTest", "88888888111111112222222233333333", function])
macro = """Begin Object Class=/Script/BlueprintGraph.K2Node_Tunnel Name="K2Node_Tunnel_0"
   bCanHaveOutputs=True
   NodeGuid=55555555222222223333333344444444
End Object
Begin Object Class=/Script/BlueprintGraph.K2Node_Tunnel Name="K2Node_Tunnel_1"
   bCanHaveInputs=True
   NodePosX=400
   NodeGuid=55555555222222223333333344444445
End Object
"""
extra = graph.replace("HideTest", "HideAgain").replace("10000000", "30000000")
assert pd.write_functions(bp, ["Macro:MyMacro", "44444444111111112222222233333333", macro,
                               "Event:OtherEvents", "55555555111111112222222233333333", extra])
assert pd.compile_checked(bp)
assert "HideAgain" in "".join(pd.read_functions(bp))
assert lib.save_loaded_asset(bp, False)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
assert level.new_level("/Game/Maps/Test")
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
a = actors.spawn_actor_from_class(bp.generated_class(), u.Vector(1,2,3))
a.set_actor_label("Logic")
light = actors.spawn_actor_from_class(u.PointLight, u.Vector(40,70,100))
light.light_component.set_editor_property("intensity", 2468.0)
light.light_component.set_editor_property("light_color", u.Color(r=231, g=127, b=38, a=255))
camera = actors.spawn_actor_from_class(u.CameraActor, u.Vector(-500, 60, 120))
camera.camera_component.set_editor_property("field_of_view", 62.0)
assert level.save_current_level()
u.log("PD_FIXTURE_OK")
