using System.Text.Json;
using static Language;

sealed class ReviewWindow : Form
{
    record Entry(string file,string status,string etat,string[] details);
    public ReviewWindow(string path,Form owner)
    {
        using var doc=JsonDocument.Parse(File.ReadAllText(path));
        var root=doc.RootElement;
        if(root.GetProperty("schema").GetInt32()!=1)
            throw new InvalidDataException(T("Version de rapport inconnue","Unknown report version"));
        var rows=root.GetProperty("packages").Deserialize<Entry[]>();
        var warnings=root.GetProperty("warnings").Deserialize<string[]>();
        string general=string.Join(Environment.NewLine,new[]{root.GetProperty("failure").GetString()}.Concat(warnings)
            .Where(s=>!string.IsNullOrEmpty(s)));
        string[] keys={"","failed","partial","unverified","reloaded"};
        string[] labels={T("Tous","All"),T("Échecs","Failed"),T("Partiels","Partial"),
            T("Non vérifiés","Unverified"),T("Relus sans signalement","Reloaded without issues")};
        Text=T("Bilan de conversion","Migration report")+"   /   "+Path.GetDirectoryName(path);
        Icon=owner.Icon;
        Font=owner.Font;
        BackColor=owner.BackColor;
        ForeColor=owner.ForeColor;
        StartPosition=FormStartPosition.CenterParent;
        AutoScaleMode=AutoScaleMode.Font;
        ClientSize=new Size(960,630);
        MinimumSize=new Size(800,500);
        Padding=new Padding(16);
        var bar=new FlowLayoutPanel{Dock=DockStyle.Top,Height=46};
        var filter=new ComboBox{Width=275,DropDownStyle=ComboBoxStyle.DropDownList};
        var query=new TextBox{Width=340,PlaceholderText=T("Rechercher un fichier ou un diagnostic","Search files or diagnostics")};
        var count=new Label{AutoSize=true,Padding=new Padding(8,5,0,0)};
        bar.Controls.AddRange(new Control[]{filter,query,count});
        var list=new ListView{Dock=DockStyle.Fill,View=View.Details,FullRowSelect=true,MultiSelect=false,
            HideSelection=false,BackColor=Color.FromArgb(13,18,24),ForeColor=ForeColor,BorderStyle=BorderStyle.None};
        list.Columns.Add(T("État","Status"),140);
        list.Columns.Add(T("Fichier","File"),760);
        var detail=new TextBox{Dock=DockStyle.Bottom,Height=155,Multiline=true,ReadOnly=true,
            ScrollBars=ScrollBars.Vertical,BackColor=BackColor,ForeColor=ForeColor,BorderStyle=BorderStyle.None};
        var notice=new Label{Dock=DockStyle.Top,Height=35,ForeColor=Color.FromArgb(252,199,119),
            Text=root.GetProperty("clean").GetBoolean()
            ? T("Relecture sans signalement. Vérifier le rendu.","Reload checks passed. Check rendering.")
            : T("Contrôle requis. Désélectionner la ligne pour voir les alertes générales.",
                "Review required. Clear selection to see general warnings.")};
        Controls.AddRange(new Control[]{list,detail,notice,bar});
        foreach(var key in keys)
            filter.Items.Add(labels[filter.Items.Count]+"  ("+rows.Count(r=>key=="" || key==r.status)+")");
        void RefreshRows()
        {
            string key=keys[filter.SelectedIndex],term=query.Text.Trim();
            bool Match(string s)=>s.Contains(term,StringComparison.OrdinalIgnoreCase);
            list.BeginUpdate();
            try
            {
                list.Items.Clear();
                foreach(var r in rows)
                {
                    if(key!="" && key!=r.status || !Match(r.file) && !r.details.Any(Match)) continue;
                    list.Items.Add(new ListViewItem(new[]{English?r.status:r.etat,r.file}){Tag=r,
                        ForeColor=r.status switch {"failed"=>Color.LightSalmon,"partial"=>Color.Wheat,
                            "reloaded"=>Color.Aquamarine,_=>Color.LightSteelBlue}});
                }
                count.Text=list.Items.Count+" / "+rows.Length;
                detail.Text=general;
            }
            finally {list.EndUpdate();}
        }
        list.SelectedIndexChanged+=(_,_)=>{
            if(list.SelectedItems.Count==0){detail.Text=general;return;}
            var r=(Entry)list.SelectedItems[0].Tag;
            detail.Text=r.file+Environment.NewLine+string.Join(Environment.NewLine,r.details);
        };
        query.TextChanged+=(_,_)=>RefreshRows();
        filter.SelectedIndexChanged+=(_,_)=>RefreshRows();
        filter.SelectedIndex=0;
    }
}
