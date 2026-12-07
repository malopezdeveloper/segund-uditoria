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
    [DataMember(Name="evidence")] public string Evidence;
}
[DataContract] public sealed class PortAuditPacket {
    [DataMember(Name="ports")] public AuditPort[] Ports;
    [DataMember(Name="complete")] public bool Complete;
    [DataMember(Name="verdict",EmitDefaultValue=false)] public string Verdict;
}
public sealed class PortConnection {
    public string Key,Kind,Name,Proof;
    public bool CanAutoMap;
    public PortConnection(string key,string kind,string name,string proof,bool autoMap){Key=key;Kind=kind;Name=name;Proof=proof;CanAutoMap=autoMap;}
}
public sealed class PortAuditState {
    public static PortAuditState Current;
    public readonly List<AuditPort> Ports=new List<AuditPort>();
    private readonly Dictionary<string,string> bindings=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
    public event Action Changed;
    public string Verdict;
    public static string Family(string kind){string k=(kind??"").ToUpperInvariant();if(k.Contains("USB"))return "USB";if(k.Contains("HDMI"))return "HDMI";if(k=="VGA")return "VGA";if(k=="DVI")return "DVI";if(k.Contains("DISPLAYPORT")||k.Contains("MINIDP"))return "DP";if(k.Contains("RJ45")||k.Contains("RJ-45")||k.StartsWith("ETHERNET"))return "LAN";return k;}
    public static PortAuditState FromContext(AuditContext context){PortAuditState state=new PortAuditState();state.Verdict=context.PortVerdict=="F"?"INCIDENCIA":null;HashSet<string> seen=new HashSet<string>();foreach(AuditPort p in context.Ports??new AuditPort[0])if(p!=null && !String.IsNullOrWhiteSpace(p.Label) && seen.Add(p.Label))state.Ports.Add(new AuditPort{Label=p.Label,Kind=p.Kind,Verified=p.Verified,Evidence=p.Evidence});return state;}
    public bool Complete {get{if(Ports.Count==0)return false;foreach(AuditPort p in Ports)if(!p.Verified)return false;return true;}}
    public int VerifiedCount {get{int n=0;foreach(AuditPort p in Ports)if(p.Verified)n++;return n;}}
    public bool Assign(string label,PortConnection connection,bool manual){
        AuditPort port=Ports.Find(delegate(AuditPort p){return p.Label==label;});if(port==null)return false;
        if(connection!=null && Family(port.Kind)!=connection.Kind)return false;
        if(connection==null && !manual)return false;
        if(connection!=null){string prior;if(bindings.TryGetValue(connection.Key,out prior)&&prior!=label)return false;bindings[connection.Key]=label;}
        port.Verified=true;port.Evidence=connection!=null?connection.Proof+(manual?" · puerto identificado por técnico":" · correspondencia única"):"Prueba física confirmada por técnico";
        AuditTestLog.Write("puertos",port.Label+" | ✓ Conexión comprobada | "+port.Evidence);Publish();return true;
    }
    public void Reset(string label){AuditPort p=Ports.Find(delegate(AuditPort x){return x.Label==label;});if(p==null)return;p.Verified=false;p.Evidence="Pendiente de inserción/prueba";foreach(string key in new List<string>(bindings.Keys))if(bindings[key]==label)bindings.Remove(key);AuditTestLog.Write("puertos",label+" | Verificación retirada por técnico");Publish();}
    public void Observe(List<PortConnection> connections){
        // Multiple identical socket types are not numbered by guesswork. USB includes internal devices.
        foreach(PortConnection c in connections){string label;if(bindings.TryGetValue(c.Key,out label)){AuditPort bound=Ports.Find(delegate(AuditPort p){return p.Label==label;});if(bound!=null && !bound.Verified)Assign(label,c,false);continue;}
            if(!c.CanAutoMap)continue;
            List<AuditPort> slots=Ports.FindAll(delegate(AuditPort p){return Family(p.Kind)==c.Kind;});
            int count=connections.FindAll(delegate(PortConnection x){return x.Kind==c.Kind;}).Count;
            if(slots.Count==1 && count==1 && !slots[0].Verified)Assign(slots[0].Label,c,false);
        }
    }
    public void Publish(){PortAuditPacket packet=new PortAuditPacket{Ports=Ports.ToArray(),Complete=Complete,Verdict=Verdict=="INCIDENCIA"?"F":Verdict=="OK (manual)"?"OK":null};using(MemoryStream stream=new MemoryStream()){new DataContractJsonSerializer(typeof(PortAuditPacket)).WriteObject(stream,packet);Console.WriteLine("AUDIT_PORTS:"+Convert.ToBase64String(stream.ToArray()));Console.Out.Flush();}if(Changed!=null)Changed();}
}
public static class NativePortConnections {
    [StructLayout(LayoutKind.Sequential)]private struct Info {public uint Size;public Guid ClassGuid;public uint DevInst;public UIntPtr Reserved;}
    [DllImport("setupapi.dll",CharSet=CharSet.Unicode,SetLastError=true)]private static extern IntPtr SetupDiGetClassDevs(IntPtr guid,string enumerator,IntPtr parent,uint flags);
    [DllImport("setupapi.dll",SetLastError=true)]private static extern bool SetupDiEnumDeviceInfo(IntPtr set,uint index,ref Info info);
    [DllImport("setupapi.dll",CharSet=CharSet.Unicode,SetLastError=true)]private static extern bool SetupDiGetDeviceRegistryProperty(IntPtr set,ref Info info,uint property,out uint type,byte[] buffer,uint length,out uint required);
    [DllImport("setupapi.dll",CharSet=CharSet.Unicode,SetLastError=true)]private static extern bool SetupDiGetDeviceInstanceId(IntPtr set,ref Info info,StringBuilder id,uint length,out uint required);
    [DllImport("setupapi.dll")]private static extern bool SetupDiDestroyDeviceInfoList(IntPtr set);
    [DllImport("cfgmgr32.dll")]private static extern uint CM_Get_DevNode_Status(out uint status,out uint problem,uint instance,uint flags);
    private static readonly HashSet<string> failures=new HashSet<string>();
    private static void Failure(string source,Exception ex){lock(failures)if(failures.Add(source+ex.GetType().Name))AuditTestLog.Write("puertos-deteccion",source+" no disponible; no se asigna aprobado",ex);}
    private static string Property(IntPtr set,ref Info info,uint code){uint type,required;byte[] buffer=new byte[16384];if(!SetupDiGetDeviceRegistryProperty(set,ref info,code,out type,buffer,(uint)buffer.Length,out required))return "";return Encoding.Unicode.GetString(buffer,0,(int)Math.Min(required,(uint)buffer.Length)).Split('\0')[0];}
    public static List<PortConnection> Read(){
        List<PortConnection> result=new List<PortConnection>();HashSet<string> seen=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        try{IntPtr set=SetupDiGetClassDevs(IntPtr.Zero,"USB",IntPtr.Zero,6);if(set==new IntPtr(-1))throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());try{
            for(uint i=0;;i++){Info info=new Info();info.Size=(uint)Marshal.SizeOf(typeof(Info));if(!SetupDiEnumDeviceInfo(set,i,ref info)){int error=Marshal.GetLastWin32Error();if(error!=259)throw new System.ComponentModel.Win32Exception(error);break;}
                uint status,problem;if(CM_Get_DevNode_Status(out status,out problem,info.DevInst,0)!=0 || problem!=0 || (status&8)==0)continue;
                string service=Property(set,ref info,4);if(service.IndexOf("HUB",StringComparison.OrdinalIgnoreCase)>=0)continue;
                StringBuilder id=new StringBuilder(1024);uint required;if(!SetupDiGetDeviceInstanceId(set,ref info,id,1024,out required))continue;
                // Ignore composite child interfaces: one USB insertion is one location, not several passes.
                if(id.ToString().IndexOf("&MI_",StringComparison.OrdinalIgnoreCase)>=0)continue;
                string location=Property(set,ref info,35);string key="USB:"+(location.Length>0?location:id.ToString());if(!seen.Add(key))continue;
                string name=Property(set,ref info,12);if(name.Length==0)name=Property(set,ref info,0);
                result.Add(new PortConnection(key,"USB",name,"USB presente y controlador iniciado · "+name,false));
            }
        }finally{SetupDiDestroyDeviceInfoList(set);}}catch(Exception ex){Failure("USB/SetupAPI",ex);}
        try{foreach(AuditVideoNative.VideoTarget target in AuditVideoNative.Read()){
            if(!target.active)continue;string kind=target.technology==0?"VGA":target.technology==4?"DVI":target.technology==5?"HDMI":target.technology==10?"DP":null;if(kind==null)continue;
            string key="VIDEO:"+target.adapter+":"+target.target+":"+target.connector;if(!seen.Add(key))continue;
            result.Add(new PortConnection(key,kind,"Pantalla externa · "+kind,"Ruta de vídeo activa · confirmar imagen en pantalla externa",target.name_valid && target.adapter_native));
        }}catch(Exception ex){Failure("Vídeo/CCD",ex);}
        try{using(ManagementObjectSearcher query=new ManagementObjectSearcher(new ManagementScope("root\\StandardCimv2"),new ObjectQuery("SELECT Name,InterfaceGuid,PnPDeviceID,MediaConnectState FROM MSFT_NetAdapter WHERE HardwareInterface=True AND Virtual=False AND InterfaceType=6 AND MediaConnectState=1"),new EnumerationOptions{Timeout=TimeSpan.FromSeconds(4),ReturnImmediately=false}))using(ManagementObjectCollection rows=query.Get())foreach(ManagementObject row in rows)using(row){string pnp=Convert.ToString(row["PnPDeviceID"]);if(!pnp.StartsWith("PCI\\",StringComparison.OrdinalIgnoreCase)&&!pnp.StartsWith("ACPI\\",StringComparison.OrdinalIgnoreCase))continue;string key="LAN:"+Convert.ToString(row["InterfaceGuid"]);if(!seen.Add(key))continue;result.Add(new PortConnection(key,"LAN",Convert.ToString(row["Name"]),"Enlace Ethernet activo (no equivale a acceso a Internet)",true));}}
        catch(Exception ex){Failure("Ethernet/enlace",ex);}
        return result;
    }
}
public sealed class PortsTestForm:AuditTestForm {
    private readonly PortAuditState state;private readonly ListView ports=new ListView{Dock=DockStyle.Fill,View=View.Details,FullRowSelect=true,MultiSelect=false,HideSelection=false};
    private readonly ListView connections=new ListView{Dock=DockStyle.Fill,View=View.Details,FullRowSelect=true,MultiSelect=false,HideSelection=false};
    private readonly Label info=new Label{Dock=DockStyle.Top,Height=88,Padding=new Padding(8)};
    private readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();private volatile bool reading,closing;private List<PortConnection> latest=new List<PortConnection>();private string signature="";
    public PortsTestForm(PortAuditState model,Action<bool> evaluated=null):base("Probar puertos · inserta dispositivos y comprueba cada conector"){
        state=model;Size=new Size(1100,800);MinimumSize=new Size(650,520);
        TableLayoutPanel body=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=4,Padding=new Padding(8)};body.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));body.RowStyles.Add(new RowStyle(SizeType.Percent,55));body.RowStyles.Add(new RowStyle(SizeType.Absolute,30));body.RowStyles.Add(new RowStyle(SizeType.Percent,45));body.RowStyles.Add(new RowStyle(SizeType.Absolute,108));
        ports.Columns.Add("Puerto inventariado",170);ports.Columns.Add("Estado",150);ports.Columns.Add("Evidencia",500);
        connections.Columns.Add("Conexión detectada actualmente",320);connections.Columns.Add("Tipo",80);connections.Columns.Add("Ubicación Windows",350);
        body.Controls.Add(ports,0,0);body.Controls.Add(new Label{Text="CONEXIONES EN USO · selecciona una conexión y su puerto para asociarlos",Dock=DockStyle.Fill},0,1);body.Controls.Add(connections,0,2);
        FlowLayoutPanel buttons=new FlowLayoutPanel{Dock=DockStyle.Fill,AutoScroll=true,WrapContents=true};buttons.Controls.Add(ActionButton("Asociar conexión al puerto",Assign));buttons.Controls.Add(ActionButton("Confirmar prueba física manual",Manual));buttons.Controls.Add(ActionButton("Dejar puerto pendiente",Reset));body.Controls.Add(buttons,0,3);
        Controls.Add(body);Controls.Add(info);ports.BackColor=connections.BackColor=Color.FromArgb(16,26,40);ports.ForeColor=connections.ForeColor=Color.WhiteSmoke;
        state.Changed+=StateChanged;timer.Interval=1800;timer.Tick+=delegate{Poll();};Shown+=delegate{Render();state.Publish();Poll();timer.Start();};
        FormClosed+=delegate{closing=true;timer.Stop();timer.Dispose();state.Changed-=StateChanged;};
        ManualTestVerdict.Attach(this,"puertos",delegate(bool passed){state.Verdict=passed?"OK (manual)":"INCIDENCIA";AuditTestLog.Write("puertos","Valoración global manual="+state.Verdict+"; cobertura="+state.VerifiedCount+"/"+state.Ports.Count);state.Publish();if(evaluated!=null)evaluated(passed);else ManualTestVerdict.Code=passed?20:21;});
    }
    private void StateChanged(){if(!closing)Render();}
    private void Render(){string selected=ports.SelectedItems.Count>0?Convert.ToString(ports.SelectedItems[0].Tag):null;ports.BeginUpdate();ports.Items.Clear();foreach(AuditPort p in state.Ports){ListViewItem item=new ListViewItem(p.Label){Tag=p.Label,ForeColor=p.Verified?Color.LightGreen:Color.WhiteSmoke};item.SubItems.Add(p.Verified?"✓ Comprobado":"Esperando prueba");item.SubItems.Add(p.Evidence??"Inserta un dispositivo/cable");ports.Items.Add(item);item.Selected=p.Label==selected;}ports.EndUpdate();info.Text=state.VerifiedCount+" / "+state.Ports.Count+" puertos comprobados"+(state.Complete?" · ✓ TODOS CON CONEXIÓN COMPROBADA":"")+"\r\nVerde = conexión/prueba registrada. Se conserva al desconectar. USB requiere identificar su toma física; los dispositivos internos también aparecen.\r\nHDMI/VGA/DP: confirma imagen. LAN: prueba comunicación. Jack/lector/otros: realiza la prueba física y confírmala manualmente.";}
    private string Selected(){return ports.SelectedItems.Count>0?Convert.ToString(ports.SelectedItems[0].Tag):null;}
    private void Assign(){string label=Selected();if(label==null||connections.SelectedItems.Count==0){MessageBox.Show(this,"Selecciona un puerto y una conexión actualmente detectada.");return;}PortConnection selected=(PortConnection)connections.SelectedItems[0].Tag;if(!state.Assign(label,selected,true))MessageBox.Show(this,"Tipo incompatible o conexión ya asignada a otro puerto. Si Windows no publica otra ubicación al cambiar de toma, usa Confirmar prueba física manual después de probarla.");}
    private void Manual(){string label=Selected();if(label==null)return;if(MessageBox.Show(this,"¿Has probado físicamente "+label+" y confirmado que funciona? Esta valoración es manual.","Confirmación del técnico",MessageBoxButtons.YesNo)==DialogResult.Yes)state.Assign(label,null,true);}
    private void Reset(){string label=Selected();if(label!=null)state.Reset(label);}
    private void Poll(){if(reading||closing)return;reading=true;Thread thread=new Thread(delegate(){try{List<PortConnection> observed=NativePortConnections.Read();if(!closing && IsHandleCreated)BeginInvoke((Action)delegate{if(closing)return;latest=observed;state.Observe(latest);StringBuilder key=new StringBuilder();foreach(PortConnection c in latest)key.Append(c.Key).Append('|');if(signature!=key.ToString()){signature=key.ToString();connections.Items.Clear();foreach(PortConnection c in latest){ListViewItem item=new ListViewItem(c.Name){Tag=c,ForeColor=Color.LightGreen};item.SubItems.Add(c.Kind);item.SubItems.Add(c.Key);connections.Items.Add(item);}AuditTestLog.Write("puertos-cambio","Conexiones actuales="+latest.Count+"; verificadas="+state.VerifiedCount+"/"+state.Ports.Count);}});}catch(Exception ex){if(!closing)AuditTestLog.Write("puertos","Error de supervisión",ex);}finally{reading=false;}});thread.IsBackground=true;thread.Start();}
}
