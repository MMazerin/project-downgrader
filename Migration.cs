using System.Diagnostics;
using System.Text.Json;
using System.Reflection;

record Engine(Version Version, string Exe)
{
    public override string ToString() => $"Unreal Engine {Version}";

    public static List<Engine> Scan()
    {
        var roots = DriveInfo.GetDrives().Where(d => d.DriveType == DriveType.Fixed)
            .SelectMany(d => new[] { @"Epic Games", @"Program Files\Epic Games" }
            .Select(folder => Path.Combine(d.Name, folder))).Where(Directory.Exists);
        var engines = new List<Engine>();
        foreach (var root in roots)
        foreach (var dir in Directory.GetDirectories(root, "UE_5.*"))
        {
            string exe = Path.Combine(dir, @"Engine\Binaries\Win64\UnrealEditor-Cmd.exe");
            string build = Path.Combine(dir, @"Engine\Build\Build.version");
            if (!File.Exists(exe) || !File.Exists(build)) continue;
            var json = JsonSerializer.Deserialize<JsonElement>(File.ReadAllText(build));
            if (!json.GetProperty("BranchName").GetString()!.StartsWith("++UE5+Release-")) continue;
            engines.Add(new(new Version(5,json.GetProperty("MinorVersion").GetInt32(),
                json.GetProperty("PatchVersion").GetInt32()),exe));
        }
        return engines.OrderByDescending(e => e.Version).ToList();
    }
}

static class Migration
{
    public static Version Source(string path)
    {
        var data = JsonSerializer.Deserialize<JsonElement>(File.ReadAllText(path),
            new JsonSerializerOptions { AllowTrailingCommas=true, ReadCommentHandling=JsonCommentHandling.Skip });
        if (!data.TryGetProperty("EngineAssociation", out var association) ||
            !Version.TryParse(association.GetString(), out var version) || version.Major != 5)
            throw new Exception("Le projet doit être associé à une version standard 5.x.");
        return new Version(5,version.Minor);
    }

    public static string Run(string project, string output, Engine target, Action<string> log, CancellationToken stop=default)
    {
        var version = Source(project);
        var source = Engine.Scan().FirstOrDefault(e => e.Version.Minor == version.Minor)
            ?? throw new Exception($"UE {version} introuvable.");
        if (target.Version.Minor >= version.Minor) throw new Exception("Choisis un moteur plus ancien.");
        string folder = Path.GetDirectoryName(Path.GetFullPath(project))!;
        string content = Path.Combine(folder,"Content");
        string root = Path.Combine(Path.GetFullPath(output), $"PD_{target.Version}_{Guid.NewGuid():N}"[..18]);
        if (root.StartsWith(Path.TrimEndingDirectorySeparator(folder) + "\\", StringComparison.OrdinalIgnoreCase)
            || Directory.Exists(root)) throw new Exception("Choisis un dossier extérieur au projet.");
        log("Sortie · " + root);
        string work = Path.Combine(root,"Transit");
        Directory.CreateDirectory(work);
        string FileIn(string name) => Path.Combine(work,name);
        string Prepare(string sub, Version engine)
        {
            string dir = Path.Combine(root,sub);
            Directory.CreateDirectory(Path.Combine(dir,"Content"));
            string path = Path.Combine(dir,sub+".uproject");
            File.WriteAllText(path, JsonSerializer.Serialize(new {
                FileVersion=3, EngineAssociation=engine.ToString(2),
                Plugins=new[]{new {Name="PythonScriptPlugin",Enabled=true},
                              new {Name="EditorScriptingUtilities",Enabled=true}}
            }));
            return path;
        }
        string temp = Prepare("Snapshot",version);
        string result = Prepare("Recovered",target.Version);
        log("1 / 4    Copie des packages Unreal");
        var inventory = new List<string>();
        var options = new EnumerationOptions { RecurseSubdirectories=true, IgnoreInaccessible=false,
            AttributesToSkip=FileAttributes.ReparsePoint };
        foreach (string file in Directory.EnumerateFiles(content,"*",options))
        {
            stop.ThrowIfCancellationRequested();
            string extension = Path.GetExtension(file).ToLowerInvariant();
            if (extension is not (".uasset" or ".umap" or ".ubulk" or ".uptnl" or ".uexp" or ".upayload")) continue;
            string relative = Path.GetRelativePath(content,file);
            string dest = Path.Combine(root,"Snapshot","Content",relative);
            Directory.CreateDirectory(Path.GetDirectoryName(dest)!);
            File.Copy(file,dest);
            if (extension is ".uasset" or ".umap") inventory.Add("/Game/"+relative.Replace('\\','/'));
        }
        if (inventory.Count == 0) throw new Exception("Aucun package dans Content.");
        File.WriteAllText(FileIn("inventory.json"),JsonSerializer.Serialize(inventory.OrderBy(p=>p.EndsWith(".umap"))));
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("bridge.py"))
        using (var dest = File.Create(FileIn("bridge.py"))) stream!.CopyTo(dest);
        var issues = new List<string>();
        int Stage(Engine engine, string path, string stage)
        {
            var psi = new ProcessStartInfo(engine.Exe) { UseShellExecute=false, CreateNoWindow=true };
            foreach (var arg in new[]{path,"-run=pythonscript","-script="+FileIn("bridge.py"),
                "-abslog="+FileIn(stage+".log"),"-nullrhi","-unattended","-nop4","-nosplash","-NoSound",
                "-ExecCmds=Interchange.FeatureFlags.Import.FBX 0"}) psi.ArgumentList.Add(arg);
            psi.Environment["PD_ROOT"] = work;
            psi.Environment["PD_STAGE"] = stage;
            stop.ThrowIfCancellationRequested();
            using var p = Process.Start(psi)!;
            while (!p.WaitForExit(500))
            {
                if (!stop.IsCancellationRequested) continue;
                if (!p.HasExited) p.Kill();
                p.WaitForExit();
                stop.ThrowIfCancellationRequested();
            }
            string manifest = FileIn(stage+".json");
            if (p.ExitCode != 0 || !File.Exists(manifest))
                throw new Exception($"Échec {stage} ({p.ExitCode}). Voir {FileIn(stage+".log")}");
            foreach (var line in JsonSerializer.Deserialize<string[][]>(File.ReadAllText(FileIn(stage+"-issues.json")))!)
                issues.Add(stage+" · "+string.Join(" · ",line));
            if (File.ReadLines(FileIn(stage+".log")).Any(line=>line.Contains("No smoothing group information")))
                issues.Add(stage+" · FBX sans groupes de lissage. Contrôler les normales et les arêtes.");
            return JsonSerializer.Deserialize<JsonElement>(File.ReadAllText(manifest)).GetArrayLength();
        }
        log($"2 / 4    Export de {inventory.Count} packages avec UE {version}");
        int exported = Stage(source,temp,"export");
        log($"3 / 4    Reconstruction de {exported} packages avec UE {target.Version}");
        int imported = exported == 0 ? 0 : Stage(target,result,"import");
        log($"4 / 4    Réouverture de {imported} packages sur disque");
        int verified = imported == 0 ? 0 : Stage(target,result,"verify");
        string summary = $"{verified} / {inventory.Count} packages relus · {issues.Count} signalements";
        File.WriteAllLines(Path.Combine(root,"Rapport.txt"),new[]{summary,
            "Reconstruction partielle. Contrôle du chargement et des transformations des StaticMeshActors.",
            "Matériaux, logique, plugins, réglages, code et acteurs spéciaux à reprendre.",
            "Vérifier visuellement les scènes et consulter les journaux Unreal dans Transit.",
            "Les signalements ne couvrent pas tous les avertissements du moteur."}.Concat(issues));
        log(summary);
        return root;
    }
}
