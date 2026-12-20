using static Language;
using System.Diagnostics;

static class Program
{
    [STAThread]
    static int Main(string[] args)
    {
        if(args is ["--report", var reportFile])
        {
            if(!File.Exists(reportFile)) return 1;
            ApplicationConfiguration.Initialize();
            var dashboard=new Dashboard();
            dashboard.Shown+=(_,_)=>dashboard.BeginInvoke(()=>dashboard.Review(Path.GetFullPath(reportFile)));
            Application.Run(dashboard);
            return 0;
        }
        bool strict=args.LastOrDefault()=="--strict";
        if(strict) args=args[..^1];
        if (args.Length is 3 or 4)
        {
            try
            {
                if(args[0]=="--audit")
                {
                    if(!File.Exists(args[1]) || !args[1].EndsWith(".uproject",StringComparison.OrdinalIgnoreCase))
                        throw new FileNotFoundException(args[1]);
                    if(args.Length==4) English=args[3]=="en";
                    using var output=new StreamWriter(new FileStream(args[2],FileMode.CreateNew,FileAccess.Write));
                    foreach(var item in PluginAudit.Scan(Path.GetDirectoryName(Path.GetFullPath(args[1]))!,default))
                        output.WriteLine(item.package+" · "+item.reason);
                    return 0;
                }
                if(args.Length==4) English=args[3]=="en";
                bool clean=Migration.Run(args[0],args[2],Engine.Scan().Single(e=>e.Id==args[1]), Console.WriteLine);
                return strict && !clean ? 2 : 0;
            }
            catch(Exception e) { Console.Error.WriteLine(e); return 1; }
        }
        if(strict || args.Length!=0) return 1;
        ApplicationConfiguration.Initialize();
        Application.Run(new Dashboard());
        return 0;
    }
}

class Dashboard : Form
{
    readonly TextBox project=new(), output=new(), journal=new(){ReadOnly=true,Multiline=true,ScrollBars=ScrollBars.Vertical};
    readonly ComboBox target=new(){DropDownStyle=ComboBoxStyle.DropDownList}, language=new(){DropDownStyle=ComboBoxStyle.DropDownList};
    readonly Button start=new(), cancel=new(), show=new(), report=new();
    readonly Label state=new();
    readonly List<Action> translate=new();
    CancellationTokenSource cancellation;
    bool busy;
    Engine selectedSource;
    string last="", reportPath="";
    readonly string preference=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"ProjectDowngrader","language.txt");

    public Dashboard()
    {
        Text="Project Downgrader   /   0.12.0-beta.2";
        Icon=System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Font=new Font("Segoe UI",10);
        BackColor=Color.FromArgb(22,28,37);
        ForeColor=Color.WhiteSmoke;
        ClientSize=new Size(794,666);
        AutoScroll=true;
        AutoScaleDimensions=new SizeF(96,96);
        AutoScaleMode=AutoScaleMode.Dpi;
        StartPosition=FormStartPosition.CenterScreen;
        var mint=Color.FromArgb(99,228,198);
        var amber=Color.FromArgb(252,199,119);
        void Place(Control c,int x,int y,int w,int h,string fr="",string en="")
        {
            c.SetBounds(x,y,w,h);
            Controls.Add(c);
            if(fr!="") translate.Add(()=>c.Text=T(fr,en));
        }
        void ButtonAt(Button b,int x,int y,int w,string fr,string en,EventHandler click)
        {
            b.FlatStyle=FlatStyle.Flat;
            b.FlatAppearance.BorderSize=0;
            b.BackColor=Color.FromArgb(47,62,81);
            b.Click+=click;
            Place(b,x,y,w,36,fr,en);
        }
        Place(new Label {Text="Project Downgrader",Font=new Font("Segoe UI",21,FontStyle.Bold)},27,16,365,48);
        Place(new Label {Text="UE 5   /   0.12.0-beta.2",ForeColor=mint},398,32,175,27);
        Place(language,614,27,150,30);
        language.Items.AddRange(new[]{"Français","English"});
        Place(new Label(),30,81,690,25,"Projet source   ·   Ferme le projet avant la copie","Source project   ·   Close the project before copying");
        Place(project,30,110,590,30);
        ButtonAt(new(),634,105,130,"Parcourir…","Browse…",(_,_)=>{
            using var d=new OpenFileDialog{Filter=T("Projet Unreal","Unreal project")+"|*.uproject"};
            if(d.ShowDialog()==DialogResult.OK) project.Text=d.FileName;
        });
        Place(state,30,161,281,28);
        Place(target,310,157,310,30);
        target.DropDownWidth=450;
        ButtonAt(new(),634,152,130,"Actualiser","Refresh",(_,_)=>RefreshEngines());
        Place(new Label(),30,208,715,25,"Destination   ·   Un nouveau dossier sera créé","Destination   ·   A new folder will be created");
        Place(output,30,238,590,30);
        output.Text=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"UE-Recovery");
        ButtonAt(new(),634,233,130,"Choisir…","Choose…",(_,_)=>{
            using var d=new FolderBrowserDialog();
            if(d.ShowDialog()==DialogResult.OK) output.Text=d.SelectedPath;
        });
        void Row(int y,Color color,string fr,string en,string detail,string translation)
        {
            Place(new Label{ForeColor=color},30,y,160,29,fr,en);
            Place(new Label(),195,y,569,29,detail,translation);
        }
        Row(296,mint,"Copie","Copy","Les fichiers source restent intacts.","Source files remain unchanged.");
        Row(329,amber,"Conversion","Conversion","Le moteur cible reconstruit les éléments compatibles.","The target editor rebuilds supported content.");
        Row(362,Color.LightSteelBlue,"Vérification","Verification","Le rapport détaille les résultats et les pertes par fichier.","The report lists results and losses for each file.");
        ButtonAt(start,30,407,216,"Reconstruire une copie","Rebuild a copy",async (_,_)=>await Launch());
        start.BackColor=mint;
        start.ForeColor=BackColor;
        ButtonAt(cancel,258,407,101,"Arrêter","Stop",(_,_)=>cancellation?.Cancel());
        ButtonAt(report,420,407,156,"Voir le rapport","View report",(_,_)=>Review());
        ButtonAt(show,588,407,176,"Ouvrir le dossier","Open folder",(_,_)=>Open(last));
        cancel.Enabled=show.Enabled=false;
        journal.BackColor=Color.FromArgb(13,18,24);
        journal.ForeColor=mint;
        journal.BorderStyle=BorderStyle.None;
        Place(journal,30,466,734,172);
        journal.Anchor=AnchorStyles.Left|AnchorStyles.Right|AnchorStyles.Top|AnchorStyles.Bottom;
        MinimumSize=Size;
        project.TextChanged+=(_,_)=>RefreshEngines();
        target.SelectedIndexChanged+=(_,_)=>ShowCapabilities();
        FormClosing+=(_,e)=>e.Cancel=busy;
        try {if(File.Exists(preference)) English=File.ReadAllText(preference)=="en";} catch(IOException){}
        language.SelectedIndexChanged+=(_,_)=>{
            English=language.SelectedIndex==1;
            translate.ForEach(update=>update());
            RefreshEngines();
            try {
                Directory.CreateDirectory(Path.GetDirectoryName(preference)!);
                File.WriteAllText(preference,English?"en":"fr");
            } catch(Exception ex){journal.AppendText(ex.Message);}
        };
        language.SelectedIndex=English?1:0;
    }

    public void Review(string existing=null)
    {
        string file=existing ?? Path.Combine(last,"Bilan-Report.json");
        if(existing==null && (last=="" || !File.Exists(file)))
        {
            using var picker=new OpenFileDialog{Filter="Bilan / Report|Bilan-Report.json"};
            if(picker.ShowDialog(this)!=DialogResult.OK) return;
            file=picker.FileName;
        }
        try
        {
            using var viewer=new ReviewWindow(file,this);
            last=Path.GetDirectoryName(file)!;
            show.Enabled=true;
            viewer.ShowDialog(this);
        }
        catch(Exception ex){journal.AppendText(Environment.NewLine+ex.Message);}
    }

    void Open(string file)
    {
        try { Process.Start(new ProcessStartInfo(file){UseShellExecute=true}); }
        catch(Exception ex){journal.AppendText(ex.Message);}
    }

    void ShowCapabilities()
    {
        if(selectedSource==null || target.SelectedItem is not Engine engine) return;
        try
        {
            bool graphs=Migration.SupportsGraphs(selectedSource) && Migration.SupportsGraphs(engine);
            journal.Text="Source · "+selectedSource+Environment.NewLine+
                (graphs ? T("Blueprints Actor · Module disponible pour les deux versions.",
                            "Actor Blueprints · Helper available for both builds.")
                        : engine.Id=="5.1" && Migration.SupportsGraphs(engine)
                          ? T("Blueprints · Interfaces, composants, événements et timelines compatibles.",
                              "Blueprints · Compatible interfaces, components, events and timelines.")
                        : T("Blueprints Actor indisponibles pour ces versions. Les autres assets seront traités.",
                            "Actor Blueprints unavailable for these builds. Other assets will still be processed."))+
                Environment.NewLine+T("Utilise un projet de confiance. Les scripts de construction peuvent s’exécuter.",
                                      "Use a trusted project. Construction scripts may run.");
        }
        catch(Exception ex){journal.Text=ex.Message;}
    }

    void RefreshEngines()
    {
        var previous=target.SelectedItem as Engine;
        selectedSource=null;
        target.Items.Clear();
        start.Enabled=false;
        state.Text=T("Sélectionne un projet","Select a project");
        journal.Text=T("Le rapport détaillera les éléments manquants ou incomplets.","The report will list missing and partially recovered items.");
        if(!File.Exists(project.Text)) return;
        try
        {
            var engines=Engine.Scan();
            var source=Migration.Source(project.Text,engines);
            selectedSource=source;
            state.Text=$"UE {source.Version}   →   {T("Cible","Target")}";
            foreach(var e in engines.Where(source.CanTarget)) target.Items.Add(e);
            if(target.Items.Count==0) throw new Exception(T("Aucun moteur antérieur compatible.","No compatible older engine."));
            if(previous!=null && target.Items.Contains(previous)) target.SelectedItem=previous;
            else target.SelectedItem=target.Items.Cast<Engine>().FirstOrDefault(e=>e.Family==source.Family);
            start.Enabled=true;
        }
        catch(Exception ex){journal.Text=ex.Message;}
    }

    async Task Launch()
    {
        if(target.SelectedItem is not Engine engine || string.IsNullOrWhiteSpace(output.Text)){
            journal.Text=T("Choisis un moteur et un dossier.","Choose an engine and destination folder.");
            return;
        }
        string path=project.Text,dest=output.Text;
        busy=true;
        cancellation=new();
        journal.Clear();
        last=reportPath="";
        foreach(Control c in Controls) if(c is not Label && c!=journal) c.Enabled=false;
        cancel.Enabled=true;
        try
        {
            await Task.Run(()=>Migration.Run(path,dest,engine,
                line=>Invoke(()=>journal.AppendText(line+Environment.NewLine)),
                cancellation.Token,file=>{
                    reportPath=file;
                    last=Path.GetDirectoryName(file)!;
                }));
        }
        catch(OperationCanceledException){journal.AppendText(T("Copie interrompue. Ne pas utiliser.","Cancelled. Discard this copy."));}
        catch(Exception ex){journal.AppendText(ex.Message);}
        finally
        {
            busy=false;
            foreach(Control c in Controls) c.Enabled=true;
            cancel.Enabled=false;
            cancellation.Dispose();
            show.Enabled=File.Exists(reportPath);
        }
    }
}
