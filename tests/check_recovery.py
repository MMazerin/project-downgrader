"""Contrôles des conversions partielles / Partial recovery regression tests."""
import ast
import math
import json
import os
import re
import struct
from pathlib import Path

source = ast.parse((Path(__file__).parents[1] / "bridge.py").read_text(encoding="utf-8"))
names = {"available_components", "effect_data","effect_plan","ms_parts","ms_fields","ms_defaults","ms_pack","patch_data","data_fields","graph_archive", "collection_values", "check", "msg", "shader_order", "verify"}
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

# Conserver les séparateurs dans les textes / Keep separators inside quoted literals.
assert ms_fields('(A="(a,b)",B=(C=1,D=2))') == {"A": '"(a,b)"', "B": "(C=1,D=2)"}
assert ms_defaults("DefaultLiteral=(Type=Invalid),Defaults=((Literal=(AsNumDefault=1)))") == "DefaultLiteral=(AsNumDefault=1)"
assert data_fields("   Speed=0.25\n   Label Text=\"x\"\n   Layers(2)=42") == [
    ["Speed",-1,"0.25"],["Label Text",-1,'"x"'],["Layers",2,"42"]]
for invalid in ("(A=1,A=2)", "(A=1", '(A="abc)', "(A=1)(B=2)"):
    try:
        ms_fields(invalid)
        raise AssertionError("Invalid graph accepted")
    except (ValueError,RuntimeError):
        pass
mock = dict(sprite=True, modules=[["EMITTER_UPDATE", "/Niagara/Modules/Emitter/SpawnRate.SpawnRate", "SpawnRate"],
                                 ["PARTICLE_SPAWN","Test.InitializeParticle","Init"],
                                 ["PARTICLE_UPDATE","Test.ParticleState","State"]],
            values={"SpawnRate":{"SpawnRate":10.0}})
assert effect_plan([mock, dict(mock,sprite=False), dict(mock,values={})]) == [mock]

# Vérifier le recâblage des entrées / Verify input rewiring.
def node(key, cls, incoming, outgoing):
    return "(ID=%s,ClassID=%s,Interface=(Inputs=((TypeName=\"Float\",VertexID=%s)),Outputs=((TypeName=\"Float\",VertexID=%s))))" % (key,cls,incoming,outgoing)


def edge(a, pin_a, b, pin_b):
    return "(FromNodeID=%s,FromVertexID=%s,ToNodeID=%s,ToVertexID=%s)" % (a,pin_a,b,pin_b)


def dependency(key, kind, name):
    return "(ID=%s,Metadata=(Type=%s,ClassName=%s))" % (key,kind,name)


nodes = ",".join([node("A","X","1","2"),node("B","Y","3","4"),node("C","Z","5","6")])
edges = edge("A","2","B","3")+","+edge("B","4","C","5")
deps = ",".join([dependency("X","Input",'(Name="Float")'),
                 dependency("Y","Template",'(Namespace="UE",Name="Input",Variant="Template")'),
                 dependency("Z","Output",'(Name="Float")')])
sample = "   RootMetaSoundDocument=(RootGraph=(Interface=(),PagedGraphs=((Nodes=(%s),Edges=(%s)))),Dependencies=(%s))" % (nodes,edges,deps)
result = patch_data(sample)
assert result["nodes"]==2 and result["edges"]==1
assert edge("A","2","C","5") in result["document"] and "Template" not in result["document"]
interfaces = '((Name="UE.OutputFormat.Stereo",Number=(Major=1)),(Name="UE.Source",Number=(Major=1,Minor=1)),(Name="UE.Listener.Orientation",Number=(Major=1)))'
audio = sample.replace("RootGraph=", "Interfaces="+interfaces+",RootGraph=").replace(
    "Nodes=(", 'Style=(),Variables=((Name="Gain")),Nodes=(').replace(
    'Name="Input",Variant="Template"', 'Name="Reroute"')
translated = patch_data(audio, True)
assert translated["output"] == "STEREO" and translated["edges"] == 1
assert 'Variables=((Name="Gain"))' in translated["document"]
assert "Style=" not in translated["document"] and "Reroute" not in translated["document"]
assert "UE.Listener.Orientation" in translated["excluded_interfaces"][0]
assert "UE.Source" in translated["document"] and "UE.Listener.Orientation" not in translated["document"]
try:
    patch_data(sample, True)
    raise AssertionError("Missing source interface accepted")
except RuntimeError:
    pass
try:
    patch_data(sample.replace("NodeID=A","NodeID=Missing"))
    raise AssertionError("Dangling link accepted")
except (KeyError,RuntimeError):
    pass

# Respecter le sens des connexions Niagara / Follow Niagara links upstream.
sample = """   Begin Object Name="Fx_0"
      Begin Object Name="NiagaraNodeOutput_0"
         ScriptType=ParticleUpdateScript
         CustomProperties Pin (PinName="Out",LinkedTo=(NiagaraNodeFunctionCall_0 F,))
      End Object
      Begin Object Name="NiagaraNodeFunctionCall_0"
         FunctionScript="/Script/Niagara.NiagaraScript'/Niagara/Modules/Update/State.State'"
         FunctionDisplayName="State"
         CustomProperties Pin (PinName="InputMap",LinkedTo=(NiagaraNodeFunctionCall_1 G,))
      End Object
      Begin Object Name="NiagaraNodeFunctionCall_1"
         FunctionScript="/Script/Niagara.NiagaraScript'/Niagara/Modules/Update/Move.Move'"
         FunctionDisplayName="Move"
      End Object
   End Object
   EmitterHandles(0)=(Name="Demo",VersionedInstance=(Emitter="/Script/Niagara.NiagaraEmitter'Fx_0'"))
"""
assert [m[-1] for m in effect_data(sample)[0]["modules"]] == ["Move","State"]

report = []
mesh = ["component", "Wire", "StaticMeshComponent", "", "", "/Game/M.M"]
fx = ["component", "FX", "NiagaraComponent", "", "", "/Game/S.S|1"]
child = ["component", "Child", "SceneComponent", "FX", "", ""]
row = {"fields": ["Actor"] + mesh + fx + child, "path": "/Game/Demo"}
assert available_components(row, lambda p: p == "/Game/S") == row["fields"]
assert available_components(row, lambda p: False) == ["Actor"] + mesh
assert [r[1] for r in report] == ["FX", "Child"]
