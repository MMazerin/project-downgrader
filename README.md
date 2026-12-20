# Project Downgrader

**Windows x64 · UE 5 · English / Français · 0.2.0 alpha**

Recover a static set from a newer Unreal Engine project in an older editor. Project Downgrader creates a separate project, rebuilds supported content, then restarts the target editor to check what actually loads. It leaves the original files in place.

[Download the Windows preview](https://github.com/MMazerin/project-downgrader/releases/tag/v0.2.0-alpha.1) · [Guide en français](#français) · [Build and test](#development)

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
| Materials | Only a Constant3Vector connected directly to Base Color. Mesh slots are reassigned by index when available. Other channels and actor overrides are lost. |
| Texture2D and SoundWave | Experimental TGA and WAV round trips |
| Blueprints, material instances, animations, sequences, lights, landscapes and World Partition | Manual work required. Only loaded static actors are considered. |
| Aximmetry and Pixotope | Experimental static set recovery. Cameras, tracking, video I/O, compositing, calibration, custom actors and show configuration require manual setup. |

The tool scans packages under Content. It does not convert C++, plugins, project settings or external data. Geometry, shading, collisions, LODs, UVs and dependencies may differ. Even an empty map can load successfully. See [Epic’s asset versioning guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine).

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

## Français

L’application reconstruit les éléments pris en charge dans un nouveau projet. Elle relance le moteur cible pour vérifier les fichiers sur disque, sans rendu.

1. Installer .NET Desktop Runtime 8 x64 et les deux éditeurs avec PythonScriptPlugin et EditorScriptingUtilities. Travailler hors antenne sur un projet fiable, fermé et sauvegardé.
2. Lancer `Downgrader.exe`, sélectionner le français, le fichier `.uproject`, la cible et un dossier local hors du projet. Prévoir plusieurs fois la taille de Content en espace libre. Éviter les jonctions et chemins longs.
3. Cliquer sur **Reconstruire une copie** puis **Voir le rapport**. Les éléments partiels sont inclus dans le nombre de packages relus. Vérifier les échecs, les éléments non vérifiés et les avertissements. Le journal de l’application indique aussi les erreurs de copie.
4. Ouvrir `Recovered/Recovered.uproject` avec le bon éditeur, charger la carte manuellement et la comparer à l’original. Garder Transit pour les journaux et les réimports. Conserver Snapshot et Transit en local. Écarter toute copie interrompue.

Les meshes statiques, les transformations des StaticMeshActor chargés et les couleurs unies directement reliées à Base Color sont repris. Les textures et sons restent expérimentaux. Les matériaux complexes, Blueprints, séquences, lumières, plugins, réglages et code sont à reprendre. Une carte vide peut être relue avec succès.

Pour Aximmetry et Pixotope, sélectionner le projet Unreal associé à une version enregistrée sous Windows. Les projets de plateau restent dans leur famille de moteurs. Seuls les décors statiques sont visés. Caméras, tracking, flux vidéo, calibration et compositing doivent être reconfigurés. LatencyCalibration est ignoré uniquement pendant les commandes Pixotope.

Avec Pixotope 26.2.1, le moteur a installé des dépendances Python sous Intermediate malgré la demande de désactivation. Prévoir du temps, de l’espace disque et un éventuel accès aux dépôts de paquets.

## Development

Build from PowerShell with a compatible .NET SDK. The smoke test uses a synthetic map, a mesh, a simple material and an intentionally unsupported material instance. It checks the source hashes and both report languages.

```powershell
dotnet publish -c Release -o dist -r win-x64 --self-contained false -p:PublishSingleFile=true -p:DebugType=None
./tests/smoke.ps1
```

For headless use, pass the target EngineAssociation and optionally `en` or `fr`. A zero exit code means processing completed. Check the report for losses.

```powershell
dotnet bin/Release/net8.0-windows/Downgrader.dll "D:\Project\Project.uproject" 5.8 "D:\Recovery" en
```
