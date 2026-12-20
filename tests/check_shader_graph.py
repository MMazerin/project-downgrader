"""Regression checks for the text format without an installed editor."""
import ast
from pathlib import Path
import re

source = ast.parse((Path(__file__).parents[1] / "bridge.py").read_text(encoding="utf-8"))
source.body = [f for f in source.body if isinstance(f, ast.FunctionDef) and
               f.name in ("parse_shader", "shader_order", "switch_values")]
exec(compile(source, "bridge.py", "exec"))

sample = """
Begin Object Class=/Script/Engine.Material Name="Test"
   Begin Object Class=/Script/Engine.MaterialExpressionMultiply Name="Multiply_0"
   End Object
   Begin Object Name="TestEditorOnlyData"
      BaseColor=(Expression="/Script/Engine.MaterialExpressionMultiply'Test:Multiply_0'")
   End Object
   Begin Object Name="Multiply_0"
      ConstA=0.25
   End Object
End Object
"""
parsed = parse_shader(sample)
assert parsed["nodes"] == {"Multiply_0": "MaterialExpressionMultiply"}
assert parsed["fields"][0][:3] == ["@", "BaseColor", -1]
assert parsed["fields"][1] == ["Multiply_0", "ConstA", -1, "0.25"]
rows = [{"path": "child", "parent": "parent"}, {"path": "parent", "deps": ["func"]},
        {"path": "func"}, {"path": "a", "deps": ["b"]}, {"path": "b", "deps": ["a"]}]
assert [item["path"] for item in shader_order(rows)] == ["func", "parent", "child", "b", "a"]
assert switch_values('(StaticSwitchParameters=((Value=True,ParameterInfo=(Name="A"),bOverride=True),'
                     '(ParameterInfo=(Name="B"),bOverride=True)))') == [
    ("A", "", True, True), ("B", "", False, True)]
