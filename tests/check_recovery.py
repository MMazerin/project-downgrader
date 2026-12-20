"""Contrôles des conversions partielles / Partial recovery regression tests."""
import ast
import math
import os
import re
import struct
from pathlib import Path

source = ast.parse((Path(__file__).parents[1] / "bridge.py").read_text(encoding="utf-8"))
names = {"graph_archive", "collection_values", "check", "msg", "shader_order", "verify"}
source.body = [f for f in source.body if isinstance(f, ast.FunctionDef) and f.name in names]
exec(compile(source, "bridge.py", "exec"))

mpc = """   ScalarParameters(0)=(ParameterName="Density")
   VectorParameters(0)=(ParameterName="Tint")
"""
text = """   Parameters(0)=(VarData=(0,0,128,63),Name="NPC.FX.Density",TypeDefHandle=(RegisteredTypeIndex=74))
   Parameters(1)=(VarData=(0,0,0,0,0,0,128,63,0,0,0,0,0,0,128,63),Name="NPC.FX.Tint",TypeDefHandle=(RegisteredTypeIndex=97))
   Parameters(2)=(VarData=(0,0,0,63),Name="NPC.FX.Extra",TypeDefHandle=(RegisteredTypeIndex=74))
"""
expected = ["NPC.FX.Density", "float", "1", "NPC.FX.Extra", "float", "0.5",
            "NPC.FX.Tint", "color", "(R=0,G=1,B=0,A=1)"]
assert collection_values(text, "FX", mpc) == expected
assert collection_values(text.replace("74", "136").replace("97", "114"), "FX", mpc) == expected
for bad in (text.replace("97", "74"), text.replace("NPC.FX", "NPC.Unknown"),
            text.replace("63),Name=", "63,0),Name="), text.replace("VarData", "Unknown")):
    try:
        collection_values(bad, "FX", mpc)
        raise AssertionError("Invalid collection accepted")
    except (RuntimeError, struct.error):
        pass

report = []
files = {}
write = files.__setitem__
name = "/Game/Test/Sound"
wave = "/Game/Test/Clip.Clip"
sample = "/Script/Engine.SoundWave'" + wave + "'"
row = graph_archive(name, "MetaSoundSource", sample + " " + sample, 9)
assert row["waves"] == [wave] and row["cue"] == "/Game/PD_Audio/Test/Sound"
assert files["graph-9.json"]["waves"] == [wave]
clip = dict(path="/Game/Test/Clip", kind="SoundWave")
assert shader_order([row, clip]) == [clip, row]
class Fake:
    def load_asset(self, path):
        return path == row["cue"]
    def wave_selector(self, obj, paths, verify):
        return obj and verify and paths == [wave]
assets = Fake()
helper = lambda: assets
assert verify(row) is None
assert report[-1][-1] == row["cue"]
try:
    graph_archive("/Game/FX", "NiagaraSystem", '   EmitterHandles(0)=(Name="Rain",Id=0)', 10)
    raise AssertionError("Unconverted Niagara system counted")
except ValueError:
    assert files["graph-10.json"]["emitters"] == ["Rain"]
