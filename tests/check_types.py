"""Check T3D type and interface parsing without a running Unreal editor."""
import ast
from pathlib import Path
import re

source = ast.parse((Path(__file__).parents[1] / "bridge.py").read_text(encoding="utf-8"))
source.body = [f for f in source.body if isinstance(f, ast.FunctionDef) and f.name in
               ("check", "type_data", "interface_data", "interface_signature")]
exec(compile(source, "bridge.py", "exec"))

enum = type_data("/Game/Choice", "UserDefinedEnum", """
   UniqueNameIndex=7
   DisplayNameMap=(("NewEnumerator6", "Café"),("NewEnumerator1", "Test"))
""")
assert enum["entries"] == ["NewEnumerator6", "NewEnumerator1"]
assert enum["next_id"] == 7
struct = type_data("/Game/Settings", "UserDefinedStruct", """
      UniqueNameId=3
      VariablesDescriptions(0)=(FriendlyName="Choice",SubCategoryObject="/Script/Engine.UserDefinedEnum'/Game/Choice.Choice'")
   Guid=613F589401234567890ABCDEF0123456
""")
assert struct["deps"] == ["/Game/Choice"]
data = interface_data("/Game/Action", """
Begin Object Class=/Script/Engine.Blueprint Name="Action"
   Begin Object Class=/Script/Engine.EdGraph Name="Apply"
      Begin Object Class=/Script/BlueprintGraph.K2Node_FunctionEntry Name="Entry"
      End Object
   End Object
   Begin Object Name="Apply"
      Begin Object Name="Entry"
         CustomProperties UserDefinedPin (PinName="Item",PinType=(PinCategory="int"),DesiredPinDirection=EGPD_Output)
      End Object
      GraphGuid=613F589401234567890ABCDEF0123456
   End Object
   FunctionGraphs(0)="/Script/Engine.EdGraph'Apply'"
End Object
""")
assert interface_signature(data["functions"])[0][2] == [("Item", "int", "EGPD_Output")]
