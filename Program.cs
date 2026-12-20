using System.Diagnostics;

static class Program
{
    [STAThread]
    static int Main(string[] args)
    {
        if (args.Length == 3)
        {
            try
            {
                Migration.Run(args[0],args[2],Engine.Scan().Single(e=>e.Version.ToString(2)==args[1]), Console.WriteLine);
                return 0;
            }
            catch(Exception e) { Console.Error.WriteLine(e); return 1; }
        }
        ApplicationConfiguration.Initialize();
        Application.Run(new Dashboard());
        return 0;
    }
}

class Dashboard : Form
{
    readonly TextBox project = new(), output = new();
    readonly ComboBox target = new() {DropDownStyle=ComboBoxStyle.DropDownList};
    readonly Label state = new();
    readonly TextBox journal = new() { ReadOnly=true,Multiline=true,ScrollBars=ScrollBars.Vertical };
    readonly Button start = new(), show = new(), cancel = new();
    CancellationTokenSource cancellation;
    bool busy;
    string last = "";

    public Dashboard()
    {
        Text = "Project Downgrader   /   0.1.0";
        Font = new Font("Segoe UI",10);
        BackColor = Color.FromArgb(22,28,37);
        ForeColor = Color.WhiteSmoke;
        ClientSize = new Size(720,580);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleMode = AutoScaleMode.Dpi;
        var mint = Color.FromArgb(99,228,198);
        void Place(Control c,int x,int y,int w,int h)
        {
            c.SetBounds(x,y,w,h);
            Controls.Add(c);
        }
        void LabelAt(string text,int y) => Place(new Label {Text=text},30,y,660,25);
        void ActionAt(Button b,string text,int x,int y,int width, EventHandler handler)
        {
            b.Text=text;
            b.FlatStyle=FlatStyle.Flat;
            b.FlatAppearance.BorderSize=0;
            b.BackColor=Color.FromArgb(47,62,81);
            b.Click+=handler;
            Place(b,x,y,width,34);
        }
        Place(new Label {Text="Project Downgrader",Font=new Font("Segoe UI",21,FontStyle.Bold)},27,17,500,49);
        Place(new Label {Text="UE 5   /   ALPHA",ForeColor=mint},570,34,120,26);
        LabelAt("Projet source   ·   Unreal Engine standard",82);
        Place(project,30,110,530,30);
        ActionAt(new(),"Parcourir…",570,106,120,(_,_)=>{
            using var d=new OpenFileDialog { Filter="Projet Unreal|*.uproject" };
            if(d.ShowDialog()==DialogResult.OK) project.Text=d.FileName;
        });
        Place(state,30,158,285,30);
        Place(target,320,154,240,30);
        ActionAt(new(),"Actualiser",570,150,120,(_,_)=>RefreshEngines());
        LabelAt("Dossier de sortie   ·   Un nouveau sous-dossier sera créé",203);
        Place(output,30,231,530,30);
        output.Text=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),"UE-Recovery");
        ActionAt(new(),"Choisir…",570,227,120,(_,_)=>{
            using var d=new FolderBrowserDialog();
            if(d.ShowDialog()==DialogResult.OK) output.Text=d.SelectedPath;
        });
        Place(new Label {Text="Reconstruction partielle des décors statiques, textures et sons. Les Blueprints, matériaux, plugins et le code restent à reprendre. Ferme le projet avant la copie.",ForeColor=Color.LightSteelBlue},30,280,660,58);
        ActionAt(start,"Reconstruire une copie",30,345,245,async (_,_)=>await Launch());
        start.BackColor=mint;
        start.ForeColor=BackColor;
        ActionAt(show,"Ouvrir le résultat",505,345,185,(_,_)=>Process.Start(new ProcessStartInfo(last){UseShellExecute=true}));
        show.Enabled=false;
        ActionAt(cancel,"Arrêter",290,345,110,(_,_)=>cancellation?.Cancel());
        cancel.Enabled=false;
        journal.BackColor=Color.FromArgb(13,18,24);
        journal.ForeColor=mint;
        journal.BorderStyle=BorderStyle.None;
        Place(journal,30,402,660,150);
        project.TextChanged+=(_,_)=>RefreshEngines();
        FormClosing+=(_,e)=>e.Cancel=busy;
        RefreshEngines();
    }

    void RefreshEngines()
    {
        target.Items.Clear();
        start.Enabled=false;
        state.Text="Sélectionne un projet";
        if (!File.Exists(project.Text)) return;
        try
        {
            var v=Migration.Source(project.Text);
            var engines=Engine.Scan();
            state.Text=$"UE {v}    →    Version cible";
            if (!engines.Any(e=>e.Version.Minor==v.Minor)) throw new Exception($"UE {v} introuvable.");
            foreach(var e in engines.Where(e=>e.Version.Minor<v.Minor)) target.Items.Add(e);
            if(target.Items.Count==0) throw new Exception("Aucune version antérieure détectée.");
            target.SelectedIndex=0;
            start.Enabled=true;
            journal.Clear();
        }
        catch(Exception ex) {journal.Text=ex.Message;}
    }

    async Task Launch()
    {
        if (target.SelectedItem is not Engine engine || string.IsNullOrWhiteSpace(output.Text)) return;
        string path=project.Text, dest=output.Text;
        busy=true;
        cancellation=new();
        journal.Clear();
        foreach(Control c in Controls) if(c is not Label && c!=journal) c.Enabled=false;
        cancel.Enabled=true;
        try
        {
            last=await Task.Run(()=>Migration.Run(path,dest,engine,
                line=>Invoke(()=>journal.AppendText(line+Environment.NewLine)),cancellation.Token));
            journal.AppendText("Consulte Rapport.txt avant d’ouvrir Recovered.");
        }
        catch(OperationCanceledException) {last=""; journal.AppendText("Arrêt demandé. Copie incomplète à écarter.");}
        catch(Exception ex) {last=""; journal.AppendText(ex.Message);}
        finally
        {
            busy=false;
            foreach(Control c in Controls) c.Enabled=true;
            cancel.Enabled=false;
            cancellation.Dispose();
            show.Enabled=last!="";
        }
    }
}
