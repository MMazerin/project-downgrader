# Project Downgrader

**Français** · [English](README.en.md) · [Notes de version](README.md#français) · Windows x64 · Unreal Engine 5 · 0.13.0-beta.3

Project Downgrader reconstruit une scène et certains Blueprints Actor dans une version antérieure d’Unreal Engine. L’application crée un projet distinct, relance l’éditeur cible et vérifie les fichiers relus sur disque. Elle laisse les originaux en place.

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


## Démarrage

1. Installer .NET Desktop Runtime 8 x64 et les deux éditeurs avec PythonScriptPlugin et EditorScriptingUtilities. Travailler hors antenne sur un projet fiable, sauvegardé et fermé.
2. Ouvrir `Downgrader.exe` et choisir la langue en haut à droite. Ce choix est mémorisé sur le poste. Les fenêtres système et les diagnostics du moteur peuvent conserver leur langue.
3. Choisir le fichier .uproject, la cible plus ancienne et un dossier local hors de l’arborescence source. Prévoir plusieurs fois la taille de Content en espace libre. Éviter chemins longs, liens et jonctions.
4. Cliquer sur **Reconstruire une copie**. Trois processus s’enchaînent. **Voir le rapport** ouvre le bilan détaillé. Écarter les copies interrompues.
5. Ouvrir `Recovered/Recovered.uproject` avec le bon éditeur, charger manuellement la carte et la comparer à l’original.

## Éléments récupérés

| Contenu | Portée et limites |
| --- | --- |
| Décalques et brouillard | Matériau, taille, visibilité, transformation et tri des décalques. Réglages de base du brouillard exponentiel. Le rapport identifie les acteurs et propriétés en écart. |
| Interfaces UMG vers UE 5.1 | Hiérarchie des contrôles standard et propriétés de style compatibles. Vérifier les emplacements et les références aux ressources. Les événements, les liaisons, les animations et les contrôles personnalisés restent exclus. |
| Ressources vers UE 5.1 | Collections de paramètres de matériaux, cibles de rendu 2D, cube et volume, textures virtuelles à l’exécution, matériaux physiques, classes et bus audio. Les liens audio sont restaurés après création. Vérifier les options refusées et le comportement dans le moteur. |
| Maillages statiques et niveaux simples | Géométrie FBX, libellés, références de maillage et transformations mondiales des StaticMeshActor chargés |
| Blueprints directement dérivés d’Actor | Pages d’événements, macros locales, script de construction, fonctions simples, variables élémentaires, composants de scène et de maillage statique. Modules natifs compatibles aux deux extrémités. |
| UE 5.1 sans module source | Reconstruction des interfaces Blueprint compatibles et contrôle des signatures. Assemblage visuel des composants éligibles des enfants directs d’Actor. Le logiciel tente de transférer les graphes événementiels, variables, fonctions et timelines à pistes flottantes compatibles. Vérifier les surcharges d’instance, branches et dépendances absentes dans le rapport. |
| Types utilisateur et tables | Le module 5.1 récupère les valeurs d’énumérations via la table d’affichage, les champs des structures et les tables fondées sur ces structures. Vérifier indices, valeurs par défaut, références indirectes et cellules. Seuls les noms des lignes sont comparés. |
| Lumières et caméras | Certaines propriétés des points, spots, rectangulaires et directionnelles. Champ de vision et rapport d’image des CameraActor. |
| Matériaux | Avec le module Epic 5.1, reconstruction des expressions et fonctions depuis le texte Unreal, dépendances en premier, comparaison des types de nœuds et connexions après relecture. Autres cibles limitées aux entrées directes compatibles. Emplacements et surcharges transférés par indice. |
| Instances de matériaux | Parents avant enfants, tentative sur scalaires, vecteurs, textures et commutateurs statiques globaux sous 5.1. Couches exclues. Si le parent FBX Phong historique manque, le remplacement par Interchange Phong est signalé. |
| Texture2D et SoundWave | Transferts expérimentaux TGA et WAV |
| Séquences | Clés de transformation aux images entières et valeurs par défaut sur les acteurs à libellé unique d’un même niveau. Vérifier interpolation, coupes et liaisons. |
| Autres Blueprints, bibliothèques de macros, timelines non prises en charge, animations squelettiques, paysages, World Partition | Reprise manuelle. Seuls les acteurs chargés sont examinés. |
| Aximmetry et Pixotope | Décors statiques expérimentaux. Reprendre caméras, tracking, vidéo, compositing, calibration, acteurs spécifiques et configuration de l’émission. |

Pour les distributions Epic avec lecteur compatible, les .uasset antérieurs à la version mineure cible peuvent être conservés à l’identique si leurs dépendances de contenu indexées sont éligibles. La vérification du chargement ne garantit pas la compatibilité des scripts ou plugins. L’analyse porte sur Content. Le dossier privé Porting recueille, le cas échéant, les sources C++, shaders, fichiers INI et descripteurs provenant de Source, Config et Plugins. Ces fichiers peuvent contenir des identifiants. Les garder en local. Ils ne sont ni compilés ni activés automatiquement.

Il faut porter séparément code, plugins, réglages et données externes. Géométrie, rendu, collisions, LOD, UV et dépendances peuvent varier. Même une carte vide peut être relue avec succès. Voir le [guide Epic de gestion des versions](https://dev.epicgames.com/documentation/en-us/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine).

### Blueprints

Le chargement d’une carte ou la création d’un acteur peut exécuter son script de construction. Utiliser uniquement des projets fiables. Le module exploite le texte du graphe, reconstruit les champs compatibles, compile et vérifie la classe après rechargement. Contrôler systématiquement câblage et comportement en jeu.

Les modules ont été compilés pour Epic UE 5.9.0, 5.8.4 et 5.1.1. Le BuildId doit correspondre. Les éditions de plateau ne les chargent pas. Vérifier les références complexes, les surcharges de scène, l’héritage, les classes C++, la réplication, les widgets et les Blueprints de niveau ou d’animation. Consulter Transit/export.json pour les graphes disponibles. Le module cible est archivé dans Transit après vérification.

## Lire le rapport

Les échecs concernent l’export, l’import ou le contrôle. Les éléments partiels sont inclus dans le total relu. Les éléments non vérifiés n’ont pas terminé le contrôle. Consulter chemins de packages, étapes, motifs disponibles et avertissements généraux. Le rapport ne détecte pas toutes les différences.

Conserver en privé Transit pour les fichiers intermédiaires, manifestes, chemins de réimport et journaux, et Snapshot pour la copie de travail. Le journal de l’application indique aussi les incidents survenus avant le démarrage des éditeurs.

## Détection et vérification des moteurs

Les installations Epic sont recherchées dans Epic Games/UE_5.x ou Program Files/Epic Games/UE_5.x sur les disques fixes. Les éditeurs de plateau doivent être enregistrés dans la clé Unreal Engine Builds de l’utilisateur Windows. EngineAssociation doit correspondre à une installation. Les versions de plateau restent dans leur famille. La version mineure cible doit être antérieure. Les fichiers d’émission Pixotope et les compositions Aximmetry restent hors périmètre.

Les commandes Pixotope ignorent LatencyCalibration dans le processus de conversion. Malgré -DisablePipInstall, Pixotope 26.2.1 a installé des dépendances Python sous Intermediate. Prévoir temps, espace et accès éventuel aux dépôts. Voir les [spécificités du moteur Pixotope](https://help.pixotope.com/phc/26.2/pixotope-engine-vs-unreal-engine).

| Source | Cible | Relecture sur disque |
| --- | --- | --- |
| UE 5.9.0 | 5.8.4 et 5.1.1 | Niveau simple, maillage et matériau RVB constant |
| Aximmetry 2026.3.1 | 2026.2.0 | Même essai |
| Pixotope 26.2.1 | 25.2.4 | Même essai |

Tests sans rendu sur contenu synthétique. Les autres couples, les migrations Epic vers plateau et la production en direct restent à valider. Les contrôles de graphe ne comparent ni les pixels, ni toutes les sorties, propriétés et compilations de shaders. En 5.1 les paramètres dynamiques dans les fonctions sont ignorés et signalés. Les textes Transit peuvent contenir des données privées.

## Développement

Prévoir un SDK .NET compatible, les éditeurs et les outils Visual Studio C++. Compiler les modules natifs avant l’application qui incorpore DLL et manifestes. En leur absence, les graphes Blueprint sont exclus. Adapter les chemins et les outils au poste. Le script 5.1 utilise MSVC 14.38. Le test contrôle les empreintes des sources, les deux langues, une instance de matériau, un événement et une fonction après retrait du module.

```powershell
foreach ($version in '5.9','5.8','5.1') { ./Native/build.ps1 -Version $version }
dotnet publish -c Release -o dist -r win-x64 --self-contained false -p:PublishSingleFile=true -p:DebugType=None
./tests/smoke.ps1
```

En ligne de commande, indiquer l’EngineAssociation cible et éventuellement en ou fr. Une sortie zéro indique que le traitement est terminé. Consulter le rapport pour les pertes.

```powershell
dotnet bin/Release/net8.0-windows/Downgrader.dll "D:\Project\Project.uproject" 5.8 "D:\Recovery" fr
```

### Audit hors ligne des plugins

`Downgrader.exe --audit Project.uproject rapport-neuf.txt fr` recherche les références ASCII aux modules des plugins locaux dans les 512 premiers Kio des cartes et assets de Content. L’éditeur ne démarre pas. Une liste vide ne prouve pas la compatibilité.

### Comparer deux essais et libérer de l’espace

Depuis le dépôt, exécuter `python tests/compare_runs.py ancien/PD_... nouveau/PD_...` sur deux sorties du même inventaire. Le test signale les fichiers qui ne se rechargent plus, les fonctions Blueprint compilées disparues et la perte des graphes d’événements ou de construction. Il ne compare ni le comportement des nœuds ni le rendu.

Après fermeture des éditeurs et validation de la copie, le dossier temporaire `Snapshot` peut être supprimé si le projet source est conservé. Garder `Recovered`, `Porting`, les rapports et `Transit` pour les fichiers de réimportation, les journaux et les archives des graphes. Vérifier les modifications locales avant de supprimer une conversion antérieure.
