#nullable enable
using System.Text.Json;
using static Language;

static class PluginAudit
{
    public static IEnumerable<(string package,string reason)> Scan(string folder,CancellationToken stop,string? descriptors=null)
    {
        var options=new EnumerationOptions { RecurseSubdirectories=true, IgnoreInaccessible=false,
            AttributesToSkip=FileAttributes.ReparsePoint };
        var plugins=Path.Combine(descriptors??folder,"Plugins");
        if(!Directory.Exists(plugins)||File.GetAttributes(plugins).HasFlag(FileAttributes.ReparsePoint)) yield break;
        var modules=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach(var file in Directory.EnumerateFiles(plugins,"*.uplugin",options))
        {
            using var doc=JsonDocument.Parse(File.ReadAllText(file),new JsonDocumentOptions {
                AllowTrailingCommas=true,CommentHandling=JsonCommentHandling.Skip });
            if(doc.RootElement.TryGetProperty("Modules",out var list))
                foreach(var entry in list.EnumerateArray())
                    if(entry.TryGetProperty("Name",out var name)&&name.GetString() is string value) modules.Add(value);
        }
        if(modules.Count==0) yield break;
        var content=Path.Combine(folder,"Content");
        var buffer=new byte[512*1024];
        foreach(var file in Directory.EnumerateFiles(content,"*",options))
        {
            stop.ThrowIfCancellationRequested();
            if(Path.GetExtension(file).ToLowerInvariant() is not (".umap" or ".uasset")) continue;
            using var input=File.OpenRead(file);
            int count=input.ReadAtLeast(buffer,buffer.Length,false);
            var header=System.Text.Encoding.Latin1.GetString(buffer,0,count);
            foreach(var module in modules)
                if(header.Contains("/Script/"+module+"\0",StringComparison.OrdinalIgnoreCase))
                    yield return ("/Game/"+Path.GetRelativePath(content,file).Replace('\\','/'),
                        T("Référence à un module local non chargé pendant la conversion · ",
                          "Reference to local module unavailable during conversion · ")+module);
        }
    }
}
