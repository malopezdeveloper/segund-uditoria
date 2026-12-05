// Native manual tests. Compiled on demand by Windows PowerShell; no external DLLs.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Management;
using System.Media;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

public static class AuditTestLog {
    public static string PathName, Session;
    public static void Write(string stage,string message,Exception error=null) {
        if(String.IsNullOrEmpty(PathName)) return;
        string line=DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff")+" session="+Session+" stage="+stage+" | "+message;
        if(error!=null) line+=" | "+error.GetType().Name+" | "+error.Message+" | HRESULT=0x"+error.HResult.ToString("X8");
        line=Regex.Replace(line,@"(?i)\b[A-Z0-9]{5}(-[A-Z0-9]{5}){4}\b","[CLAVE OCULTA]");
        bool held=false;
        using(Mutex mutex=new Mutex(false,"SegundaAuditoriaDiagnosticLog")) {
            try {
                try { held=mutex.WaitOne(2000); } catch(AbandonedMutexException) {held=true;}
                if(!held) return;
                using(FileStream file=new FileStream(PathName,FileMode.Append,FileAccess.Write,FileShare.ReadWrite))
                using(StreamWriter writer=new StreamWriter(file,new UTF8Encoding(false))) writer.WriteLine(line);
            } catch {} finally {if(held) mutex.ReleaseMutex();}
        }
    }
}
public static class ChannelAudio {
    public static byte[] CreateWave(byte[] mono,bool right) {
        if(mono==null || mono.Length==0 || mono.Length%2!=0) throw new ArgumentException("PCM mono de 16 bits no válido.");
        using(MemoryStream stream=new MemoryStream()) using(BinaryWriter writer=new BinaryWriter(stream)) {
            writer.Write(Encoding.ASCII.GetBytes("RIFF"));writer.Write(36+mono.Length*2);
            writer.Write(Encoding.ASCII.GetBytes("WAVEfmt "));writer.Write(16);writer.Write((short)1);writer.Write((short)2);
            writer.Write(22050);writer.Write(88200);writer.Write((short)4);writer.Write((short)16);
            writer.Write(Encoding.ASCII.GetBytes("data"));writer.Write(mono.Length*2);
            for(int i=0;i<mono.Length;i+=2) {short sample=BitConverter.ToInt16(mono,i);writer.Write(right?(short)0:sample);writer.Write(right?sample:(short)0);}
            return stream.ToArray();
        }
    }
}
public class AuditTestForm:Form {
    public AuditTestForm(string title) {
        Text=title;BackColor=Color.FromArgb(16,26,40);ForeColor=Color.WhiteSmoke;
        Font=new Font("Segoe UI",12);Size=new Size(780,520);MinimumSize=new Size(420,300);
        StartPosition=FormStartPosition.CenterScreen;
    }
    protected Button ActionButton(string text,Action action) {
        Button button=new Button();button.Text=text;button.AutoSize=true;button.Height=38;
        button.FlatStyle=FlatStyle.Flat;button.Margin=new Padding(8);button.BackColor=Color.FromArgb(32,55,72);
        button.Click+=delegate {try{action();}catch(Exception ex){AuditTestLog.Write(Text,text,ex);MessageBox.Show(this,ex.Message,Text);}};
        return button;
    }
    protected void OpenSettings(string uri) {Process.Start(new ProcessStartInfo(uri){UseShellExecute=true});}
}
public class PixelTestForm:Form {
    protected override bool IsInputKey(Keys keyData){return true;}
    private static readonly Color[] Colors={Color.Black,Color.White,Color.Red,Color.Lime,Color.Blue};
    private int index;private Color from=Color.Black,to=Color.Black;private readonly Stopwatch watch=new Stopwatch();
    private readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();
    private readonly HashSet<Keys> held=new HashSet<Keys>();private bool cursorHidden;
    public PixelTestForm() {
        Text="Prueba de pantalla · Cualquier tecla: color · Esc: volver";
        FormBorderStyle=FormBorderStyle.None;StartPosition=FormStartPosition.Manual;Bounds=Screen.FromPoint(Cursor.Position).Bounds;TopMost=true;
        BackColor=Color.Black;DoubleBuffered=true;KeyPreview=true;
        timer.Interval=16;timer.Tick+=delegate {double t=Math.Min(1,watch.Elapsed.TotalMilliseconds/500.0);
            BackColor=Color.FromArgb((int)(from.R+(to.R-from.R)*t),(int)(from.G+(to.G-from.G)*t),(int)(from.B+(to.B-from.B)*t));
            if(t>=1)timer.Stop();};
        KeyDown+=delegate(object sender,KeyEventArgs e){e.Handled=true;
            if(e.KeyCode==Keys.Escape){Close();return;}if(!held.Add(e.KeyCode))return;
            index=(index+1)%Colors.Length;from=BackColor;to=Colors[index];watch.Restart();timer.Start();};
        KeyPress+=delegate(object sender,KeyPressEventArgs e){e.Handled=true;};
        KeyUp+=delegate(object sender,KeyEventArgs e){held.Remove(e.KeyCode);};
        Deactivate+=delegate{held.Clear();if(cursorHidden){Cursor.Show();cursorHidden=false;}};
        Activated+=delegate{if(!cursorHidden){Cursor.Hide();cursorHidden=true;}};
        Shown+=delegate{if(!cursorHidden){Cursor.Hide();cursorHidden=true;}Activate();AuditTestLog.Write("pantalla","Prueba visual iniciada; no confirma ausencia de píxeles defectuosos.");};
        FormClosed+=delegate{timer.Dispose();if(cursorHidden)Cursor.Show();AuditTestLog.Write("pantalla","Prueba visual cerrada por el técnico.");};
    }
}
public class AudioTestForm:AuditTestForm {
    private readonly byte[] right,left;private readonly Label status=new Label();private volatile bool running,closing;
    private readonly object gate=new object();private SoundPlayer player;
    public AudioTestForm(byte[] r,byte[] l):base("Prueba de audio estéreo") {
        right=r;left=l;Size=new Size(630,290);
        Label info=new Label{Dock=DockStyle.Top,Height=95,Padding=new Padding(12),Text="Se utiliza la salida predeterminada de Windows.\nEscucha ambos lados. Desactiva Audio mono en Accesibilidad si está habilitado.\nEsta prueba requiere confirmación del técnico."};
        status.Dock=DockStyle.Fill;status.Padding=new Padding(12);
        FlowLayoutPanel buttons=new FlowLayoutPanel{Dock=DockStyle.Bottom,Height=60};
        buttons.Controls.Add(ActionButton("Repetir",Play));buttons.Controls.Add(ActionButton("Salida de audio",delegate{OpenSettings("ms-settings:sound");}));
        Controls.Add(status);Controls.Add(info);Controls.Add(buttons);Shown+=delegate{Play();};
        FormClosing+=delegate{lock(gate){closing=true;if(player!=null)player.Stop();}};
    }
    private void SetStatus(string text) {if(!IsDisposed && IsHandleCreated)try{BeginInvoke((Action)delegate{status.Text=text;});}catch(InvalidOperationException){}}
    private void Play() {
        if(running)return;running=true;
        Thread thread=new Thread(delegate(){try {
            byte[][] waves={right,left};string[] labels={"Canal derecho","Canal izquierdo"};
            for(int i=0;i<2;i++) {
                lock(gate){if(closing)return;}
                SetStatus(labels[i]);
                using(MemoryStream stream=new MemoryStream(waves[i])) using(SoundPlayer sound=new SoundPlayer(stream)) {
                    lock(gate){if(closing)return;player=sound;}
                    sound.PlaySync();lock(gate){player=null;}
                }
                Thread.Sleep(400);
            }
            SetStatus("Reproducción finalizada · Confirma que has oído cada canal en su lado.");
            AuditTestLog.Write("audio","Reproducción estéreo finalizada; pendiente de valoración humana.");
        }catch(Exception ex){SetStatus("Error de reproducción. Consulta el log.");AuditTestLog.Write("audio","Fallo de reproducción",ex);}
        finally{running=false;}});thread.IsBackground=true;thread.Start();
    }
}
public class KeyboardTestForm:AuditTestForm {
    [DllImport("user32.dll")] private static extern short GetAsyncKeyState(int key);
    [DllImport("user32.dll")] private static extern uint MapVirtualKey(uint code,uint type);
    private readonly Dictionary<int,Label> caps=new Dictionary<int,Label>();
    private readonly HashSet<int> tested=new HashSet<int>();
    private readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();
    public KeyboardTestForm():base("Prueba de teclado · Cerrar con el botón X") {
        Size=new Size(1060,620);MinimumSize=new Size(700,480);
        TableLayoutPanel keyboard=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=1,RowCount=7};
        int[][] rows={new int[]{27,112,113,114,115,116,117,118,119,120,121,122,123,44,145,19},
            new int[]{220,49,50,51,52,53,54,55,56,57,48,219,221,8},new int[]{9,81,87,69,82,84,89,85,73,79,80,186,187,13},
            new int[]{20,65,83,68,70,71,72,74,75,76,192,222,191},new int[]{160,226,90,88,67,86,66,78,77,188,190,189,161,38},
            new int[]{162,91,164,32,165,92,93,163,37,40,39},new int[]{45,46,36,35,33,34,144,111,106,109,103,104,105,107,100,101,102,97,98,99,96,110}};
        for(int i=0;i<7;i++)keyboard.RowStyles.Add(new RowStyle(SizeType.Percent,100f/7));
        foreach(int[] row in rows){FlowLayoutPanel line=new FlowLayoutPanel{Dock=DockStyle.Fill,WrapContents=false,Margin=new Padding(1),AutoScroll=true};
            foreach(int key in row){Label cap=new Label{Text=KeyName(key),Width=key==32?210:48,Height=43,Margin=new Padding(2),TextAlign=ContentAlignment.MiddleCenter,BackColor=Color.FromArgb(40,58,77),BorderStyle=BorderStyle.FixedSingle,Font=new Font("Segoe UI",10,FontStyle.Bold)};caps[key]=cap;line.Controls.Add(cap);}keyboard.Controls.Add(line);}
        TextBox input=new TextBox{Dock=DockStyle.Bottom,Height=90,Multiline=true,AcceptsTab=true,AcceptsReturn=true,Font=new Font("Segoe UI",16)};
        Label note=new Label{Dock=DockStyle.Top,Height=55,Text="Amarillo: pulsada · Verde: probada · Escribe en el cuadro inferior.\nSólo se observan teclas con esta ventana activa. El texto escrito no se guarda."};
        Controls.Add(keyboard);Controls.Add(input);Controls.Add(note);
        timer.Interval=25;timer.Tick+=delegate {foreach(KeyValuePair<int,Label> cap in caps){bool down=ContainsFocus && (GetAsyncKeyState(cap.Key)&0x8000)!=0;if(down)tested.Add(cap.Key);cap.Value.BackColor=down?Color.Goldenrod:(tested.Contains(cap.Key)?Color.SeaGreen:Color.FromArgb(40,58,77));}};
        Shown+=delegate{input.Focus();timer.Start();};FormClosed+=delegate{timer.Dispose();AuditTestLog.Write("teclado","Prueba cerrada; teclas observadas="+tested.Count+"; sin guardar texto.");};
    }
    private static string KeyName(int key) {
        Dictionary<int,string> names=new Dictionary<int,string>{{27,"Esc"},{8,"←"},{9,"Tab"},{13,"Intro"},{20,"Bloq"},{32,"Espacio"},{160,"Mayús"},{161,"Mayús"},{162,"Ctrl"},{163,"Ctrl"},{164,"Alt"},{165,"AltGr"},{91,"Win"},{92,"Win"},{93,"Menú"},{37,"←"},{38,"↑"},{39,"→"},{40,"↓"},{44,"Imp"},{45,"Ins"},{46,"Supr"},{36,"Inicio"},{35,"Fin"},{33,"RePág"},{34,"AvPág"},{144,"Num"},{145,"Despl"},{19,"Pausa"}};
        if(names.ContainsKey(key))return names[key];if(key>=112 && key<=123)return "F"+(key-111);
        if(key>=96 && key<=105)return "N"+(key-96);if(key==106)return "N*";if(key==107)return "N+";if(key==109)return "N−";if(key==110)return "N.";if(key==111)return "N/";
        uint c=MapVirtualKey((uint)key,2)&0xffff;return c>0?((char)c).ToString():((Keys)key).ToString();
    }
}
// The vtable declarations below include only the leading methods used here.
[ComImport,Guid("29840822-5B84-11D0-BD3B-00A0C911CE86"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICameraEnum {[PreserveSig]int CreateClassEnumerator(ref Guid category,out IEnumMoniker enumerator,int flags);}
[ComImport,Guid("55272A00-42CB-11CE-8135-00AA004BB851"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICameraBag {[PreserveSig]int Read([MarshalAs(UnmanagedType.LPWStr)]string name,[MarshalAs(UnmanagedType.Struct)]out object value,IntPtr error);[PreserveSig]int Write([MarshalAs(UnmanagedType.LPWStr)]string name,ref object value);}
[ComImport,Guid("56A86895-0AD4-11CE-B03A-0020AF0BA770"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]public interface ICameraFilter {}
[ComImport,Guid("56A868A9-0AD4-11CE-B03A-0020AF0BA770"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICameraGraph {[PreserveSig]int AddFilter(ICameraFilter filter,[MarshalAs(UnmanagedType.LPWStr)]string name);}
[ComImport,Guid("93E5A4E0-2D50-11D2-ABFA-00A0C9C6E38D"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICameraBuilder {
    [PreserveSig]int SetFiltergraph(ICameraGraph graph);[PreserveSig]int GetFiltergraph(out ICameraGraph graph);
    [PreserveSig]int SetOutputFileName(IntPtr type,IntPtr file,IntPtr filter,IntPtr sink);
    [PreserveSig]int FindInterface(IntPtr category,IntPtr type,IntPtr filter,IntPtr iid,IntPtr result);
    [PreserveSig]int RenderStream(ref Guid category,ref Guid type,[MarshalAs(UnmanagedType.IUnknown)]object source,ICameraFilter compressor,ICameraFilter renderer);
}
[ComImport,Guid("56A868B1-0AD4-11CE-B03A-0020AF0BA770"),InterfaceType(ComInterfaceType.InterfaceIsDual)]
public interface ICameraControl {[PreserveSig]int Run();[PreserveSig]int Pause();[PreserveSig]int Stop();}
[ComImport,Guid("56A868B4-0AD4-11CE-B03A-0020AF0BA770"),InterfaceType(ComInterfaceType.InterfaceIsDual)]
public interface ICameraWindow {
    [PreserveSig]int put_Caption([MarshalAs(UnmanagedType.BStr)]string v);[PreserveSig]int get_Caption([MarshalAs(UnmanagedType.BStr)]out string v);
    [PreserveSig]int put_WindowStyle(int v);[PreserveSig]int get_WindowStyle(out int v);
    [PreserveSig]int put_WindowStyleEx(int v);[PreserveSig]int get_WindowStyleEx(out int v);
    [PreserveSig]int put_AutoShow(int v);[PreserveSig]int get_AutoShow(out int v);
    [PreserveSig]int put_WindowState(int v);[PreserveSig]int get_WindowState(out int v);
    [PreserveSig]int put_BackgroundPalette(int v);[PreserveSig]int get_BackgroundPalette(out int v);
    [PreserveSig]int put_Visible(int v);[PreserveSig]int get_Visible(out int v);
    [PreserveSig]int put_Left(int v);[PreserveSig]int get_Left(out int v);
    [PreserveSig]int put_Width(int v);[PreserveSig]int get_Width(out int v);
    [PreserveSig]int put_Top(int v);[PreserveSig]int get_Top(out int v);
    [PreserveSig]int put_Height(int v);[PreserveSig]int get_Height(out int v);
    [PreserveSig]int put_Owner(IntPtr v);[PreserveSig]int get_Owner(out IntPtr v);
}
public class WebcamTestForm:AuditTestForm {
    private class Camera {public string Name;public IMoniker Moniker;public override string ToString(){return Name;}}
    private readonly ComboBox selector=new ComboBox{Dock=DockStyle.Top,DropDownStyle=ComboBoxStyle.DropDownList};
    private readonly Panel preview=new Panel{Dock=DockStyle.Fill,BackColor=Color.Black};
    private readonly Label status=new Label{Dock=DockStyle.Bottom,Height=60};
    private object graphObject,builderObject,sourceObject;private ICameraControl control;private ICameraWindow video;
    private readonly List<Camera> cameras=new List<Camera>();
    public WebcamTestForm():base("Prueba de webcam · Vista en directo") {
        Size=new Size(720,520);Controls.Add(preview);Controls.Add(selector);Controls.Add(status);
        FlowLayoutPanel buttons=new FlowLayoutPanel{Dock=DockStyle.Bottom,Height=55};
        buttons.Controls.Add(ActionButton("Permisos de cámara",delegate{OpenSettings("ms-settings:privacy-webcam");}));Controls.Add(buttons);
        selector.SelectedIndexChanged+=delegate{StartCamera();};preview.Resize+=delegate{SizeVideo();};
        Shown+=delegate{try{Enumerate();if(cameras.Count==0){status.Text="No se detecta una cámara compatible. Revisa controlador y permisos.";AuditTestLog.Write("webcam","No hay cámaras DirectShow disponibles.");}else selector.SelectedIndex=0;}
            catch(Exception ex){Fail(ex);}};
        FormClosed+=delegate{StopCamera();foreach(Camera camera in cameras)Release(camera.Moniker);AuditTestLog.Write("webcam","Vista previa cerrada; recursos liberados. No se graban imágenes.");};
    }
    private static void Check(int hr){if(hr<0)Marshal.ThrowExceptionForHR(hr);}
    private static void Release(object value){if(value!=null && Marshal.IsComObject(value))Marshal.ReleaseComObject(value);}
    private void Enumerate() {
        object dev=Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("62BE5D10-60EB-11D0-BD3B-00A0C911CE86")));
        IEnumMoniker enumerator=null;
        try {Guid category=new Guid("860BB310-5D01-11D0-BD3B-00A0C911CE86");int hr=((ICameraEnum)dev).CreateClassEnumerator(ref category,out enumerator,0);Check(hr);if(hr!=0||enumerator==null)return;
            IMoniker[] items=new IMoniker[1];while(enumerator.Next(1,items,IntPtr.Zero)==0) {
                object bag=null;bool retained=false;
                try{Guid iid=typeof(ICameraBag).GUID;items[0].BindToStorage(null,null,ref iid,out bag);object name;Check(((ICameraBag)bag).Read("FriendlyName",out name,IntPtr.Zero));
                    Camera camera=new Camera{Name=Convert.ToString(name),Moniker=items[0]};cameras.Add(camera);selector.Items.Add(camera);retained=true;}
                finally{Release(bag);if(!retained)Release(items[0]);}
            }
        }finally{Release(enumerator);Release(dev);}
    }
    private void StartCamera() {
        StopCamera();Camera camera=selector.SelectedItem as Camera;if(camera==null)return;
        try{graphObject=Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("E436EBB3-524F-11CE-9F53-0020AF0BA770")));
            builderObject=Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BF87B6E1-8C27-11D0-B3F0-00AA003761C5")));
            Guid iid=typeof(ICameraFilter).GUID;camera.Moniker.BindToObject(null,null,ref iid,out sourceObject);
            ICameraGraph graph=(ICameraGraph)graphObject;ICameraBuilder builder=(ICameraBuilder)builderObject;
            Check(builder.SetFiltergraph(graph));Check(graph.AddFilter((ICameraFilter)sourceObject,"Webcam"));
            Guid pin=new Guid("FB6C4282-0353-11D1-905F-0000C0CC16BA"),type=new Guid("73646976-0000-0010-8000-00AA00389B71");
            Check(builder.RenderStream(ref pin,ref type,sourceObject,null,null));
            video=(ICameraWindow)graphObject;control=(ICameraControl)graphObject;
            Check(video.put_Owner(preview.Handle));Check(video.put_WindowStyle(0x44000000));SizeVideo();Check(video.put_Visible(-1));Check(control.Run());
            status.Text=camera.Name+" · Vista en directo · Cierra para liberar la cámara";AuditTestLog.Write("webcam","Vista iniciada: "+camera.Name+"; requiere revisión visual.");
        }catch(Exception ex){StopCamera();Fail(ex);}
    }
    private void SizeVideo(){if(video!=null)try{Check(video.put_Left(0));Check(video.put_Top(0));Check(video.put_Width(Math.Max(1,preview.Width)));Check(video.put_Height(Math.Max(1,preview.Height)));}catch(Exception ex){AuditTestLog.Write("webcam","No se pudo ajustar vista",ex);}}
    private void Fail(Exception ex){status.Text="No se puede abrir la cámara. Revisa permisos, controlador u otra aplicación. Consulta el log.";AuditTestLog.Write("webcam","Error de vista previa",ex);}
    private void StopCamera(){try{if(control!=null)control.Stop();}catch(Exception ex){AuditTestLog.Write("webcam","Error al detener",ex);}
        try{if(video!=null){video.put_Visible(0);video.put_Owner(IntPtr.Zero);}}catch(Exception ex){AuditTestLog.Write("webcam","Error al liberar ventana",ex);}
        control=null;video=null;Release(builderObject);Release(sourceObject);Release(graphObject);builderObject=null;sourceObject=null;graphObject=null;}
}
public class WirelessTestForm:AuditTestForm {
    private readonly bool wifi;private readonly TextBox output=new TextBox{Dock=DockStyle.Fill,Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Both,WordWrap=false};
    private volatile bool busy,closing;private Process active;
    public WirelessTestForm(bool isWifi):base(isWifi?"Comprobar Wi-Fi":"Comprobar Bluetooth") {
        wifi=isWifi;Size=new Size(840,600);output.BackColor=Color.FromArgb(16,26,40);output.ForeColor=Color.WhiteSmoke;output.Font=new Font("Consolas",11);
        FlowLayoutPanel buttons=new FlowLayoutPanel{Dock=DockStyle.Bottom,Height=65};buttons.Controls.Add(ActionButton("Actualizar",RefreshStatus));
        buttons.Controls.Add(ActionButton(wifi?"Conectar a una red":"Buscar / emparejar",delegate{OpenSettings(wifi?"ms-settings:network-wifi":"ms-settings:bluetooth");AuditTestLog.Write(wifi?"wifi":"bluetooth","Abierto panel nativo de Windows; confirmar conexión manualmente.");}));
        Controls.Add(output);Controls.Add(buttons);Shown+=delegate{RefreshStatus();};
        FormClosing+=delegate{closing=true;if(active!=null)try{if(!active.HasExited)active.Kill();}catch{}};
    }
    private string Netsh(string arguments) {
        using(Process process=new Process()) {
            process.StartInfo=new ProcessStartInfo(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),"netsh.exe"),arguments){UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.GetEncoding(System.Globalization.CultureInfo.CurrentCulture.TextInfo.OEMCodePage)};
            if(closing)throw new OperationCanceledException("Ventana cerrada.");active=process;process.Start();if(closing){process.Kill();throw new OperationCanceledException("Ventana cerrada.");}string text=null,err=null;
            Thread reader=new Thread(delegate(){try{text=process.StandardOutput.ReadToEnd();err=process.StandardError.ReadToEnd();}catch(Exception ex){AuditTestLog.Write("wifi","Lectura netsh interrumpida",ex);}});reader.IsBackground=true;reader.Start();
            if(!process.WaitForExit(12000)){process.Kill();throw new TimeoutException("netsh no respondió en 12 segundos.");}
            reader.Join(1500);if(process.ExitCode!=0)throw new InvalidOperationException("netsh "+arguments+" devolvió código "+process.ExitCode+". Revisa permisos y configuración de Windows.");
            active=null;return text;
        }
    }
    private void RefreshStatus() {
        if(busy)return;busy=true;output.Text="Consultando adaptadores…";
        Thread thread=new Thread(delegate(){string text;
            try{if(wifi){text=Netsh("wlan show interfaces")+Environment.NewLine+Netsh("wlan show networks mode=bssid")+"\r\nLa búsqueda puede requerir ubicación/permisos de Windows. Usa Conectar a una red.";}
                else{StringBuilder buffer=new StringBuilder("Adaptadores y dispositivos Bluetooth publicados por Windows:\r\n");int n=0;
                    using(ManagementObjectSearcher search=new ManagementObjectSearcher(new ManagementScope("root\\cimv2"),new ObjectQuery("SELECT Name, Status, ConfigManagerErrorCode FROM Win32_PnPEntity WHERE PNPClass='Bluetooth'"),new EnumerationOptions{Timeout=TimeSpan.FromSeconds(10),ReturnImmediately=false}))
                    using(ManagementObjectCollection devices=search.Get()){foreach(ManagementObject item in devices){using(item){n++;buffer.AppendLine(Convert.ToString(item["Name"])+" | Estado: "+item["Status"]+" | Código: "+item["ConfigManagerErrorCode"]);}}}
                    if(n==0){buffer.AppendLine("No detectado: revisa radio, controlador o BIOS.");AuditTestLog.Write("bluetooth","No se han publicado dispositivos Bluetooth.");}
                    buffer.AppendLine("\r\nBuscar / emparejar abre el panel de Windows. Un adaptador detectado no confirma transmisión.");text=buffer.ToString();}
                AuditTestLog.Write(wifi?"wifi":"bluetooth","Consulta completada; confirmar conexión con el panel de Windows. No se guardan SSID ni dispositivos cercanos.");
            }catch(Exception ex){text="No se pudo consultar. Revisa controlador/permisos y utiliza el panel de Windows.\r\n"+ex.Message;AuditTestLog.Write(wifi?"wifi":"bluetooth","Error de consulta",ex);}
            if(!closing && IsHandleCreated)try{BeginInvoke((Action)delegate{output.Text=text;busy=false;});}catch(InvalidOperationException){}
        });thread.IsBackground=true;thread.Start();
    }
}
public static class AuditHardwareTests {
    [STAThread] public static void Run(string mode,byte[] right,byte[] left) {
        Application.EnableVisualStyles();Form form;
        switch(mode){case "pantalla":form=new PixelTestForm();break;case "audio":form=new AudioTestForm(right,left);break;case "teclado":form=new KeyboardTestForm();break;case "webcam":form=new WebcamTestForm();break;case "wifi":form=new WirelessTestForm(true);break;case "bluetooth":form=new WirelessTestForm(false);break;default:throw new ArgumentException("Prueba desconocida.");}
        Application.ThreadException+=delegate(object sender,ThreadExceptionEventArgs e){AuditTestLog.Write(mode,"Error en ventana de prueba",e.Exception);MessageBox.Show(form,"Se ha producido un error. Consulta el log del equipo.","Prueba de hardware");};
        using(form){Application.Run(form);}
    }
}
