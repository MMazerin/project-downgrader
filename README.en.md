# Project Downgrader

[Français](README.fr.md) · **English** · [Release notes](README.md#english)

**Windows x64 · UE 5 · English / Français · 0.13.0-beta.3**

Recover a scene and simple Actor Blueprints from a newer Unreal Engine project in an older editor. Project Downgrader creates a separate project, rebuilds supported content, then restarts the target editor to check what actually loads. It leaves the original files in place.

### Release notes 0.13.0-beta.3

**Selective recovery beta targeting Unreal Engine 5.1.** The features below require a native helper matching the target build. Back up the project, close editors and test outside production. Compilation and reload checks cannot guarantee visual or audio fidelity.

- **Blueprints** — The text bridge reconstructs data schemas, instances of PrimaryDataAsset subclasses and supported child actor, Niagara and Text3D components. Data classes omit their functions. Graphs depending on macros, missing functions or third-party modules may fail. Compiler messages are linked to identified Blueprints in the report. Text3D is enabled in the copies if requested by the project and available in both supported installations. Check fonts, alignment and styles.
- **Niagara** — For selected sprite stacks, the tool follows module links, restores selected spawn and lifetime parameters and compiles the system. This step uses the CascadeToNiagaraConverter plugin shipped with UE 5.1 and offscreen rendering. The machine must support running the editor with rendering enabled. Check omitted emitters, materials, dynamic inputs, curves and motion. Standalone emitters and custom scripts remain archived.
- **MetaSounds** — For compatible single-page patches and sources, the tool transfers variables, reconnects inputs and reroutes, and translates default values. UE 5.1 builds the graph before saving and after reopening. The report lists omitted interfaces and any downgrade from Random Get 1.1 to 1.0. Audition routing, spatialization, triggers and mixing. If reconstruction fails, a fallback Sound Cue may provide a sample preview.

### Release notes 0.12.0-beta.2

If Unreal reports no writable cache nodes on startup and recommends an in-memory cache, the tool retries once. The initial log remains in `Transit/*-cache.log`.

With a matching UE 5.1 helper and a source using the text bridge, the tool also handles selected Blueprints derived from `StaticMeshActor`. It checks inherited meshes, material overrides, supported components and graph compilation. Test skipped branches, child actors and effects in play mode.

- **Niagara** — Material-linked parameter collections can recover identified scalars and colors, including additional values of known types. Reload checks compare the link, namespace, names, types and values. For sprite systems, see version 0.13 above.
- **MetaSounds** — For unreconstructed sources with 1 to 32 direct references to available Sound Waves, the tool attempts a separate Sound Cue under `/Game/PD_Audio`. It previews samples without restoring mixing, modulation or triggers. The first sound is the default branch. The integer parameter `SampleIndex` selects subsequent sounds starting at 0. The MetaSound remains classified as failed.
- **Local archives** — In `Transit`, each `graph-N.json` records the source path, detected references and emitter names or samples found. The `shader-N.t3d` file retains the exported text. These files can be large and confidential. Keep them with the working copy.

### Release notes 0.11.0-beta.1

**Selective recovery beta.** Verification checks disk reloads and selected properties. It cannot guarantee rendering, gameplay behavior or complete project conversion.

Maps now load engine assets directly and preserve light color channels. UE 5.1 internal timeline curves can be referenced by level actors after compilation. To open a report directly, use `Downgrader.exe --report "D:\Recovery\Bilan-Report.json"`.

In **View report**, filter by status, search for a path or diagnostic and select a row for details. At startup this button can also open an existing `Bilan-Report.json` file. Diagnostics retain the language used during conversion. The text report remains in the output directory. Choose a destination without symbolic links or junctions.

Each inventoried file appears once in the JSON report. The four counts are mutually exclusive. The text report’s “Reloaded” total combines `reloaded` (no issues reported) and `partial` (issues reported). The other states are `failed` and `unverified`. General warnings appear in `warnings`. Keep reports local because they contain working paths.

Append `--strict` as the last command-line argument. Exit code 0 means no issues reported, 2 means manual review required and 1 means processing failed. Without this option, completed runs with issues still return 0. In PowerShell, wait for the Windows application with `Start-Process -Wait -PassThru` and read `ExitCode`.


## Quick start

1. Install .NET Desktop Runtime 8 x64 and both editor versions with PythonScriptPlugin and EditorScriptingUtilities available. Use a trusted project, back it up and close it. Work offline from any live production.
2. Run `Downgrader.exe`. Select **English** or **Français** at the top right. The choice is saved locally. Windows dialogs and engine diagnostics may use their own language.
3. Pick the source `.uproject`, an older target and a short local output path outside the source tree. Allow several times the size of Content. Avoid links and junctions.
4. Click **Rebuild a copy**. Three editor processes run in sequence. **View report** opens the detailed results. Discard interrupted copies.
5. Open `Recovered/Recovered.uproject` in the matching editor and load the map manually. Inspect it alongside the original before use.

## What survives

| Content | Coverage |
| --- | --- |
| Decals and fog | Decal material, size, visibility, transform and sort order. Basic exponential fog settings. Reports identify actors and properties that differ. |
| UMG interfaces targeting UE 5.1 | Standard control hierarchy and supported styling properties. Check slots and resource references. Events, bindings, animations and custom controls are excluded. |
| Supporting assets targeting UE 5.1 | Material parameter collections, 2D, cube and volume render targets, runtime virtual textures, physical materials, sound classes and audio buses. Audio links are restored after creation. Review rejected settings and check behavior in the engine. |
| Static meshes and simple levels | FBX geometry and loaded StaticMeshActor labels, mesh references and world transforms |
| Actor Blueprints | Direct children of Actor, event pages, local macro graphs, construction script, simple functions, primitive variables, scene and static mesh components. Requires matching native helpers at both ends. |
| UE 5.1 without a source helper | Rebuilds compatible Blueprint interfaces and checks function signatures. For direct Actor children, preserves eligible scene and static mesh components as visual assemblies. The tool attempts compatible event graphs, variables, functions and float timelines. Check instance overrides, missing branches and dependencies in the report. |
| User types and tables | The UE 5.1 helper restores enum entries from the display map, struct fields and user-struct-backed tables. Check numeric enum order, defaults, soft references and cell values manually. Table validation compares row names. |
| Lights and cameras | Point, spot, rectangular and directional lights with selected properties. CameraActor field of view and aspect ratio. |
| Materials | With the matching Epic UE 5.1 helper, rebuilds material and function expressions from Unreal text exports, restores dependencies before consumers and compares node types and connections after reload. Other targets use supported direct inputs. Mesh slots and overrides are transferred by index. |
| Material instances | Restores parents before children and attempts scalar, vector and texture overrides. The 5.1 helper also attempts global static switches. Layer stacks are excluded. When the legacy FBX Phong parent is missing, the tool uses the available Interchange Phong parent and reports the substitution. |
| Texture2D and SoundWave | Experimental TGA and WAV round trips |
| Level sequences | Integer-frame transform keys and defaults on existing actors matched by unique label in a single reconstructed level. Check interpolation, cuts and binding identity manually. |
| Other Blueprint classes, macro libraries, unsupported timeline types, skeletal animations, landscapes and World Partition | Manual work required. Only loaded actors are considered. |
| Aximmetry and Pixotope | Experimental static set recovery. Cameras, tracking, video I/O, compositing, calibration, custom actors and show configuration require manual setup. |

For standard Epic builds with a matching reader, older .uasset files saved before the target minor version can be copied unchanged if their indexed content dependencies are also eligible. The target checks that they load. This cannot guarantee plugin and script compatibility. The tool scans packages under Content. Source code, shader source, INI files and plugin descriptors from Source, Config and Plugins are copied into a separate private Porting folder when present. Keep it local, as project configuration may contain credentials. These files are never built or activated automatically. It does not convert C++, plugins, project settings or external data. Geometry, shading, collisions, LODs, UVs and dependencies may differ. Even an empty map can load successfully. See [Epic’s asset versioning guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine).

### Blueprint scope

Only use trusted local projects. Loading a level or spawning an actor can execute its construction script. The editor helper uses Unreal graph text, reconstructs the supported fields, compiles the new class and checks it after reloading. The report always flags Blueprints for review. A passing check cannot guarantee identical wiring or gameplay. Test actual behavior before relying on the copy.

Matching helpers were built for Epic UE 5.9.0, 5.8.4 and 5.1.1. The engine BuildId must match. Studio builds do not load these helpers. Complex references between Blueprints, scene overrides, inheritance, custom C++ classes, replication, widgets, animation and level Blueprints need manual work. Intermediate graph text appears in Transit/export.json when available. The tool archives the generated target helper in Transit after verification.

## Read the report

**Failed** lists packages that failed export, import or verification. **Partial** is a subset of reloaded packages with known losses. **Unverified** identifies items without a completed check. Each recorded issue includes a package path, stage and reason where available. Review general warnings separately. The report cannot identify every visual or behavioral difference.

Keep `Transit` for intermediate files, manifests, reimport paths and logs. `Snapshot` holds the working copy. Keep both private. Errors before the editor stages, such as a failed file copy, appear in the application log.

## Engine discovery

Epic installations are detected under `Epic Games/UE_5.x` or `Program Files/Epic Games/UE_5.x` on fixed drives. Broadcast editors must be registered under the current Windows user's Unreal Engine Builds key. The source EngineAssociation must match an installation. A broadcast source is restricted to its own family. The target UE minor version must be lower. Aximmetry Composer and Pixotope show files are outside scope.

Pixotope commandlets skip LatencyCalibration for headless shader compatibility. This does not change the installed plugin. The tool requests `-DisablePipInstall`, but Pixotope 26.2.1 still installed Python dependencies under the working project's Intermediate directory. Allow extra disk space and startup time. The editor may access package repositories. See [Pixotope engine differences](https://help.pixotope.com/phc/26.2/pixotope-engine-vs-unreal-engine).

### Test coverage

These are headless checks on synthetic content. They do not validate rendering or live production.

| Source | Target | Reloaded from disk |
| --- | --- | --- |
| UE 5.9.0 | UE 5.8.4 and 5.1.1 | Simple level, mesh and constant RGB material |
| Aximmetry 2026.3.1 | Aximmetry 2026.2.0 | Simple level, mesh and constant RGB material |
| Pixotope 26.2.1 | Pixotope 25.2.4 | Simple level, mesh and constant RGB material |

Other version pairs and migrations from Epic to broadcast editors are untested.

Material graph checks do not validate pixels, shader compilation, every output pin or all property values. Inspect the result in the target renderer. In UE 5.1 the editor cannot safely create dynamic parameter nodes inside functions. These nodes are skipped and reported. The tool uses local text exports in Transit, which may contain project-specific data. Keep that folder private.

## Development

Build locally with a compatible .NET SDK, installed UE editors and Visual Studio C++ toolchains. Run the native builds first. The .NET build embeds their editor DLLs and manifests. Without them the application falls back to asset recovery without Blueprint graphs. The integration test checks source hashes, both report languages, the material instance, a Blueprint event and a function after removing the helper. UE 5.1 uses MSVC 14.38 in the build script. Adjust the toolchain and engine root to match your workstation.

```powershell
foreach ($version in '5.9','5.8','5.1') { ./Native/build.ps1 -Version $version }
dotnet publish -c Release -o dist -r win-x64 --self-contained false -p:PublishSingleFile=true -p:DebugType=None
./tests/smoke.ps1
```

For headless use, pass the target EngineAssociation and optionally `en` or `fr`. A zero exit code means processing completed. Check the report for losses.

```powershell
dotnet bin/Release/net8.0-windows/Downgrader.dll "D:\Project\Project.uproject" 5.8 "D:\Recovery" en
```

### Offline plugin audit

Run `Downgrader.exe --audit Project.uproject new-report.txt en` (or `fr`). Lists ASCII module references found within the first 512 KiB of each map and asset under Content for plugins declared in the local Plugins directory. An empty result does not prove compatibility. No editor is launched.

### Compare runs and free disk space

From the repository, run `python tests/compare_runs.py old/PD_... new/PD_...` on two outputs with the same inventory. The test flags assets that no longer reload, missing compiled Blueprint functions and lost event or construction graphs. It does not compare node behavior or rendering.

After closing the editors and validating the copy, you can remove the temporary `Snapshot` folder if you keep the original project. Keep `Recovered`, `Porting`, the reports and `Transit` for reimport files, logs and graph archives. Check for local edits before deleting an earlier conversion.
