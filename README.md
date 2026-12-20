# Project Downgrader · 0.1.0 alpha

Assistant Windows pour reconstruire une partie d’un projet Unreal Engine 5 standard dans une version antérieure. Traitement local. Les versions de packages Unreal empêchent une rétroconversion générique par modification du descripteur. Voir [la documentation Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine).

## Utilisation

1. Installer .NET Desktop Runtime 8 x64 et les deux éditeurs Epic standard. La détection cherche UE_5.x dans Epic Games ou Program Files/Epic Games à la racine des disques fixes. Les plugins PythonScriptPlugin et EditorScriptingUtilities doivent être disponibles.
2. Fermer le projet, conserver une sauvegarde et lancer Downgrader.exe. Utiliser uniquement des projets fiables hors production, avec une association numérique 5.x. Exclure les distributions broadcast et les moteurs personnalisés.
3. Choisir le .uproject, la cible et un dossier local hors du projet, de préférence avec un chemin court et plusieurs fois la taille de Content en espace libre. Éviter les liens et jonctions.
4. Cliquer sur **Reconstruire une copie**. Attendre les trois lancements d’Unreal. En cas d’arrêt ou d’erreur, écarter la sortie partielle et consulter les journaux.
5. Lire Rapport.txt puis ouvrir Recovered/Recovered.uproject et charger la carte depuis le navigateur de contenu. Comparer le résultat à l’original avant toute utilisation. La carte de démarrage n’est pas configurée.

Chaque tentative crée un dossier distinct. Snapshot contient une copie de travail des packages, Transit les exports intermédiaires, manifestes, erreurs et journaux. Garder Transit pour les liens de réimport. Ces dossiers peuvent contenir des données sensibles. Pour annuler, conserver l’original et mettre de côté le dossier généré.

## Couverture et contrôles

- Parcours récursif des .uasset et .umap de Content, hors liens. Les répertoires Config, Plugins, Source et les données externes ne sont pas repris.
- Meshes statiques via FBX et cartes simples via un inventaire des StaticMeshActor chargés. Transfert du libellé, de la référence et de la transformation mondiale. Reconstruction indépendante des hiérarchies.
- Essai du 20 décembre 2026 avec UE 5.9.0 vers 5.8.4 et 5.1.1. Après redémarrage, les deux cibles ont relu le mesh et la carte contenant un cube placé en (150, 25, 50). Test sans rendu. Le FBX peut perdre les groupes de lissage.
- Texture2D via TGA et SoundWave via WAV expérimentaux, sans test de fidélité. Autres paires de versions non validées.
- Blueprints, matériaux, instances, animations, séquences, lumières, paysages, World Partition, sous-niveaux et logique de jeu restent à reprendre. Aucune garantie sur collisions, Nanite, LOD, UV, normales ou apparence. Un niveau relu peut rester vide si ses acteurs ne sont pas pris en charge.
- Le compteur mesure les packages rechargés et vérifie les acteurs statiques exportés. Inspecter aussi les fichiers *-issues.json et les journaux. Une dépendance manquante peut interrompre Unreal.

## Développement

Avec un SDK .NET compatible, depuis PowerShell à la racine du dépôt

```powershell
dotnet publish -c Release -o dist -r win-x64 --self-contained false -p:PublishSingleFile=true -p:DebugType=None
./tests/smoke.ps1
```

Le test crée une scène fictive isolée sous lab et vérifie les deux versions cibles ainsi que les empreintes des fichiers source. Pour une exécution sans interface après compilation

```powershell
dotnet bin/Release/net8.0-windows/Downgrader.dll "D:\Projet\Projet.uproject" 5.8 "D:\Sorties"
```

Le code de sortie zéro indique que le traitement est terminé. Consulter le rapport pour les pertes.
