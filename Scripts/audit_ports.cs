// Session-only connector verification. Controller presence alone never verifies a socket.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Management;
using System.Runtime.InteropServices;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[DataContract] public sealed class AuditPort {
    [DataMember(Name="label")] public string Label;
    [DataMember(Name="kind")] public string Kind;
    [DataMember(Name="verified")] public bool Verified;
    [DataMember(Name="stable_socket")] public bool StableSocket;
    [DataMember(Name="evidence")] public string Evidence;
    [DataMember(Name="display",EmitDefaultValue=false)] public string Display;
    [DataMember(Name="socket",EmitDefaultValue=false)] public string Socket;
    [DataMember(Name="location",EmitDefaultValue=false)] public string Location;
}
[DataContract] public sealed class PortAuditPacket {
    [DataMember(Name="ports")] public AuditPort[] Ports;
    [DataMember(Name="complete")] public bool Complete;
    [DataMember(Name="inventory_edited")] public bool InventoryEdited;
    [DataMember(Name="discovery_only")] public bool DiscoveryOnly;
    [DataMember(Name="verdict",EmitDefaultValue=false)] public string Verdict;
}
public sealed class PortConnection {
    public string Key,Kind,Name,Proof,SocketKind,LocationKey;
    public bool CanAutoMap,StableSocket;
    public PortConnection(string key,string kind,string name,string proof,bool autoMap){Key=key;Kind=kind;Name=name;Proof=proof;CanAutoMap=autoMap;}
}
public sealed class PortAuditState {
    public static PortAuditState Current;
    public readonly List<AuditPort> Ports=new List<AuditPort>();
    private readonly Dictionary<string,string> bindings=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
    private readonly HashSet<string> blocked=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
    public event Action Changed;
    public string Verdict;public bool InventoryEdited,DiscoveryOnly,BaselineReady;public int UnidentifiedCount;
    private readonly HashSet<string> unidentifiedLogged=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
    private HashSet<string> lastObserved=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
    public static string Family(string kind){string k=(kind??"").ToUpperInvariant();if(k.Contains("USB"))return "USB";if(k.Contains("HDMI"))return "HDMI";if(k=="VGA")return "VGA";if(k=="DVI")return "DVI";if(k.Contains("DISPLAYPORT")||k.Contains("MINIDP"))return "DP";if(k.Contains("RJ45")||k.Contains("RJ-45")||k.StartsWith("ETHERNET"))return "LAN";return k;}
    public static PortAuditState FromContext(AuditContext context){PortAuditState state=new PortAuditState();state.DiscoveryOnly=context.PortDiscoveryOnly;state.InventoryEdited=state.DiscoveryOnly;state.Verdict=context.PortVerdict=="F"?"INCIDENCIA":null;HashSet<string> seen=new HashSet<string>();foreach(AuditPort p in context.Ports??new AuditPort[0])if(p!=null && !String.IsNullOrWhiteSpace(p.Label) && seen.Add(p.Label)){
        if(state.DiscoveryOnly && (!p.Verified||!p.StableSocket||String.IsNullOrWhiteSpace(p.Socket)))continue;
        AuditPort saved=new AuditPort{StableSocket=p.StableSocket,Label=p.Label,Kind=p.Kind,Verified=p.Verified,Evidence=p.Evidence,Display=p.Display,Socket=p.Socket,Location=p.Location};
        if(saved.Verified && ((!String.IsNullOrEmpty(saved.Socket)&&state.bindings.ContainsKey(saved.Socket))||(!String.IsNullOrEmpty(saved.Location)&&state.bindings.ContainsKey(saved.Location)))){saved.Verified=false;saved.Socket=null;saved.Location=null;saved.Evidence="Identidad duplicada; repetir comprobación";}
        if(state.DiscoveryOnly){if(!saved.Verified)continue;saved.Label=saved.Kind+" "+(1+state.Ports.FindAll(delegate(AuditPort x){return x.Kind==saved.Kind;}).Count);}
        if(!saved.Verified){if(!String.IsNullOrEmpty(saved.Socket))state.blocked.Add(saved.Socket);if(!String.IsNullOrEmpty(saved.Location))state.blocked.Add(saved.Location);}
        state.Ports.Add(saved);if(saved.Verified){if(!String.IsNullOrEmpty(saved.Socket))state.bindings[saved.Socket]=saved.Label;if(!String.IsNullOrEmpty(saved.Location))state.bindings[saved.Location]=saved.Label;}
    }return state;}
    public bool Complete {get{if(Ports.Count==0)return false;foreach(AuditPort p in Ports)if(!p.Verified)return false;return true;}}
    public int VerifiedCount {get{int n=0;foreach(AuditPort p in Ports)if(p.Verified)n++;return n;}}
    public bool Assign(string label,PortConnection connection,bool manual){
        if(DiscoveryOnly && (connection==null||!connection.StableSocket))return false;
        AuditPort port=Ports.Find(delegate(AuditPort p){return p.Label==label;});if(port==null)return false;
        if(connection!=null && Family(port.Kind)!=connection.Kind)return false;
        if(connection==null && !manual)return false;
        if(connection!=null){string prior;if(bindings.TryGetValue(connection.Key,out prior)&&prior!=label)return false;if(!String.IsNullOrEmpty(connection.LocationKey)&&bindings.TryGetValue(connection.LocationKey,out prior)&&prior!=label)return false;bindings[connection.Key]=label;if(!String.IsNullOrEmpty(connection.LocationKey))bindings[connection.LocationKey]=label;}
        port.StableSocket=connection!=null && connection.StableSocket;
        port.Socket=connection==null?null:connection.Key;port.Location=connection==null?null:connection.LocationKey;port.Verified=true;port.Display=connection!=null && connection.Kind=="USB"?(connection.SocketKind??"USB"):port.Kind;port.Evidence=connection!=null?connection.Proof+(connection.Kind=="USB" && connection.SocketKind==null?" · tipo de conector no publicado":"")+(manual?" · puerto identificado por técnico":" · detección automática"):"Prueba física confirmada por técnico";
        AuditTestLog.Write("puertos",port.Label+" | ✓ Conexión comprobada | "+port.Evidence);Publish();return true;
    }
    public void Reset(string label){if(DiscoveryOnly)return;AuditPort p=Ports.Find(delegate(AuditPort x){return x.Label==label;});if(p==null)return;if(!String.IsNullOrEmpty(p.Socket))blocked.Add(p.Socket);if(!String.IsNullOrEmpty(p.Location))blocked.Add(p.Location);p.Verified=false;p.Socket=null;p.Location=null;p.Display=null;p.Evidence="Pendiente de inserción/prueba";foreach(string key in new List<string>(bindings.Keys))if(bindings[key]==label)bindings.Remove(key);AuditTestLog.Write("puertos",label+" | Verificación retirada por técnico");Publish();}
    private void ObserveDiscovered(List<PortConnection> connections){
        HashSet<string> now=new HashSet<string>(StringComparer.OrdinalIgnoreCase);foreach(PortConnection c in connections)if(c!=null&&!String.IsNullOrWhiteSpace(c.Key))now.Add(c.Key);
        UnidentifiedCount=0;foreach(PortConnection c in connections)if(c!=null && (!c.CanAutoMap||!c.StableSocket)){UnidentifiedCount++;if(unidentifiedLogged.Add(c.Key??c.Name??"sin identificador"))AuditTestLog.Write("puertos-no-contabilizado",c.Kind+" | "+c.Name+" | sin identidad de toma estable; no se suma");}
        if(!BaselineReady){BaselineReady=true;lastObserved=now;AuditTestLog.Write("puertos","Línea base establecida; conexiones iniciales no cuentan. Desconectar y reconectar para probar.");Publish();return;}
        foreach(PortConnection c in connections){
            if(c==null||!c.CanAutoMap||!c.StableSocket||String.IsNullOrWhiteSpace(c.Key))continue;
            string previous;
            if(bindings.TryGetValue(c.Key,out previous)||(!String.IsNullOrWhiteSpace(c.LocationKey)&&bindings.TryGetValue(c.LocationKey,out previous))){bindings[c.Key]=previous;if(!String.IsNullOrWhiteSpace(c.LocationKey))bindings[c.LocationKey]=previous;continue;}
            if(lastObserved.Contains(c.Key))continue; // Require an insertion after baseline, not an already occupied socket.
            string kind=c.Kind=="USB"?(c.SocketKind??"USB-A"):c.Kind=="DP"?"DisplayPort":c.Kind=="LAN"?"RJ45":c.Kind;
            if(String.IsNullOrWhiteSpace(kind))continue;
            int number=1+Ports.FindAll(delegate(AuditPort p){return p.Kind==kind;}).Count;if(number>32||Ports.Count>=2048)continue;
            AuditPort added=new AuditPort{Kind=kind,Label=kind+" "+number};Ports.Add(added);Verdict=null;Assign(added.Label,c,false);
        }
        lastObserved=now;Publish();
    }
    public void Observe(List<PortConnection> connections){
        if(DiscoveryOnly){ObserveDiscovered(connections);return;}
        blocked.RemoveWhere(delegate(string key){return !connections.Exists(delegate(PortConnection c){return c.Key==key||c.LocationKey==key;});});
        HashSet<string> observed=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach(PortConnection c in connections){if(!c.CanAutoMap||!c.StableSocket||blocked.Contains(c.Key)||(!String.IsNullOrEmpty(c.LocationKey)&&blocked.Contains(c.LocationKey))||!observed.Add(c.Key))continue;string label;
            if(bindings.TryGetValue(c.Key,out label)||(!String.IsNullOrEmpty(c.LocationKey)&&bindings.TryGetValue(c.LocationKey,out label))){
                AuditPort bound=Ports.Find(delegate(AuditPort p){return p.Label==label;});if(bound!=null && bound.Socket!=c.Key){bindings[c.Key]=label;bound.Socket=c.Key;Publish();}continue;}
            if(c.Kind=="USB" && String.IsNullOrEmpty(c.SocketKind)){if(unidentifiedLogged.Add(c.Key))AuditTestLog.Write("puertos","Formato USB no publicado; confirmar manualmente sin asignación automática");continue;}
            AuditPort existing=Ports.Find(delegate(AuditPort p){return p.Verified && String.IsNullOrEmpty(p.Socket) && Family(p.Kind)==c.Kind && (c.SocketKind==null||(c.SocketKind=="USB-C"?p.Kind.StartsWith("USB-C",StringComparison.OrdinalIgnoreCase):p.Kind==c.SocketKind)||p.Display=="USB");});
            if(existing!=null){Assign(existing.Label,c,false);continue;}
            // Rows are inventory capacity, not numbered physical sockets. Credit each distinct socket once.
            AuditPort slot=Ports.Find(delegate(AuditPort p){return !p.Verified && Family(p.Kind)==c.Kind && (c.SocketKind==null||(c.SocketKind=="USB-C"?p.Kind.StartsWith("USB-C",StringComparison.OrdinalIgnoreCase):String.Equals(p.Kind,c.SocketKind,StringComparison.OrdinalIgnoreCase)));});
            if(slot==null && c.SocketKind!=null){
                AuditPort unknown=Ports.Find(delegate(AuditPort p){return p.Verified && (c.SocketKind=="USB-C"?p.Kind.StartsWith("USB-C",StringComparison.OrdinalIgnoreCase):p.Kind==c.SocketKind) && p.Display=="USB";});
                AuditPort spare=Ports.Find(delegate(AuditPort p){return !p.Verified && Family(p.Kind)==c.Kind;});
                if(unknown!=null && spare!=null){spare.Verified=true;spare.Evidence=unknown.Evidence;spare.Display=unknown.Display;spare.Socket=unknown.Socket;spare.Location=unknown.Location;foreach(string key in new List<string>(bindings.Keys))if(bindings[key]==unknown.Label)bindings[key]=spare.Label;unknown.Verified=false;unknown.Socket=null;unknown.Location=null;unknown.Display=null;slot=unknown;}
            }
            if(slot!=null)Assign(slot.Label,c,false);
        }
    }
    public void EditInventory(Dictionary<string,int> counts){
        if(DiscoveryOnly)throw new InvalidOperationException("En modo inserciones no se añaden cantidades manuales");
        int total=0;foreach(KeyValuePair<string,int> entry in counts){if(entry.Value<0||entry.Value>32||String.IsNullOrWhiteSpace(entry.Key)||entry.Key.Length>40)throw new ArgumentException("Inventario no válido");total+=entry.Value;}if(total>2048)throw new ArgumentException("Inventario demasiado grande");
        List<AuditPort> old=new List<AuditPort>(Ports);Ports.Clear();bindings.Clear();blocked.Clear();Verdict=null;
        foreach(KeyValuePair<string,int> entry in counts){if(entry.Value<0||entry.Value>32||String.IsNullOrWhiteSpace(entry.Key)||entry.Key.Length>40)throw new ArgumentException("Inventario no válido");List<AuditPort> same=old.FindAll(delegate(AuditPort p){return p.Kind==entry.Key;});same.Sort(delegate(AuditPort a,AuditPort b){return b.Verified.CompareTo(a.Verified);});
            for(int i=1;i<=entry.Value;i++){AuditPort p=i<=same.Count?same[i-1]:new AuditPort{Kind=entry.Key};p.Label=entry.Key+" "+i;Ports.Add(p);if(p.Verified){if(!String.IsNullOrEmpty(p.Socket))bindings[p.Socket]=p.Label;if(!String.IsNullOrEmpty(p.Location))bindings[p.Location]=p.Label;}}
        }
        InventoryEdited=true;if(AuditContext.Current!=null)AuditContext.Current.Ports=Ports.ToArray();AuditTestLog.Write("puertos-inventario","Inventario corregido por técnico; tomas="+Ports.Count);Publish();
    }
    public void Publish(){if(DiscoveryOnly && AuditContext.Current!=null)AuditContext.Current.Ports=Ports.ToArray();PortAuditPacket packet=new PortAuditPacket{Ports=Ports.ToArray(),Complete=Complete,InventoryEdited=InventoryEdited,DiscoveryOnly=DiscoveryOnly,Verdict=Verdict=="INCIDENCIA"?"F":Verdict=="OK (manual)"?"OK":null};using(MemoryStream stream=new MemoryStream()){new DataContractJsonSerializer(typeof(PortAuditPacket)).WriteObject(stream,packet);Console.WriteLine("AUDIT_PORTS:"+Convert.ToBase64String(stream.ToArray()));Console.Out.Flush();}if(Changed!=null)Changed();}
}
public static class NativePortConnections {
    [StructLayout(LayoutKind.Sequential)]private struct Info {public uint Size;public Guid ClassGuid;public uint DevInst;public UIntPtr Reserved;}
    [DllImport("setupapi.dll",CharSet=CharSet.Unicode,SetLastError=true)]private static extern IntPtr SetupDiGetClassDevs(IntPtr guid,string enumerator,IntPtr parent,uint flags);
    [DllImport("setupapi.dll",SetLastError=true)]private static extern bool SetupDiEnumDeviceInfo(IntPtr set,uint index,ref Info info);
    [DllImport("setupapi.dll",CharSet=CharSet.Unicode,SetLastError=true)]private static extern bool SetupDiGetDeviceRegistryProperty(IntPtr set,ref Info info,uint property,out uint type,byte[] buffer,uint length,out uint required);
    [DllImport("setupapi.dll",CharSet=CharSet.Unicode,SetLastError=true)]private static extern bool SetupDiGetDeviceInstanceId(IntPtr set,ref Info info,StringBuilder id,uint length,out uint required);
    [DllImport("setupapi.dll")]private static extern bool SetupDiDestroyDeviceInfoList(IntPtr set);
    [DllImport("cfgmgr32.dll")]private static extern uint CM_Get_DevNode_Status(out uint status,out uint problem,uint instance,uint flags);
    [DllImport("cfgmgr32.dll")]private static extern uint CM_Get_Parent(out uint parent,uint instance,uint flags);
    private static readonly HashSet<string> failures=new HashSet<string>();
    private static void Failure(string source,Exception ex){lock(failures)if(failures.Add(source+ex.GetType().Name))AuditTestLog.Write("puertos-deteccion",source+" no disponible; no se asigna aprobado",ex);}
    private static string Property(IntPtr set,ref Info info,uint code){uint type,required;byte[] buffer=new byte[16384];if(!SetupDiGetDeviceRegistryProperty(set,ref info,code,out type,buffer,(uint)buffer.Length,out required))return "";return Encoding.Unicode.GetString(buffer,0,(int)Math.Min(required,(uint)buffer.Length)).Split('\0')[0];}
    private static uint Capabilities(IntPtr set,ref Info info){uint type,required;byte[] data=new byte[4];return SetupDiGetDeviceRegistryProperty(set,ref info,15,out type,data,4,out required)&&required==4?BitConverter.ToUInt32(data,0):0;}
    public static List<PortConnection> Read(){
        List<PortConnection> result=new List<PortConnection>();HashSet<string> seen=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        List<UsbSocketNode> usbNodes=new List<UsbSocketNode>();
        try{IntPtr set=SetupDiGetClassDevs(IntPtr.Zero,"USB",IntPtr.Zero,6);if(set==new IntPtr(-1))throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());try{
            for(uint i=0;;i++){Info info=new Info();info.Size=(uint)Marshal.SizeOf(typeof(Info));if(!SetupDiEnumDeviceInfo(set,i,ref info)){int error=Marshal.GetLastWin32Error();if(error!=259)throw new System.ComponentModel.Win32Exception(error);break;}
                uint status,problem;if(CM_Get_DevNode_Status(out status,out problem,info.DevInst,0)!=0 || problem!=0 || (status&8)==0)continue;
                string service=Property(set,ref info,4);StringBuilder id=new StringBuilder(1024);uint required;if(!SetupDiGetDeviceInstanceId(set,ref info,id,1024,out required))continue;
                string name=Property(set,ref info,12);if(name.Length==0)name=Property(set,ref info,0);uint parent;CM_Get_Parent(out parent,info.DevInst,0);
                usbNodes.Add(new UsbSocketNode{Instance=info.DevInst,Parent=parent,Id=id.ToString(),Name=name,Service=service,Location=Property(set,ref info,35),LocationInfo=Property(set,ref info,13),Started=true,Removable=(Capabilities(set,ref info)&4)!=0});
            }
        }finally{SetupDiDestroyDeviceInfoList(set);}}catch(Exception ex){Failure("USB/SetupAPI",ex);}
        try{Dictionary<uint,UsbSocketNode> nodes=new Dictionary<uint,UsbSocketNode>();foreach(UsbSocketNode node in usbNodes)nodes[node.Instance]=node;
            foreach(UsbSocketNode node in usbNodes){UsbSocketNode parent;if(nodes.TryGetValue(node.Parent,out parent) && (parent.Service??"").IndexOf("HUB",StringComparison.OrdinalIgnoreCase)>=0)node.Connector=UsbConnectorNative.Read(parent.Id,node.Location,node.LocationInfo);}
            foreach(UsbSocketNode node in usbNodes){if(node.Root)continue;string detail=node.Name+" | ubicación="+node.Location+" | extraíble="+node.Removable+" | conector="+(node.Connector!=null && node.Connector.Known?(node.Connector.External?"externo":"interno"):"no publicado");lock(failures)if(failures.Add("USB-topologia:"+detail))AuditTestLog.Write("USB-topologia",detail);}
            result.AddRange(UsbSocketRules.Group(usbNodes));
        }catch(Exception ex){Failure("USB/conectores",ex);}
        try{foreach(AuditVideoNative.VideoTarget target in AuditVideoNative.Read()){
            if(!target.active)continue;string kind=target.technology==0?"VGA":target.technology==4?"DVI":target.technology==5?"HDMI":target.technology==10?"DP":null;if(kind==null)continue;
            string key="VIDEO:"+target.adapter+":"+target.technology+":"+(target.name_valid?target.connector.ToString():target.target.ToString());if(!seen.Add(key))continue;
            result.Add(new PortConnection(key,kind,"Pantalla externa · "+kind,"Ruta de vídeo activa · confirmar imagen en pantalla externa",target.name_valid && target.adapter_native){StableSocket=kind!="DP" && target.name_valid && target.adapter_native && target.connector>=0});
        }}catch(Exception ex){Failure("Vídeo/CCD",ex);}
        try{using(ManagementObjectSearcher query=new ManagementObjectSearcher(new ManagementScope("root\\StandardCimv2"),new ObjectQuery("SELECT Name,InterfaceGuid,PnPDeviceID,MediaConnectState FROM MSFT_NetAdapter WHERE HardwareInterface=True AND Virtual=False AND InterfaceType=6 AND MediaConnectState=1"),new EnumerationOptions{Timeout=TimeSpan.FromSeconds(4),ReturnImmediately=false}))using(ManagementObjectCollection rows=query.Get())foreach(ManagementObject row in rows)using(row){string pnp=Convert.ToString(row["PnPDeviceID"]);if(!pnp.StartsWith("PCI\\",StringComparison.OrdinalIgnoreCase)&&!pnp.StartsWith("ACPI\\",StringComparison.OrdinalIgnoreCase))continue;string key="LAN:"+Convert.ToString(row["InterfaceGuid"]);if(!seen.Add(key))continue;result.Add(new PortConnection(key,"LAN",Convert.ToString(row["Name"]),"Enlace Ethernet activo (no equivale a acceso a Internet)",true){StableSocket=!String.IsNullOrWhiteSpace(Convert.ToString(row["InterfaceGuid"]))});}}
        catch(Exception ex){Failure("Ethernet/enlace",ex);}
        return result;
    }
}
public sealed class PortsTestForm:AuditTestForm {
    public static bool LayoutTestMode;
    public static string[] CatalogNames=new string[]{"USB-A","USB-C","HDMI","Audio","RJ45","DisplayPort","VGA","DVI"};
    private readonly PortAuditState state;private readonly ListView ports=new ListView{Dock=DockStyle.Fill,View=View.Details,FullRowSelect=true,MultiSelect=false,HideSelection=false};
    private readonly Label info=new Label{Dock=DockStyle.Top,Padding=new Padding(8)};
    private readonly FlowLayoutPanel buttons=new FlowLayoutPanel{Dock=DockStyle.Bottom,AutoScroll=true,WrapContents=true,Height=100};
    private readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();private volatile bool reading,closing;private string signature="";
    public PortsTestForm(PortAuditState model,Action<bool> evaluated=null):base("Probar puertos"){
        state=model;Rectangle area=Screen.FromPoint(Cursor.Position).WorkingArea;Size=new Size(Math.Min(1100,area.Width),Math.Min(760,area.Height));MinimumSize=new Size(Math.Min(650,area.Width),Math.Min(420,area.Height));
        ports.Columns.Add("Puerto",180);ports.Columns.Add("Estado",170);ports.Columns.Add("Dispositivo / comprobación",520);ports.BackColor=Color.FromArgb(16,26,40);ports.ForeColor=Color.WhiteSmoke;
        if(!state.DiscoveryOnly){buttons.Controls.Add(ActionButton("Editar lista de puertos",EditList));buttons.Controls.Add(ActionButton("Confirmar prueba manual",Manual));buttons.Controls.Add(ActionButton("Dejar pendiente",Reset));}else {buttons.Height=0;buttons.Visible=false;}
        Controls.Add(ports);Controls.Add(buttons);Controls.Add(info);state.Changed+=StateChanged;timer.Interval=1800;timer.Tick+=delegate{Poll();};
        Shown+=delegate{if(state.DiscoveryOnly)state.BaselineReady=false;Render();if(!LayoutTestMode){state.Publish();Poll();timer.Start();}};Resize+=delegate{ResizeContent();};
        FormClosed+=delegate{closing=true;timer.Stop();timer.Dispose();state.Changed-=StateChanged;};
        ManualTestVerdict.Attach(this,"puertos",delegate(bool passed){state.Verdict=passed?"OK (manual)":"INCIDENCIA";AuditTestLog.Write("puertos","Valoración global manual="+state.Verdict+"; cobertura="+state.VerifiedCount+"/"+state.Ports.Count);state.Publish();if(evaluated!=null)evaluated(passed);else ManualTestVerdict.Code=passed?20:21;});
    }
    public bool ValidateSingleList(){int count=0;foreach(Control c in Controls)if(c is ListView)count++;return count==1 && ports.Height>=64 && info.Bottom<=ports.Top && ports.Bottom<=buttons.Top+1;}
    private void StateChanged(){if(!closing)Render();}
    private void ResizeContent(){int width=Math.Max(160,ClientSize.Width-Padding.Horizontal);info.Height=Math.Max(66,TextRenderer.MeasureText(info.Text,info.Font,new Size(width-16,int.MaxValue),TextFormatFlags.WordBreak).Height+16);int total=0,row=48,rows=1;foreach(Control b in buttons.Controls){if(total+b.Width+b.Margin.Horizontal>width){rows++;total=0;}total+=b.Width+b.Margin.Horizontal;row=Math.Max(row,b.Height+b.Margin.Vertical);}buttons.Height=Math.Min(Math.Max(60,rows*row+8),Math.Max(80,ClientSize.Height/3));if(state.DiscoveryOnly)buttons.Height=0;if(ports.Columns.Count>2)ports.Columns[2].Width=Math.Max(200,width-360);}
    private void Render(){string selected=Selected();int top=ports.TopItem==null?0:ports.TopItem.Index;ports.BeginUpdate();ports.Items.Clear();foreach(AuditPort p in state.Ports){ListViewItem item=new ListViewItem(p.Verified?(p.Display??p.Kind):p.Kind){Tag=p.Label,ForeColor=p.Verified?Color.LightGreen:Color.WhiteSmoke};item.SubItems.Add(p.Verified?"✓ Comprobado":"Pendiente");item.SubItems.Add(p.Verified?p.Evidence:"Inserta un dispositivo o cable");ports.Items.Add(item);item.Selected=p.Label==selected;}if(top<ports.Items.Count && ports.Items.Count>0)ports.TopItem=ports.Items[top];ports.EndUpdate();info.Text=state.VerifiedCount+" / "+state.Ports.Count+" comprobados"+(state.Complete?" · ✓ TODOS COMPROBADOS":"")+"\r\nVerde: conexión comprobada · Blanco: pendiente. Las tomas ocupadas se reconocen y las nuevas inserciones completan la lista.\r\nSe conserva el verde al desconectar. Componentes internos y dispositivos de un hub no cuentan como tomas adicionales. Confirma imagen, audio y comunicación. Si falta información del controlador, utiliza la confirmación manual.";if(state.DiscoveryOnly)info.Text=state.VerifiedCount+" tomas comprobadas · Cada toma cuenta una sola vez.\r\n"+(state.BaselineReady?"Conecta ahora dispositivos o cables. Para probar una toma ya ocupada, desconecta, espera y reconecta.":"Preparando detección: espera antes de insertar dispositivos.")+"\r\nPrueba conexiones directas, sin bases/adaptadores. Se conserva el registro al desconectar. Sin identidad estable: "+state.UnidentifiedCount+" conexiones no se contabilizan. Esto no certifica que no existan más puertos.";ResizeContent();}
    private string Selected(){return ports.SelectedItems.Count>0?Convert.ToString(ports.SelectedItems[0].Tag):null;}
    private void EditList(){
        using(Form dialog=new Form{Text="Corregir conectores físicos del equipo",Size=new Size(500,620),StartPosition=FormStartPosition.CenterParent,BackColor=BackColor,ForeColor=ForeColor}){
            FlowLayoutPanel rows=new FlowLayoutPanel{Dock=DockStyle.Fill,AutoScroll=true,FlowDirection=FlowDirection.TopDown,WrapContents=false};Dictionary<string,NumericUpDown> inputs=new Dictionary<string,NumericUpDown>();List<string> kinds=new List<string>(CatalogNames??new string[0]);
            foreach(AuditPort port in state.Ports)if(!kinds.Contains(port.Kind))kinds.Add(port.Kind);
            foreach(string kind in kinds){if(inputs.ContainsKey(kind))continue;FlowLayoutPanel row=new FlowLayoutPanel{Width=420,Height=34};row.Controls.Add(new Label{Text=kind,Width=280,Height=30});NumericUpDown number=new NumericUpDown{Minimum=0,Maximum=32,Width=80,Value=state.Ports.FindAll(delegate(AuditPort p){return p.Kind==kind;}).Count};inputs[kind]=number;row.Controls.Add(number);rows.Controls.Add(row);}
            Button save=new Button{Text="Guardar inventario",Dock=DockStyle.Bottom,Height=42,DialogResult=DialogResult.OK};dialog.Controls.Add(rows);dialog.Controls.Add(save);dialog.AcceptButton=save;
            if(dialog.ShowDialog(this)==DialogResult.OK){Dictionary<string,int> counts=new Dictionary<string,int>();foreach(KeyValuePair<string,NumericUpDown> entry in inputs)counts[entry.Key]=(int)entry.Value.Value;state.EditInventory(counts);}
        }
    }
    private void Manual(){string label=Selected();if(label==null)return;if(MessageBox.Show(this,"¿Has probado físicamente este conector y confirmado que funciona?","Confirmación del técnico",MessageBoxButtons.YesNo)==DialogResult.Yes)state.Assign(label,null,true);}
    private void Reset(){string label=Selected();if(label!=null)state.Reset(label);}
    private void Poll(){if(reading||closing)return;reading=true;Thread thread=new Thread(delegate(){try{List<PortConnection> observed=NativePortConnections.Read();if(!closing && IsHandleCreated)BeginInvoke((Action)delegate{if(closing)return;state.Observe(observed);List<string> keys=new List<string>();foreach(PortConnection c in observed)keys.Add(c.Key);keys.Sort(StringComparer.OrdinalIgnoreCase);string current=String.Join("|",keys.ToArray());if(signature!=current){signature=current;AuditTestLog.Write("puertos-cambio","Conexiones externas="+observed.Count+"; verificadas="+state.VerifiedCount+"/"+state.Ports.Count);}});}catch(Exception ex){if(!closing)AuditTestLog.Write("puertos","Error de supervisión",ex);}finally{reading=false;}});thread.IsBackground=true;thread.Start();}
}
