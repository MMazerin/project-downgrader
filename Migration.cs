using Microsoft.Win32;
using static Language;
using System.Diagnostics;
using System.Text.Json;
using System.Reflection;

static class Language
{
    public static bool English;
    public static string T(string fr,string en) => English ? en : fr;
    public static string Report => T("Rapport.txt","Report.txt");
}

record Engine(Version Version, string Exe, string Id, string Family)
{
    public override string ToString()
    {
        if(Family=="Epic") return $"Unreal Engine {Version}";
        // Keep the registered association intact for Unreal. Display the release number only.
        var release=System.Text.RegularExpressions.Regex.Matches(Id,@"\d+(?:\.\d+)+").LastOrDefault()?.Value;
        return $"Studio {release}  ·  UE {Version}";
    }
    public bool CanTarget(Engine target) => target.Version.Minor < Version.Minor &&
        (Family == "Epic" || target.Family == Family || target.Family=="Epic");

    public static List<Engine> Scan()
    {
        var engines = new List<Engine>();
        void Add(string dir,string family,string id)
        {
            string exe = Path.Combine(dir, @"Engine\Binaries\Win64\UnrealEditor-Cmd.exe");
            string build = Path.Combine(dir, @"Engine\Build\Build.version");
            if (!File.Exists(exe) || !File.Exists(build)) return;
            var json = JsonSerializer.Deserialize<JsonElement>(File.ReadAllText(build));
            if (json.GetProperty("MajorVersion").GetInt32()!=5) return;
            if (family=="Epic" && !json.GetProperty("BranchName").GetString()!.StartsWith("++UE5+Release-")) return;
            var v=new Version(5,json.GetProperty("MinorVersion").GetInt32(),json.GetProperty("PatchVersion").GetInt32());
            engines.Add(new(v,exe,id??v.ToString(2),family));
        }
        foreach(var d in DriveInfo.GetDrives().Where(d=>d.DriveType==DriveType.Fixed))
        foreach(var folder in new[]{@"Epic Games",@"Program Files\Epic Games"})
        {
            string root=Path.Combine(d.Name,folder);
            if(Directory.Exists(root))
                foreach(string dir in Directory.GetDirectories(root,"UE_5.*")) Add(dir,"Epic",null);
        }
        try
        {
            using var builds=Registry.CurrentUser.OpenSubKey(@"Software\Epic Games\Unreal Engine\Builds");
            foreach(var id in builds?.GetValueNames() ?? Array.Empty<string>())
            {
                if(builds.GetValue(id) is not string dir || !Path.IsPathFullyQualified(dir)) continue;
                if(id.Contains("Aximmetry",StringComparison.OrdinalIgnoreCase)) Add(dir,"Aximmetry",id);
                if(id.StartsWith("Pixotope_",StringComparison.OrdinalIgnoreCase)) Add(dir,"Pixotope",id);
            }
        }
        catch(Exception ex) when(ex is UnauthorizedAccessException or System.Security.SecurityException)
        {
            // Studio registration is optional. Keep the Epic installations found on disk.
            Debug.WriteLine(ex);
        }
        return engines.OrderBy(e=>e.Family=="Epic"?0:1).ThenByDescending(e=>e.Version).ToList();
    }
}

static class Migration
{
    public static bool SupportsGraphs(Engine engine) => InstallGraphBridge(null,engine);

    static bool InstallGraphBridge(string project, Engine engine)
    {
        if(engine.Family!="Epic") return false;
        var assembly=Assembly.GetExecutingAssembly();
        string prefix=$"Graph/{engine.Id}/PDGraph/Binaries/Win64/";
        var resources=assembly.GetManifestResourceNames()
            .ToDictionary(key=>key.Replace('\\','/'));
        if(!resources.TryGetValue(prefix+"UnrealEditor.modules",out var manifest) ||
           !resources.ContainsKey(prefix+"UnrealEditor-PDGraph.dll")) return false;
        using var module=assembly.GetManifestResourceStream(manifest)!;
        var installed=Path.Combine(Path.GetDirectoryName(engine.Exe)!,"UnrealEditor.modules");
        if(!File.Exists(installed)) return false;
        var build=JsonSerializer.Deserialize<JsonElement>(module).GetProperty("BuildId").GetString();
        if(string.IsNullOrEmpty(build) || build!=JsonSerializer.Deserialize<JsonElement>(
            File.ReadAllText(installed)).GetProperty("BuildId").GetString()) return false;
        if(project==null) return true;
        string plugin=Path.Combine(Path.GetDirectoryName(project)!,"Plugins","PDGraph");
        string bin=Path.Combine(plugin,"Binaries","Win64");
        Directory.CreateDirectory(bin);
        foreach(var key in new[]{"PDGraph.uplugin",prefix+"UnrealEditor.modules",
                prefix+"UnrealEditor-PDGraph.dll",prefix+"UnrealEditor.uclasses"})
        {
            if(!resources.TryGetValue(key,out var resource)) continue;
            using var input=assembly.GetManifestResourceStream(resource)!;
            using var output=File.Create(Path.Combine(key=="PDGraph.uplugin"?plugin:bin,Path.GetFileName(key)));
            input.CopyTo(output);
        }
        return true;
    }

    public static Engine Source(string path,List<Engine> engines)
    {
        var data=JsonSerializer.Deserialize<JsonElement>(File.ReadAllText(path),
            new JsonSerializerOptions { AllowTrailingCommas=true, ReadCommentHandling=JsonCommentHandling.Skip });
        string id=data.TryGetProperty("EngineAssociation",out var a)?a.GetString():"";
        if(Version.TryParse(id,out var numeric)) id=numeric.ToString(2);
        var source=engines.FirstOrDefault(e=>string.Equals(e.Id,id,StringComparison.OrdinalIgnoreCase))
            ?? throw new Exception(T("Moteur non identifié ou absent","Unknown or missing engine"));
        if(data.TryGetProperty("Plugins",out var plugins))
            foreach(var p in plugins.EnumerateArray())
                if(p.TryGetProperty("Name",out var n) && (!p.TryGetProperty("Enabled",out var active)||active.GetBoolean()))
                    foreach(var family in new[]{"Pixotope","Aximmetry"})
                        if(n.GetString()!.Contains(family,StringComparison.OrdinalIgnoreCase) && source.Family!=family)
                            throw new Exception(T("Le moteur associé ne correspond pas aux plugins de plateau.",
                                                  "The selected engine does not match the broadcast plugins."));
        return source;
    }

    public static bool Run(string project, string output, Engine target, Action<string> log, CancellationToken stop=default, Action<string> onReport=null)
    {
        var source=Source(project,Engine.Scan());
        var version=source.Version;
        if(!source.CanTarget(target)) throw new Exception(T("Cible incompatible.","Incompatible target."));
        string folder = Path.GetDirectoryName(Path.GetFullPath(project))!;
        string content = Path.Combine(folder,"Content");
        string root = Path.Combine(Path.GetFullPath(output), $"PD_{target.Version}_{Guid.NewGuid():N}"[..18]);
        for(var dir=new DirectoryInfo(Path.GetFullPath(output));dir!=null;dir=dir.Parent)
            if(dir.Exists && dir.Attributes.HasFlag(FileAttributes.ReparsePoint))
                throw new IOException(T("Choisis un dossier de sortie sans lien ni jonction.","Choose an output path without links or junctions."));
        if (root.StartsWith(Path.TrimEndingDirectorySeparator(folder) + "\\", StringComparison.OrdinalIgnoreCase)
            || Directory.Exists(root)) throw new Exception(T("Choisis un dossier extérieur au projet.","Choose a folder outside the project."));
        log(T("Sortie · ","Output · ") + root);
        string work = Path.Combine(root,"Transit");
        Directory.CreateDirectory(work);
        string FileIn(string name) => Path.Combine(work,name);
        string Prepare(string sub, Engine engine)
        {
            string dir = Path.Combine(root,sub);
            Directory.CreateDirectory(Path.Combine(dir,"Content"));
            string path = Path.Combine(dir,sub+".uproject");
            File.WriteAllText(path, JsonSerializer.Serialize(new {
                FileVersion=3, EngineAssociation=engine.Id,
                Plugins=new[]{new {Name="PythonScriptPlugin",Enabled=true},
                              new {Name="SequencerScripting",Enabled=true},
                              new {Name="EditorScriptingUtilities",Enabled=true}}
            }));
            return path;
        }
        string temp = Prepare("Snapshot",source);
        string result = Prepare("Recovered",target);
        log(T("1 / 4    Copie des packages Unreal","1 / 4    Copying Unreal packages"));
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
        if (inventory.Count == 0) throw new Exception(T("Aucun package dans Content.","No packages in Content."));
        File.WriteAllText(FileIn("inventory.json"),JsonSerializer.Serialize(inventory.OrderBy(p=>p.EndsWith(".umap"))));
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("bridge.py"))
        using (var dest = File.Create(FileIn("bridge.py"))) stream!.CopyTo(dest);
        var issues = new Dictionary<string,List<string>>(StringComparer.OrdinalIgnoreCase);
        var verified = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var warnings = new List<string>();
        bool readGraphs=InstallGraphBridge(temp,source);
        bool writeGraphs=InstallGraphBridge(result,target);
        if(!readGraphs || !writeGraphs)
            warnings.Add(writeGraphs && target.Id=="5.1"
                ? T("Acteurs · Vérifier les fonctions exclues, les composants et les événements dans le rapport.",
                    "Actors · Check the report for skipped functions, components and events.")
                : T("Module Blueprint absent ou incompatible. Vérifier les versions des moteurs.",
                    "Blueprint helper missing or incompatible. Check engine builds."));
        var reportPath=Path.Combine(root,Report);
        void Issue(string name,string issue)
        {
            if(!issues.TryGetValue(name,out var list)) issues[name]=list=new();
            list.Add(issue);
        }
        // Keep code outside Recovered so a project cannot activate incompatible modules.
        foreach(var dir in new[]{"Source","Plugins","Config"})
        {
            string origin=Path.Combine(folder,dir);
            if(!Directory.Exists(origin)) continue;
            if(File.GetAttributes(origin).HasFlag(FileAttributes.ReparsePoint))
            {
                warnings.Add(dir+" · "+T("Lien ignoré","Link skipped"));
                continue;
            }
            int count=0;
            foreach(var file in Directory.EnumerateFiles(origin,"*",options))
            {
                stop.ThrowIfCancellationRequested();
                var relative=Path.GetRelativePath(folder,file);
                if(relative.Split(Path.DirectorySeparatorChar).Any(p=>p is "Intermediate" or "Binaries" or "Saved" or ".git")) continue;
                string ext=Path.GetExtension(file).ToLowerInvariant();
                if(ext is not (".cpp" or ".c" or ".h" or ".hpp" or ".inl" or ".cs" or ".ini" or ".uplugin" or ".usf" or ".ush")) continue;
                string dest=Path.Combine(root,"Porting",relative);
                Directory.CreateDirectory(Path.GetDirectoryName(dest)!);
                File.Copy(file,dest);
                count++;
            }
            warnings.Add(dir+" · "+count+T(" fichiers conservés dans Porting. Non activés. Autres formats exclus.",
                                            " files preserved in Porting. Not enabled. Other formats excluded."));
        }
        foreach(var item in PluginAudit.Scan(Path.Combine(root,"Snapshot"),stop,Path.Combine(root,"Porting")))
            Issue(item.package[..item.package.LastIndexOf('.')],item.reason);
        if(source.Family!="Epic" && target.Family=="Epic")
            warnings.Add(T("Les modules de plateau sont exclus. Vérifier leurs acteurs et Blueprints.",
                           "Studio modules excluded. Check associated actors and Blueprints."));
        if(target.Family!="Epic")
            warnings.Add(T("Plateau expérimental. Reconfigurer caméras, tracking, entrées et sorties.",
                           "Experimental broadcast target. Reconfigure cameras, tracking, inputs and outputs."));
        if(target.Family=="Pixotope")
            warnings.Add(T("LatencyCalibration désactivé pendant le traitement uniquement.",
                           "LatencyCalibration disabled only during processing."));
        string phase="";
        int Stage(Engine engine, string path, string stage)
        {
            phase=stage switch { "export"=>"Export", "import"=>"Import", "logic"=>"Blueprints", _=>T("Contrôle","Verification") };
            var psi = new ProcessStartInfo(engine.Exe) { UseShellExecute=false, CreateNoWindow=true };
            foreach (var arg in new[]{path,"-run=pythonscript","-DisablePipInstall","-script="+FileIn("bridge.py").Replace('\\','/'),
                "-abslog="+FileIn(stage+".log"),"-nullrhi","-unattended","-nop4","-nosplash","-NoSound",
                "-ExecCmds=Interchange.FeatureFlags.Import.FBX 0"}) psi.ArgumentList.Add(arg);
            if(engine.Family=="Pixotope") psi.ArgumentList.Add("-DisablePlugins=LatencyCalibration");
            psi.Environment["PIP_NO_INDEX"]="1";
            psi.Environment["PIP_DISABLE_PIP_VERSION_CHECK"]="1";
            psi.ArgumentList.Add("-NoAnalytics");
            psi.ArgumentList.Add("-NoCrashDialog");
            psi.Environment["PD_LANG"] = T("fr","en");
            psi.Environment["PD_ROOT"] = work;
            psi.Environment["PD_STAGE"] = stage;
            if(writeGraphs && target.Id=="5.1") psi.Environment["PD_SHADER"]="1";
            if(source.Family=="Epic" && target.Family=="Epic")
                psi.Environment["PD_MINOR"]=target.Version.Minor.ToString();
            int Execute()
            {
                stop.ThrowIfCancellationRequested();
                using var p = Process.Start(psi)!;
                while (!p.WaitForExit(500))
                {
                    if (!stop.IsCancellationRequested) continue;
                    if (!p.HasExited) p.Kill();
                    p.WaitForExit();
                    stop.ThrowIfCancellationRequested();
                }
                return p.ExitCode;
            }
            string manifest = FileIn(stage+".json");
            string issuesPath=FileIn(stage+"-issues.json");
            string stageLog=FileIn(stage+".log");
            int code=Execute();
            if(code!=0 && !File.Exists(manifest) && !File.Exists(issuesPath) && File.Exists(stageLog) &&
               File.ReadLines(stageLog).Any(line=>line.Contains("no writable nodes available") &&
                                                       line.Contains("-DDC-ForceMemoryCache")))
            {
                stop.ThrowIfCancellationRequested();
                File.Move(stageLog,FileIn(stage+"-cache.log"));
                string message=phase+T(" · Cache indisponible. Nouvel essai en mémoire.",
                                       " · Cache unavailable. Retrying in memory.");
                log(message);
                warnings.Add(message);
                psi.ArgumentList.Add("-DDC-ForceMemoryCache");
                code=Execute();
            }
            if(File.Exists(issuesPath))
                foreach (var line in JsonSerializer.Deserialize<string[][]>(File.ReadAllText(issuesPath))!)
                    Issue(line[0],phase+" · "+string.Join(" · ",line.Skip(1)));
            bool completedWithErrors=code==1 && File.Exists(issuesPath) &&
                File.ReadLines(FileIn(stage+".log")).Any(line=>line.EndsWith("LogPython: PD_OK_"+stage,StringComparison.Ordinal));
            if ((code != 0 && !completedWithErrors) || !File.Exists(manifest))
                throw new Exception($"{phase} · {T("échec","failed")} ({code}) · {stageLog}");
            if(completedWithErrors)
                warnings.Add(phase+T(" · Unreal a signalé des erreurs. Voir "," · Unreal reported errors. See ")+FileIn(stage+".log"));
            if (File.ReadLines(FileIn(stage+".log")).Any(line=>line.Contains("No smoothing group information")))
                warnings.Add(phase+T(" · FBX sans groupes de lissage. Vérifier les normales."," · Missing FBX smoothing groups. Check normals."));
            var rows=JsonSerializer.Deserialize<JsonElement>(File.ReadAllText(manifest));
            if(stage=="verify") foreach(var item in rows.EnumerateArray()) verified.Add(item.GetString()!);
            return rows.GetArrayLength();
        }
        string failure=null;
        bool clean=false;
        try
        {
            log($"2 / 4    Export · {inventory.Count} packages · {source}");
            int exported=Stage(source,temp,"export");
            if(exported>0)
            {
                var rows=JsonSerializer.Deserialize<JsonElement>(File.ReadAllText(FileIn("export.json")));
                var direct=rows.EnumerateArray().Where(x=>x.GetProperty("kind").GetString()=="Original")
                    .Select(x=>x.GetProperty("path").GetString()).ToHashSet();
                foreach(string file in inventory.Where(p=>direct.Contains(p[..p.LastIndexOf('.')])))
                {
                    string relative=file.Substring(6);
                    foreach(var suffix in new[]{Path.GetExtension(file),".ubulk",".uexp",".uptnl",".upayload"})
                    {
                        string rel=Path.ChangeExtension(relative,suffix);
                        string src=Path.Combine(content,rel);
                        if(!File.Exists(src)) continue;
                        string dest=Path.Combine(root,"Recovered","Content",rel);
                        Directory.CreateDirectory(Path.GetDirectoryName(dest)!);
                        File.Copy(src,dest);
                    }
                }
                if(direct.Count>0) log(T("Fichiers natifs conservés · ","Original packages retained · ")+direct.Count);
            }
            log($"3 / 4    Import · {exported} packages · {target}");
            int imported=exported==0 ? 0 : Stage(target,result,"import");
            if(imported>0 && File.Exists(FileIn("logic-request.json")))
            {
                log(T("Compilation des graphes Blueprint", "Compiling Blueprint graphs"));
                Stage(target,result,"logic");
            }
            log($"4 / 4    {T("Relecture","Verification")} · {imported} packages");
            if(imported>0) Stage(target,result,"verify");
            if(writeGraphs)
            {
                // Only relocate the editor helper generated by this run, never the source plugins.
                string plugin=Path.GetFullPath(Path.Combine(root,"Recovered","Plugins","PDGraph"));
                string archive=Path.GetFullPath(FileIn("PDGraph"));
                if(plugin.StartsWith(root+"\\",StringComparison.OrdinalIgnoreCase) &&
                   archive.StartsWith(root+"\\",StringComparison.OrdinalIgnoreCase) &&
                   !Directory.Exists(archive) && Directory.Exists(plugin))
                    Directory.Move(plugin,archive);
            }
        }
        catch(Exception ex)
        {
            failure=ex is OperationCanceledException ? T("Arrêt demandé","Cancelled") : ex.Message;
            throw;
        }
        finally
        {
            var missing=new List<string>();
            var partial=new List<string>();
            var unknown=new List<string>();
            var clear=new List<string>();
            var packages=new List<object>();
            foreach(var file in inventory.OrderBy(x=>x,StringComparer.OrdinalIgnoreCase))
            {
                string name=file[..file.LastIndexOf('.')];
                bool ok=verified.Contains(name);
                bool flagged=issues.TryGetValue(name,out var details);
                var group=ok ? (flagged ? partial : clear) : (failure==null && flagged ? missing : unknown);
                string status=group==clear ? "reloaded" : group==partial ? "partial" : group==missing ? "failed" : "unverified";
                string etat=group==clear ? "relu" : group==partial ? "partiel" : group==missing ? "échec" : "non vérifié";
                details ??= ok ? new() : new(){"Voir les journaux dans Transit / See logs in Transit"};
                packages.Add(new {file,etat,status,details});
                group.Add(details.Count==0 ? name : name+"\n    "+string.Join("\n    ",details));
            }
            verified.IntersectWith(inventory.Select(file=>file[..file.LastIndexOf('.')]));
            clean=failure==null && clear.Count==inventory.Count && warnings.Count==0;
            File.WriteAllText(Path.Combine(root,"Bilan-Report.json"),JsonSerializer.Serialize(new {
                schema=1,source=source.Id,target=target.Id,clean,failure,warnings,
                counts=new {total=inventory.Count,reloaded=clear.Count,partial=partial.Count,failed=missing.Count,unverified=unknown.Count},
                packages
            },new JsonSerializerOptions{WriteIndented=true}));
            string summary=T($"Relus {verified.Count}/{inventory.Count} · Partiels {partial.Count} · Échecs {missing.Count} · Non vérifiés {unknown.Count}",
                             $"Reloaded {verified.Count}/{inventory.Count} · Partial {partial.Count} · Failed {missing.Count} · Unverified {unknown.Count}");
            var lines=new List<string>{$"{source} → {target}",summary};
            if(failure!=null) lines.Add(phase+" · "+failure);
            void Section(string title,List<string> entries)
            {
                if(entries.Count==0) return;
                lines.Add("\n"+title+" ("+entries.Count+")");
                lines.AddRange(entries);
            }
            Section(T("ÉCHECS · À recréer ou réimporter","FAILED · Recreate or reimport"),missing);
            Section(T("PARTIELS · À compléter dans l’éditeur","PARTIAL · Finish in the editor"),partial);
            Section(T("NON VÉRIFIÉS · Contrôler avant utilisation","UNVERIFIED · Check before use"),unknown);
            Section(T("RELUS SANS SIGNALEMENT","RELOADED WITHOUT REPORTED ISSUES"),
                clear);
            Section(T("POINTS À VÉRIFIER","REVIEW"),warnings);
            lines.Add(T("\nRelecture sans rendu. Tester les Blueprints en jeu, les scènes et les réglages.",
                        "\nChecked without rendering. Test Blueprint behavior in play mode, scenes and settings."));
            File.WriteAllLines(reportPath,lines);
            onReport?.Invoke(reportPath);
            log(summary);
            foreach(var entry in missing.Concat(partial).Concat(unknown).Take(4)) log(entry.Replace("\n"," "));
            log(reportPath);
            log(clean ? T("Relecture sans signalement. Vérifier le rendu.","Reload checks passed. Check rendering.")
                      : T("Contrôle requis. Consulter le bilan.","Review required. See the report."));
        }
        return clean;
    }
}
