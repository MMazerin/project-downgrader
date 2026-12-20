# Project Downgrader

**English** · [Français — guide complet](README.fr.md)

**Windows x64 · UE 5 · English / Français · 0.8.0**

Recover a scene and simple Actor Blueprints from a newer Unreal Engine project in an older editor. Project Downgrader creates a separate project, rebuilds supported content, then restarts the target editor to check what actually loads. It leaves the original files in place.

[Previous Windows preview (0.2)](https://github.com/MMazerin/project-downgrader/releases/tag/v0.2.0-alpha.1) · [Guide en français](README.fr.md) · [Build and test](#development)

## Quick start

1. Install .NET Desktop Runtime 8 x64 and both editor versions with PythonScriptPlugin and EditorScriptingUtilities available. Use a trusted project, back it up and close it. Work offline from any live production.
2. Run `Downgrader.exe`. Select **English** or **Français** at the top right. The choice is saved locally. Windows dialogs and engine diagnostics may use their own language.
3. Pick the source `.uproject`, an older target and a short local output path outside the source tree. Allow several times the size of Content. Avoid links and junctions.
4. Click **Rebuild a copy**. Three editor processes run in sequence. **View report** opens the detailed results. Discard interrupted copies.
5. Open `Recovered/Recovered.uproject` in the matching editor and load the map manually. Inspect it alongside the original before use.

## What survives

| Content | Coverage |
| --- | --- |
| Static meshes and simple levels | FBX geometry and loaded StaticMeshActor labels, mesh references and world transforms |
| Actor Blueprints | Direct children of Actor, event pages, local macro graphs, construction script, simple functions, primitive variables, scene and static mesh components. Requires matching native helpers at both ends. |
| UE 5.1 without a source helper | Rebuilds compatible Blueprint interfaces and checks function signatures. For direct Actor children, preserves eligible scene and static mesh components as visual assemblies. Event logic, variables and instance overrides are excluded in this mode. Text exports in Transit are for inspection only. |
| User types and tables | The UE 5.1 helper restores enum entries from the display map, struct fields and user-struct-backed tables. Check numeric enum order, defaults, soft references and cell values manually. Table validation compares row names. |
| Lights and cameras | Point, spot, rectangular and directional lights with selected properties. CameraActor field of view and aspect ratio. |
| Materials | With the matching Epic UE 5.1 helper, rebuilds material and function expressions from Unreal text exports, restores dependencies before consumers and compares node types and connections after reload. Other targets use supported direct inputs. Mesh slots and overrides are transferred by index. |
| Material instances | Restores parents before children and attempts scalar, vector and texture overrides. The 5.1 helper also attempts global static switches. Layer stacks are excluded. When the legacy FBX Phong parent is missing, the tool uses the available Interchange Phong parent and reports the substitution. |
| Texture2D and SoundWave | Experimental TGA and WAV round trips |
| Level sequences | Integer-frame transform keys and defaults on existing actors matched by unique label in a single reconstructed level. Check interpolation, cuts and binding identity manually. |
| Other Blueprint classes, macro libraries, timelines, skeletal animations, landscapes and World Partition | Manual work required. Only loaded actors are considered. |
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

## Français

La version 0.8 prend en charge les énumérations, les structures utilisateur et les tables associées vers UE 5.1. Sans module natif source, elle tente de compiler les interfaces Blueprint et de restituer les composants visuels compatibles. Les assemblages visuels ne contiennent pas la logique Actor. Contrôler les indices numériques des énumérations et les valeurs des structures et des tables.

Avec le module natif UE 5.1 correspondant, la version 0.7 reconstruit les graphes de matériaux et de fonctions et compare les nœuds et connexions après relecture. Elle tente aussi de rétablir les commutateurs statiques globaux. Les couches et les paramètres dynamiques dans les fonctions restent exclus. Vérifier la compilation des shaders et le rendu dans l’éditeur cible. Les exports texte de Transit sont privés.

L’application reconstruit les éléments pris en charge dans un nouveau projet. Elle relance le moteur cible pour vérifier les fichiers sur disque, sans rendu.

1. Installer .NET Desktop Runtime 8 x64 et les deux éditeurs avec PythonScriptPlugin et EditorScriptingUtilities. Travailler hors antenne sur un projet fiable, fermé et sauvegardé.
2. Lancer `Downgrader.exe`, sélectionner le français, le fichier `.uproject`, la cible et un dossier local hors du projet. Prévoir plusieurs fois la taille de Content en espace libre. Éviter les jonctions et chemins longs.
3. Cliquer sur **Reconstruire une copie** puis **Voir le rapport**. Les éléments partiels sont inclus dans le nombre de packages relus. Vérifier les échecs, les éléments non vérifiés et les avertissements. Le journal de l’application indique aussi les erreurs de copie.
4. Ouvrir `Recovered/Recovered.uproject` avec le bon éditeur, charger la carte manuellement et la comparer à l’original. Garder Transit pour les journaux et les réimports. Conserver Snapshot et Transit en local. Écarter toute copie interrompue.

La version 0.5 récupère aussi certaines lumières, les caméras standard, les entrées simples des matériaux et le parent des instances. Les valeurs scalaires, vectorielles et textures des instances sont transférées si les paramètres existent sur la cible. Les commutateurs statiques, les matériaux complexes, les animations, les séquences, le code et les plugins restent à reprendre.

Les Blueprints directement dérivés de Actor sont expérimentaux. Le logiciel tente de transférer les pages d’événements, les macros locales, le script de construction, les fonctions simples, les variables élémentaires et les composants de scène ou de mesh statique. Les deux éditeurs Epic doivent disposer du module intégré correspondant exactement à leur build. Les bibliothèques de macros, timelines, références complexes et propriétés propres aux acteurs placés peuvent se perdre. Vérifier la logique en jeu. Utiliser uniquement des sources de confiance car les scripts de construction peuvent s’exécuter. Une carte vide peut être relue avec succès.

Pour Aximmetry et Pixotope, sélectionner le projet Unreal associé à une version enregistrée sous Windows. Les projets de plateau restent dans leur famille de moteurs. Seuls les décors statiques sont visés. Caméras, tracking, flux vidéo, calibration et compositing doivent être reconfigurés. LatencyCalibration est ignoré uniquement pendant les commandes Pixotope.

Avec Pixotope 26.2.1, le moteur a installé des dépendances Python sous Intermediate malgré la demande de désactivation. Prévoir du temps, de l’espace disque et un éventuel accès aux dépôts de paquets.

Pour les séquences, seules les transformations à images entières des acteurs identifiés par un libellé unique sont visées. Vérifier les liaisons et les courbes. Les assets antérieurs à la cible peuvent être conservés à l’identique si leurs dépendances de contenu le permettent.

Le dossier privé Porting conserve les sources C++, les shaders sources, les fichiers INI et les descripteurs de plugins disponibles. Ils ne sont ni compilés ni activés automatiquement. Garder ces fichiers de configuration en local.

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
