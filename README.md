# Project Downgrader

**0.13.0-beta.3 · Windows x64 · Unreal Engine 5**
[Guide complet en français](README.fr.md) · [Full English guide](README.en.md) · [Compilation / Build](#compilation--build)

## Français

Project Downgrader reconstruit les éléments compatibles d’un projet Unreal Engine 5 dans un éditeur plus ancien. Le logiciel crée une copie séparée, puis relance l’éditeur cible pour vérifier les fichiers sur disque.

### Démarrage

1. Installer .NET Desktop Runtime 8 x64 et les deux éditeurs avec PythonScriptPlugin, EditorScriptingUtilities et SequencerScripting. Utiliser uniquement des projets de confiance. Les scripts de construction peuvent s’exécuter.
2. Sauvegarder et fermer le projet. Travailler hors antenne. Prévoir plusieurs fois la taille de Content en espace libre.
3. Lancer `Downgrader.exe`, sélectionner le fichier `.uproject`, une version antérieure et un chemin local court hors du projet. Le premier lancement se fait en français. Le choix de langue est mémorisé.
4. Lire `Rapport.txt` ou `Report.txt`. Ouvrir `Recovered/Recovered.uproject` avec l’éditeur cible. Charger les cartes, vérifier les matériaux et tester les événements en jeu.

### Notes de version 0.13.0-beta.3

**Bêta de récupération sélective vers Unreal Engine 5.1.** Les fonctions ci-dessous nécessitent le module natif correspondant au moteur cible. Sauvegarder le projet, fermer les éditeurs et tester hors production. La compilation et le rechargement ne garantissent pas la fidélité visuelle ou sonore.

- **Blueprints** — La passerelle texte reconstruit des schémas de données, des instances de classes dérivées de PrimaryDataAsset et des composants enfants, Niagara et Text3D compatibles. Les classes de données ne récupèrent pas leurs fonctions. Les graphes dépendant de macros, de fonctions absentes ou de modules tiers peuvent échouer. Le rapport associe les messages du compilateur aux Blueprints identifiés. Text3D est activé dans les copies si le projet le demande et que les deux installations prises en charge le proposent. Contrôler les polices, l’alignement et les styles.
- **Niagara** — Pour certaines piles de sprites, le logiciel suit les liaisons de modules, restitue des paramètres de génération et de durée de vie puis compile le système. Cette étape utilise le module CascadeToNiagaraConverter fourni avec UE 5.1 et le rendu hors écran. Elle nécessite une machine capable de lancer l’éditeur avec son moteur de rendu. Contrôler les émetteurs omis, les matériaux, les entrées dynamiques, les courbes et le résultat animé. Les émetteurs autonomes et scripts personnalisés restent archivés.
- **MetaSounds** — Pour les patches et sources à page unique compatibles, le logiciel transfère les variables, reconnecte les entrées et les nœuds de redirection et adapte les valeurs par défaut. UE 5.1 construit le graphe avant sauvegarde et après réouverture. Le bilan signale les interfaces exclues et le passage éventuel de Random Get 1.1 à 1.0. Vérifier à l’écoute le routage, la spatialisation, les déclencheurs et le mixage. Si la reconstruction échoue, un Sound Cue de secours peut permettre d’écouter les échantillons.

### Notes de version 0.12.0-beta.2

Si Unreal signale au démarrage que son cache ne possède aucun emplacement accessible en écriture et recommande un cache en mémoire, le logiciel réessaie une fois. Le premier journal reste dans `Transit/*-cache.log`.

Avec le module UE 5.1 correspondant et une source utilisant la passerelle texte, le logiciel traite aussi certains Blueprints dérivés de `StaticMeshActor`. Il contrôle le maillage hérité, les matériaux réaffectés, les composants compatibles et la compilation des graphes. Vérifier les branches écartées, les acteurs enfants et les effets en jeu.

- **Niagara** — Les collections liées à une collection de paramètres de matériaux peuvent retrouver les scalaires et couleurs identifiés, y compris les valeurs supplémentaires dont le type est connu. La relecture compare le lien, le préfixe, les noms, les types et les valeurs. Pour les systèmes de sprites, voir la version 0.13 ci-dessus.
- **MetaSounds** — Pour les sources non reconstruites ayant de 1 à 32 références directes à des Sound Waves disponibles, un Sound Cue distinct est tenté dans `/Game/PD_Audio`. Il sert à écouter les échantillons, sans recréer mixage, modulation ou déclencheurs. Le premier son est la branche par défaut. Le paramètre entier `SampleIndex` sélectionne les suivants à partir de 0. Le MetaSound reste classé en échec.
- **Archives locales** — Dans `Transit`, chaque fichier `graph-N.json` indique le chemin source, les références détectées, les noms des émetteurs ou les échantillons trouvés. Le fichier `shader-N.t3d` conserve le texte exporté. Ces données peuvent être volumineuses et confidentielles. Les garder avec la copie de travail.

### Notes de version 0.11.0-beta.1

**Bêta de récupération sélective.** La vérification contrôle le rechargement sur disque et certaines propriétés. Elle ne garantit ni le rendu, ni la logique en jeu, ni une conversion intégrale.

Les cartes utilisent le chargement direct des ressources du moteur et conservent les canaux des couleurs des lumières. Les courbes internes de timeline UE 5.1 peuvent être référencées par les acteurs des niveaux après compilation. Pour ouvrir directement un bilan, utiliser `Downgrader.exe --report "D:\Recuperation\Bilan-Report.json"`.

Dans **Voir le rapport**, choisir un état, chercher un chemin ou un diagnostic et sélectionner une ligne pour lire les détails. Au démarrage, ce bouton ouvre aussi un fichier `Bilan-Report.json` existant. Les diagnostics conservent la langue de la conversion. Le rapport texte reste disponible dans le dossier de sortie. Choisir une destination sans lien symbolique ni jonction.

Chaque fichier inventorié apparaît une seule fois dans le JSON. Les quatre compteurs sont exclusifs. Le total « Relus » du rapport texte additionne `reloaded` (sans signalement) et `partial` (avec réserves). Les autres états sont `failed` et `unverified`. Les avertissements généraux figurent dans `warnings`. Garder ces fichiers en local, ils contiennent des chemins de travail.

En ligne de commande, ajouter `--strict` en dernier. Code 0 si aucun écart n’a été signalé, 2 si une vérification manuelle est requise, 1 si le traitement échoue. Sans cette option, une conversion terminée avec réserves renvoie toujours 0. Avec PowerShell, attendre le programme Windows avec `Start-Process -Wait -PassThru` et lire `ExitCode`.

### Notes de version 0.10.0

Les cartes récupèrent les décalques compatibles, leur matériau, leur taille et leur ordre de tri, ainsi que certains réglages du brouillard exponentiel. Le contrôle des scènes compare les orientations avec une tolérance de 0,001° et indique les acteurs et propriétés en écart. Deux écritures différentes du même angle sont acceptées.

Vers UE 5.1 avec le module correspondant, la reconstruction UMG porte sur la hiérarchie des contrôles standard et certaines propriétés de présentation. Vérifier les polices, textures, emplacements et styles à l’écran. Les animations, les événements, les contrôles personnalisés et les liaisons dynamiques ne sont pas reconstruits. Les ressources auxiliaires sont vérifiées séparément après sauvegarde.

### Notes de version 0.9.0

Pour une cible Epic 5.1 avec le module correspondant, la passerelle texte tente de reconstruire les variables, fonctions, événements et timelines à pistes flottantes des Blueprints Actor compatibles lorsque la source ne dispose pas du module natif. Elle traduit les fonctions pures et certains réglages média. Une branche de conversion de type facultative peut être omise si les deux chemins convergent vers le même appel final. Le rapport identifie cette perte. Les courbes flottantes, vectorielles et de couleur sont relues après sauvegarde. Une fonction absente ou une bibliothèque incomplète peut empêcher la compilation.

### Couverture et limites

- **Scènes** — Géométrie FBX, acteurs statiques chargés, transformations, certains paramètres des lumières et caméras, textures TGA et sons WAV. Les séquences transfèrent les transformations à images entières des acteurs identifiés par un libellé unique.
- **Blueprints** — Avec les modules natifs aux deux extrémités, prise en charge des enfants directs d’Actor, fonctions simples, événements, macros locales, script de construction, variables primitives et composants de scène ou de maillage statique. Sans module source, une compilation refusée peut laisser uniquement les composants. Les interfaces sont contrôlées après compilation.
- **Données** — Vers UE 5.1, vérifier les indices numériques des énumérations, les valeurs par défaut des structures et les cellules des tables. Le contrôle des tables compare les noms des lignes.
- **Matériaux** — Vers UE 5.1, comparaison des nœuds et connexions des matériaux et fonctions. Les autres cibles tentent les entrées directes. Contrôler les affectations, les commutateurs globaux et la substitution éventuelle du parent Phong. Les couches et les paramètres dynamiques internes aux fonctions restent exclus. La relecture sans rendu ne garantit ni la compilation des shaders ni l’apparence.
- **Éléments spécialisés** — Les widgets, Niagara, MetaSounds, paysages, animations squelettiques, World Partition et modules C++ ne sont pas entièrement transférés. Reconfigurer le tracking, la vidéo et les plugins de plateau.

### Rapport et confidentialité

Les éléments partiels sont inclus dans le total relu. Un code de sortie nul indique la fin du traitement. Une carte vide peut être lisible. Vérifier les échecs et les fichiers non contrôlés. Conserver `Transit` pour les journaux, manifestes, exports et chemins de réimportation. `Porting` conserve certains fichiers source, shaders, INI et descripteurs sans les activer. Ces dossiers peuvent contenir des données privées.

L’audit hors éditeur recherche les références ASCII aux modules des plugins locaux dans les premiers 512 Kio des cartes et assets. Un résultat vide ne garantit pas la compatibilité.

### Comparer deux essais et libérer de l’espace

Depuis le dépôt, exécuter `python tests/compare_runs.py ancien/PD_... nouveau/PD_...` sur deux sorties du même inventaire. Le test signale les fichiers qui ne se rechargent plus, les fonctions Blueprint compilées disparues et la perte des graphes d’événements ou de construction. Il ne compare ni le comportement des nœuds ni le rendu.

Après fermeture des éditeurs et validation de la copie, le dossier temporaire `Snapshot` peut être supprimé si le projet source est conservé. Garder `Recovered`, `Porting`, les rapports et `Transit` pour les fichiers de réimportation, les journaux et les archives des graphes. Vérifier les modifications locales avant de supprimer une conversion antérieure.

## English

Project Downgrader rebuilds supported Unreal Engine 5 content in an older editor. It creates a separate copy and restarts the target editor to check files on disk.

### Quick start

1. Install .NET Desktop Runtime 8 x64 and both editors with PythonScriptPlugin, EditorScriptingUtilities and SequencerScripting. Use trusted projects only. Construction scripts may execute.
2. Back up and close the project. Work offline from live production. Allocate several times the size of Content in free disk space.
3. Launch `Downgrader.exe`, choose the `.uproject`, an older version and a short local output path outside the project. The first launch defaults to French. The language choice is saved.
4. Read `Rapport.txt` or `Report.txt`. Open `Recovered/Recovered.uproject` with the target editor. Load the maps, inspect materials and test events in play mode.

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

### Release notes 0.10.0

Maps recover compatible decals, their materials, sizes and sort order, plus selected exponential fog settings. Scene checks compare orientations within 0.001° and identify the affected actors and properties. Different representations of the same angle are accepted.

For UE 5.1 with the matching helper, UMG recovery covers standard control hierarchies and selected presentation properties. Inspect fonts, textures, slots and styling on screen. Animations, events, custom controls and dynamic bindings are excluded. Supporting assets are checked separately after saving.

### Release notes 0.9.0

For Epic 5.1 targets with a matching helper, the text bridge attempts to rebuild variables, functions, events and float-track timelines for compatible Actor Blueprints when there is no native source helper. It adapts pure functions and selected media settings. An optional cast branch may be skipped if both paths converge on the same terminal call. The report identifies this loss. Float, vector and color curves are checked after saving. Missing functions or incomplete libraries may prevent compilation.

### Coverage and limits

- **Scenes** — FBX geometry, loaded static actors, transforms, selected light and camera settings, TGA textures and WAV audio. Sequences transfer whole-frame transforms for actors matched by unique labels.
- **Blueprints** — With matching native helpers at both ends, direct Actor children, simple functions, events, local macros, construction scripts, primitive variables and scene or static mesh components are supported. Without a source helper, a failed compile may leave only components. Interfaces are checked after compilation.
- **Data** — For UE 5.1, check numeric enum indices, struct defaults and table cells. Table checks compare row names.
- **Materials** — For UE 5.1, the tool compares nodes and connections in materials and functions. Other targets attempt direct inputs. Check assignments, global switches and any Phong parent substitution. Layer stacks and dynamic parameters inside functions are excluded. Headless checks cannot guarantee shader compilation or appearance.
- **Specialized content** — Widgets, Niagara, MetaSounds, landscapes, skeletal animation, World Partition and C++ modules are not fully transferred. Reconfigure tracking, video and studio plugins.

### Reports and privacy

Partial items are included in the reload count. A zero exit code means processing finished. Empty maps may still load. Review failures and unverified files. Keep `Transit` for logs, manifests, exports and reimport paths. `Porting` retains selected source files, shaders, INI files and descriptors without enabling them. These folders may contain private data.

The offline audit scans the first 512 KiB of each map and asset for ASCII references to local plugin modules. An empty result does not guarantee compatibility.

### Compare runs and free disk space

From the repository, run `python tests/compare_runs.py old/PD_... new/PD_...` on two outputs with the same inventory. The test flags assets that no longer reload, missing compiled Blueprint functions and lost event or construction graphs. It does not compare node behavior or rendering.

After closing the editors and validating the copy, you can remove the temporary `Snapshot` folder if you keep the original project. Keep `Recovered`, `Porting`, the reports and `Transit` for reimport files, logs and graph archives. Check for local edits before deleting an earlier conversion.

## Compilation / Build

**FR** Utiliser le SDK .NET 8 ou compatible, Visual Studio C++ et les éditeurs installés. Adapter le chemin Epic et la chaîne MSVC 14.38 utilisée pour UE 5.1. Compiler les modules avant la publication pour intégrer les DLL. Le BuildId doit correspondre. Les installations Epic sont détectées dans `Epic Games/UE_5.x` et `Program Files/Epic Games/UE_5.x`. Les éditions studio sont détectées via le registre. Les essais de scènes simples couvrent Epic 5.9 vers 5.8 et 5.1, Aximmetry 2026.3.1 vers 2026.2.0 et Pixotope 26.2.1 vers 25.2.4. Les traitements Pixotope désactivent LatencyCalibration dans le processus. Le moteur peut préparer des dépendances Python locales. Les logiciels studio ne chargent pas les modules Epic.

**EN** Use .NET SDK 8 or compatible, Visual Studio C++ and the installed editors. Adjust the Epic path and the MSVC 14.38 toolchain used for UE 5.1. Build helpers before publishing to embed the DLLs. BuildId must match. Epic installations are detected under `Epic Games/UE_5.x` and `Program Files/Epic Games/UE_5.x`. Studio editions are discovered through the registry. Simple scene tests cover Epic 5.9 to 5.8 and 5.1, Aximmetry 2026.3.1 to 2026.2.0 and Pixotope 26.2.1 to 25.2.4. Pixotope runs disable LatencyCalibration in the process. The engine may prepare local Python dependencies. Studio builds do not load Epic helpers.

```powershell
foreach ($version in '5.9','5.8','5.1') { ./Native/build.ps1 -Version $version }
dotnet publish -c Release -o dist -r win-x64 --self-contained false -p:PublishSingleFile=true -p:DebugType=None
./tests/smoke.ps1
./dist/Downgrader.exe --audit Project.uproject audit-fr.txt fr
./dist/Downgrader.exe --audit Project.uproject audit-en.txt en
./dist/Downgrader.exe "D:\Projet\Projet.uproject" 5.1 "D:\Recuperation" fr
./dist/Downgrader.exe "D:\Project\Project.uproject" 5.1 "D:\Recovery" en
```
