"""Vérification des acteurs et contrôles UMG / Scene and UMG checks."""
import ast
import math
import os
import re
from pathlib import Path

source = ast.parse((Path(__file__).parents[1] / "bridge.py").read_text(encoding="utf-8"))
names = {"actor_key", "same_orientation", "scene_differences", "fields_from_text", "widget_tree", "msg"}
source.body = [f for f in source.body if isinstance(f, ast.FunctionDef) and f.name in names]
exec(compile(source, "bridge.py", "exec"))
control_props = {"Text", "Padding"}
assert same_orientation([0, 0, 180], [0, 0, -180])
child = dict(kind="Blueprint", label="Fx37", child_of="Demo", blueprint="/Game/Fx")
assert not list(scene_differences([child], [dict(child, label="Fx1")]))
assert len(list(scene_differences([child], [child, child]))) == 1
assert len(list(scene_differences([child], [dict(child, child_of="Other")]))) == 2
assert same_orientation([30, 90, 30], [0, 90, 0])
assert not same_orientation([0, 0, 0], [0, 0.01, 0])
a = dict(kind="DecalActor", label="Light", rotation=[0, 0, 0], size=[5, 6, 9])
b = dict(a, size=[4, 6, 9])
assert not list(scene_differences([a, b], [b, a]))
assert "size" in list(scene_differences([a], [b]))[0][1]
assert len(list(scene_differences([a, b], [a]))) == 1
tree, skipped = widget_tree("""
Begin Object Name="HUD"
 Begin Object Name="WidgetTree"
  Begin Object Class=/Script/UMG.VerticalBox Name="Panel"
   Begin Object Class=/Script/UMG.VerticalBoxSlot Name="Slot"
    Content="/Script/UMG.TextBlock'HUD:WidgetTree.Caption'"
    Padding=(Top=4)
   End Object
   Slots(0)="/Script/UMG.VerticalBoxSlot'Slot'"
  End Object
  Begin Object Class=/Script/UMG.TextBlock Name="Caption"
   Text="Hello"
  End Object
  RootWidget="/Script/UMG.VerticalBox'Panel'"
 End Object
End Object
""")
assert not skipped and tree[1][:3] == ["Caption", "TextBlock", "Panel"]
assert tree[1][4] == [["Padding", -1, "(Top=4)"]]
