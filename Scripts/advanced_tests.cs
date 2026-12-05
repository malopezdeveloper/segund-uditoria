// Advanced audit tools. Read-only diagnostics except explicitly created temporary test files.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Management;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;

public static class AuditCommands {
    public static string Capture(string exe,string arguments,int timeout) {
        using(Process p=new Process()) {
            p.StartInfo=new ProcessStartInfo(exe,arguments){UseShellExecute=false,CreateNoWindow=true,RedirectStandardOutput=true,RedirectStandardError=true};
            if(Path.GetFileName(exe).Equals("powershell.exe",StringComparison.OrdinalIgnoreCase)) {p.StartInfo.StandardOutputEncoding=Encoding.UTF8;p.StartInfo.StandardErrorEncoding=Encoding.UTF8;}
            p.Start();string text="",errors="";
            Thread a=new Thread(delegate(){try{text=p.StandardOutput.ReadToEnd();}catch{}}),b=new Thread(delegate(){try{errors=p.StandardError.ReadToEnd();}catch{}});
            a.IsBackground=true;b.IsBackground=true;a.Start();b.Start();
            if(!p.WaitForExit(timeout)){try{p.Kill();}catch{}throw new TimeoutException("El diagnóstico excedió "+timeout/1000+" segundos.");}
            a.Join(2000);b.Join(2000);
            if(p.ExitCode!=0)throw new InvalidOperationException(Path.GetFileName(exe)+" terminó con código "+p.ExitCode+". "+errors);
            return text+(String.IsNullOrWhiteSpace(errors)?"":"\r\nAvisos: "+errors);
        }
    }
    public static string PowerShell(string script,int timeout) {
        string exe=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),"WindowsPowerShell\\v1.0\\powershell.exe");
        string encoded=Convert.ToBase64String(Encoding.Unicode.GetBytes("[Console]::OutputEncoding=[Text.Encoding]::UTF8;$ProgressPreference='SilentlyContinue';"+script));
        string output=Capture(exe,"-NoProfile -NonInteractive -EncodedCommand "+encoded,timeout);
        foreach(string line in output.Split(new char[]{'\r','\n'},StringSplitOptions.RemoveEmptyEntries))if(line.Contains("N/D:"))AuditTestLog.Write("consulta-PS",line);
        return output;
    }
    public static void Open(string target) {Process.Start(new ProcessStartInfo(target){UseShellExecute=true});}
}
public class MicrophoneTestForm:AuditTestForm {
    [DllImport("winmm.dll",CharSet=CharSet.Unicode)]private static extern uint mciSendString(string command,StringBuilder output,int size,IntPtr callback);
    [DllImport("winmm.dll",CharSet=CharSet.Unicode)]private static extern bool mciGetErrorString(uint code,StringBuilder text,int size);
    private readonly string alias="audit"+Guid.NewGuid().ToString("N");
    private readonly Label status=new Label{Dock=DockStyle.Fill,Padding=new Padding(12)};
    private readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();
    private readonly Stopwatch watch=new Stopwatch();private bool opened,recording,ready;
    public MicrophoneTestForm():base("Micrófono · Grabación temporal") {
        Size=new Size(780,330);
        Label info=new Label{Dock=DockStyle.Top,Height=100,Padding=new Padding(12),Text="Graba hasta 15 segundos y reproduce tu voz con los botones.\r\nSe utiliza la entrada predeterminada de Windows. Cambia la entrada para probar otro micrófono.\r\nNo se guarda el audio en snapshoot ni se incorpora al log."};
        FlowLayoutPanel buttons=new FlowLayoutPanel{Dock=DockStyle.Bottom,Height=90,AutoScroll=true};
        buttons.Controls.Add(ActionButton("● Grabar",Record));buttons.Controls.Add(ActionButton("■ Detener",Stop));buttons.Controls.Add(ActionButton("▶ Reproducir",Play));
        buttons.Controls.Add(ActionButton("Entrada / permisos",delegate{AuditCommands.Open("ms-settings:sound");}));
        buttons.Controls.Add(ActionButton("Privacidad",delegate{AuditCommands.Open("ms-settings:privacy-microphone");}));
        Controls.Add(status);Controls.Add(info);Controls.Add(buttons);status.Text="Listo. Pulsa Grabar y habla.";
        timer.Interval=100;timer.Tick+=delegate{if(recording){status.Text="Grabando… "+Math.Min(15,watch.Elapsed.TotalSeconds).ToString("0.0")+" / 15 s";if(watch.Elapsed.TotalSeconds>=15)Stop();}};
        FormClosing+=delegate{timer.Stop();if(opened){uint code=mciSendString("close "+alias,null,0,IntPtr.Zero);if(code!=0)AuditTestLog.Write("microfono","Error cerrando captura MCI: "+code);opened=false;}recording=false;ready=false;};
        FormClosed+=delegate{timer.Dispose();AuditTestLog.Write("microfono","Captura temporal cerrada sin guardar audio.");};
    }
    private void Send(string command) {uint code=mciSendString(command,null,0,IntPtr.Zero);if(code!=0){StringBuilder text=new StringBuilder(512);mciGetErrorString(code,text,text.Capacity);throw new InvalidOperationException("MCI "+code+": "+text);}}
    private void Record() {
        if(recording)return;
        if(opened){Send("close "+alias);opened=false;}
        ready=false;
        try{Send("open new type waveaudio alias "+alias);opened=true;Send("set "+alias+" time format ms bitspersample 16 channels 1 samplespersec 22050");Send("record "+alias+" from 0 to 15000");recording=true;watch.Restart();timer.Start();AuditTestLog.Write("microfono","Grabación temporal iniciada; máximo 15 s; sin archivo persistente.");}
        catch{if(opened){mciSendString("close "+alias,null,0,IntPtr.Zero);opened=false;}throw;}
    }
    private void Stop() {if(!opened)return;bool wasRecording=recording;try{Send("stop "+alias);if(wasRecording)ready=watch.ElapsedMilliseconds>100;}catch{ready=false;throw;}finally{recording=false;timer.Stop();}status.Text=ready?"Grabación detenida. Pulsa Reproducir y comprueba la voz.":"Sin grabación útil. Pulsa Grabar.";}
    private void Play() {if(recording)Stop();if(!ready){status.Text="Primero graba tu voz.";return;}Send("play "+alias+" from 0");status.Text="Reproduciendo la grabación temporal. Valora claridad, nivel y ruido.";AuditTestLog.Write("microfono","Reproducción solicitada; requiere valoración del técnico.");}
}
public sealed class PointerTestForm:AuditTestForm {
    private readonly Label status=new Label{Dock=DockStyle.Bottom,Height=65};
    private readonly bool touch;private readonly List<Point> trail=new List<Point>();private readonly HashSet<int> contacts=new HashSet<int>();
    private int left,right,middle,wheel;
    [StructLayout(LayoutKind.Sequential)]private struct TouchInput {public int X,Y;public IntPtr Source;public uint Id,Flags,Mask,Time;public UIntPtr Extra;public uint Width,Height;}
    [DllImport("user32.dll",SetLastError=true)]private static extern bool RegisterTouchWindow(IntPtr window,uint flags);
    [DllImport("user32.dll",SetLastError=true)]private static extern bool GetTouchInputInfo(IntPtr handle,uint count,[In,Out] TouchInput[] inputs,int size);
    [DllImport("user32.dll")]private static extern bool CloseTouchInputHandle(IntPtr handle);
    public PointerTestForm(bool touchscreen):base(touchscreen?"Pantalla táctil / lápiz":"Ratón / touchpad") {
        touch=touchscreen;Size=new Size(920,650);DoubleBuffered=true;
        Controls.Add(status);status.Text=touch?"Toca todas las zonas y prueba varios dedos. Prueba también el lápiz si existe. Cierra con X.":"Dibuja moviendo el ratón/touchpad, pulsa los botones y gira la rueda. Cierra con X.";
        MouseMove+=delegate(object sender,MouseEventArgs e){AddPoint(e.Location);};
        MouseDown+=delegate(object sender,MouseEventArgs e){if(e.Button==MouseButtons.Left)left++;if(e.Button==MouseButtons.Right)right++;if(e.Button==MouseButtons.Middle)middle++;UpdateStatus();};
        MouseWheel+=delegate(object sender,MouseEventArgs e){wheel+=e.Delta;UpdateStatus();};
        Shown+=delegate{if(touch && !RegisterTouchWindow(Handle,0))AuditTestLog.Write("tactil","Windows no permitió registrar WM_TOUCH; revisar compatibilidad/controlador.");Focus();};
        FormClosed+=delegate{AuditTestLog.Write(touch?"tactil":"puntero","Observaciones: clics I/D/C="+left+"/"+right+"/"+middle+"; rueda="+wheel+"; IDs táctiles observados="+contacts.Count+". No equivale a PASS.");};
    }
    private void AddPoint(Point p){trail.Add(p);if(trail.Count>5000)trail.RemoveRange(0,1000);Invalidate();}
    private void UpdateStatus(){status.Text="Clic izquierdo: "+left+" | Derecho: "+right+" | Central: "+middle+" | Rueda: "+wheel+(touch?" | IDs táctiles: "+contacts.Count:"");}
    protected override void OnPaint(PaintEventArgs e){base.OnPaint(e);using(Pen grid=new Pen(Color.FromArgb(42,65,84))){for(int x=0;x<Width;x+=60)e.Graphics.DrawLine(grid,x,0,x,Height-65);for(int y=0;y<Height-65;y+=60)e.Graphics.DrawLine(grid,0,y,Width,y);}using(Brush ink=new SolidBrush(Color.Turquoise))foreach(Point p in trail)e.Graphics.FillEllipse(ink,p.X-3,p.Y-3,6,6);}
    protected override void WndProc(ref Message m){if(m.Msg==0x0240){uint n=(uint)((long)m.WParam&0xffff);TouchInput[] inputs=new TouchInput[n];try{if(GetTouchInputInfo(m.LParam,n,inputs,Marshal.SizeOf(typeof(TouchInput))))foreach(TouchInput t in inputs){contacts.Add((int)t.Id);AddPoint(PointToClient(new Point(t.X/100,t.Y/100)));}else AuditTestLog.Write("tactil","No se pudieron leer contactos; Win32="+Marshal.GetLastWin32Error());}finally{CloseTouchInputHandle(m.LParam);}UpdateStatus();m.Result=IntPtr.Zero;return;}base.WndProc(ref m);}
}
public sealed class GpuVisualForm:AuditTestForm {
    private readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer();private double angle;private readonly Stopwatch watch=new Stopwatch();
    public GpuVisualForm():base("Gráficos · Revisión visual") {DoubleBuffered=true;Size=new Size(900,620);timer.Interval=16;timer.Tick+=delegate{angle+=.025;Invalidate();if(watch.Elapsed.TotalSeconds>=60)Close();};Shown+=delegate{watch.Start();timer.Start();};FormClosed+=delegate{timer.Dispose();AuditTestLog.Write("gpu-visual","Patrón animado cerrado. Prueba GDI: no certifica estabilidad 3D ni carga GPU.");};}
    protected override void OnPaint(PaintEventArgs e){base.OnPaint(e);for(int i=0;i<80;i++){float x=(float)(Width*.5+Math.Cos(angle+i*.12)*Width*.4),y=(float)(Height*.5+Math.Sin(angle*1.3+i*.18)*Height*.35);using(Brush b=new SolidBrush(Color.FromArgb(255,(i*17)%256,(i*37)%256,(i*53)%256)))e.Graphics.FillRectangle(b,x,y,32,32);}e.Graphics.DrawString("Observa parpadeos y artefactos · 60 s · Cierra con X\nEste patrón no es una prueba de estrés 3D.",Font,Brushes.White,12,12);}
}
public static class AdvancedChecks {
    public static readonly string[] Names={"SSD / HDD y SMART","Memoria RAM","CPU y refrigeración","GPU y gráficos","Micrófono","Ratón y touchpad","Pantalla táctil y lápiz","Puertos físicos","Batería y cargador","Wi-Fi","Bluetooth","Fn, brillo, tapa y suspensión","Seguridad y gestión","Inspección física"};
    public static bool ValidResult(string state){return state=="OK (manual)"||state=="INCIDENCIA"||state=="NO APLICA";}
    public static string ThermalReadout() {
        StringBuilder text=new StringBuilder("Temperaturas ACPI publicadas por Windows (no necesariamente CPU/GPU):\r\n");int n=0;
        using(ManagementObjectSearcher q=new ManagementObjectSearcher(new ManagementScope("root\\wmi"),new ObjectQuery("SELECT InstanceName,CurrentTemperature FROM MSAcpi_ThermalZoneTemperature"),new EnumerationOptions{Timeout=TimeSpan.FromSeconds(5),ReturnImmediately=false}))
        using(ManagementObjectCollection rows=q.Get())foreach(ManagementObject row in rows)using(row){double value=Convert.ToDouble(row["CurrentTemperature"])/10-273.15;if(value>-50 && value<200){n++;text.AppendLine(Convert.ToString(row["InstanceName"])+": "+value.ToString("0.0")+" °C");}}
        if(n==0)text.AppendLine("No se publican sensores válidos. Temperatura CPU/GPU y velocidad de ventilador: N/D.");return text.ToString();
    }
    public static string MemoryProbe(Func<bool> cancelled) {
        byte[] buffer=new byte[32*1024*1024];byte[] patterns={0,255,170,85};
        foreach(byte pattern in patterns){for(int i=0;i<buffer.Length;i++){if((i&65535)==0 && cancelled())return "Prueba cancelada.";buffer[i]=(byte)(pattern^(i&255));}for(int i=0;i<buffer.Length;i++){if((i&65535)==0 && cancelled())return "Prueba cancelada.";if(buffer[i]!=(byte)(pattern^(i&255)))throw new InvalidOperationException("Error de memoria en la muestra comprobada.");}}
        return "Muestra de 32 MiB y cuatro patrones sin diferencias. No comprueba toda la RAM ni sustituye un diagnóstico fuera de Windows.";
    }
    public static string FileProbe(string directory,Func<bool> cancelled) {
        string path=Path.Combine(directory,"audit-test-"+Guid.NewGuid().ToString("N")+".tmp");bool created=false;byte[] block=new byte[1024*1024];
        using(RandomNumberGenerator random=RandomNumberGenerator.Create())random.GetBytes(block);
        try {using(FileStream file=new FileStream(path,FileMode.CreateNew,FileAccess.ReadWrite,FileShare.None)){created=true;
                for(int n=0;n<64;n++){if(cancelled())return "Prueba cancelada.";file.Write(block,0,block.Length);}file.Flush(true);file.Position=0;byte[] read=new byte[block.Length];
                for(int n=0;n<64;n++){if(cancelled())return "Prueba cancelada.";int offset=0;while(offset<read.Length){int count=file.Read(read,offset,read.Length-offset);if(count==0)throw new IOException("Lectura incompleta.");offset+=count;}for(int i=0;i<read.Length;i++)if(read[i]!=block[i])throw new IOException("Diferencia entre escritura y lectura en archivo temporal.");}}
            return "64 MiB escritos y leídos sin diferencias en la carpeta elegida. No es una prueba de superficie completa ni descarta fallos fuera de esa zona.";
        }finally{if(created)try{File.Delete(path);}catch(Exception ex){AuditTestLog.Write("disco-temporal","No se pudo borrar archivo temporal: "+path,ex);}}
    }
}
public sealed class AdvancedAuditForm:AuditTestForm {
    private readonly ListBox choices=new ListBox{Dock=DockStyle.Left,Width=255};
    private readonly TextBox details=new TextBox{Dock=DockStyle.Fill,Multiline=true,ReadOnly=true,ScrollBars=ScrollBars.Vertical};
    private readonly FlowLayoutPanel actions=new FlowLayoutPanel{Dock=DockStyle.Top,Height=135,AutoScroll=true};
    private readonly ComboBox result=new ComboBox{DropDownStyle=ComboBoxStyle.DropDownList,Width=155};
    private readonly TextBox note=new TextBox{Width=230};private readonly Label running=new Label{Dock=DockStyle.Bottom,Height=45};
    private readonly Dictionary<string,string> results=new Dictionary<string,string>();private volatile bool cancel,closing;private bool busy,closeAfterJob;private string active;
    private static readonly string[] Guidance={
        "Consulta SMART y fiabilidad; N/D no significa sano. La prueba de archivo crea 64 MiB en la carpeta que elijas y los elimina. No escribe en dispositivos físicos ni sobrescribe archivos existentes.",
        "Prueba rápida de una muestra de 32 MiB. Para comprobar toda la memoria abre el diagnóstico de Windows: su ventana permite elegir cuándo reiniciar. Esta aplicación no reinicia el equipo por sí sola.",
        "Carga acotada de CPU durante 30 s, como máximo cuatro hilos y aproximadamente 50 % de actividad por hilo. Observa ventilador, ruido y estabilidad. Las temperaturas ACPI pueden no corresponder al procesador. Puedes cancelar.",
        "Revisa imagen, artefactos y parpadeos con el patrón animado. Abre DxDiag para adaptadores y controladores. El patrón GDI no constituye estrés 3D. WinSAT, si está disponible, ejecuta una carga D3D breve; no se certifica estabilidad GPU automáticamente.",
        "Graba y reproduce tu voz. Selecciona otra entrada en Windows para probar cada micrófono. Comprueba ruido, nivel y claridad.",
        "Recorre la superficie del touchpad, dibuja, pulsa botones y prueba rueda/gestos. Los gestos deben revisarse también en Windows.",
        "Toca la cuadrícula completa, usa varios dedos y prueba el lápiz si existe. La pantalla muestra puntos/IDs recibidos; su ausencia no demuestra por sí sola avería.",
        "Prueba CADA toma con un dispositivo/cable: USB-A/C, HDMI, VGA, DP, jack, LAN y lector SD. Un controlador detectado no confirma la toma. Revisa cambios en Inventario y registra el resultado manual.",
        "Desconecta/reconecta el cargador y comprueba cambio de estado, carga real y funcionamiento sin alimentación. La salud estimada no certifica autonomía. No se fuerza una descarga completa.",
        "Conecta a una red real y prueba transferencia. La detección del adaptador no acredita transmisión. Usa el botón Wi-Fi y la conexión a internet de la pantalla principal.",
        "Empareja un periférico y úsalo. Detectar el adaptador no acredita transmisión.",
        "Prueba brillo, Fn, volumen, retroiluminación, cierre de tapa y suspensión/reanudación. Haz las acciones físicas tú mismo; el programa no cambia la política de energía ni fuerza suspensión.",
        "Consulta TPM, Secure Boot y señales locales de dominio/Azure AD/MDM. Un registro local puede ser residual. Ausencia de señales NO certifica ausencia de Autopilot/MDM en la nube. No se inscribe ni desvincula el equipo.",
        "Comprueba carcasa, bisagras, tornillos, conectores, pantalla, ruidos y posible batería hinchada. Revisión visual del técnico; el software no puede certificar estas condiciones."};
    public AdvancedAuditForm():base("Auditoría avanzada") {
        Size=new Size(1120,760);MinimumSize=new Size(820,600);details.BackColor=Color.FromArgb(16,26,40);details.ForeColor=Color.WhiteSmoke;details.Font=new Font("Segoe UI",12);
        choices.BackColor=Color.FromArgb(23,40,58);choices.ForeColor=Color.WhiteSmoke;
        foreach(string name in AdvancedChecks.Names)choices.Items.Add(name);
        Panel body=new Panel{Dock=DockStyle.Fill,Padding=new Padding(10)};body.Controls.Add(details);body.Controls.Add(actions);
        FlowLayoutPanel footer=new FlowLayoutPanel{Dock=DockStyle.Bottom,Height=110,Padding=new Padding(8),AutoScroll=true};
        result.Items.AddRange(new object[]{"PENDIENTE","OK (manual)","INCIDENCIA","NO APLICA"});result.SelectedIndex=0;
        footer.Controls.Add(result);footer.Controls.Add(new Label{Text="Observación:",AutoSize=true});footer.Controls.Add(note);footer.Controls.Add(ActionButton("Registrar valoración",SaveResult));
        footer.Controls.Add(ActionButton("Cancelar prueba",delegate{cancel=true;running.Text="Cancelación solicitada; esperando limpieza o fin de consulta.";}));footer.Controls.Add(ActionButton("Cerrar",Close));
        Controls.Add(body);Controls.Add(choices);Controls.Add(running);Controls.Add(footer);
        choices.SelectedIndexChanged+=delegate{SelectCheck();};choices.SelectedIndex=0;
        FormClosing+=delegate(object sender,FormClosingEventArgs e){cancel=true;if(busy){e.Cancel=true;closeAfterJob=true;running.Text="Cancelando y limpiando archivos temporales…";}else closing=true;};FormClosed+=delegate{AuditTestLog.Write("avanzada","Panel cerrado; valoraciones registradas="+results.Count);};
    }
    private void AddAction(string label,Action action){actions.Controls.Add(ActionButton(label,action));}
    private void OpenTest(Form form){using(form)form.ShowDialog(this);}
    private void SelectCheck() {
        int i=choices.SelectedIndex;if(i<0)return;active=AdvancedChecks.Names[i];details.Text=Guidance[i];
        result.SelectedItem=results.ContainsKey(active)?results[active]:"PENDIENTE";note.Clear();actions.Controls.Clear();
        switch(i){
            case 0:AddAction("SMART / fiabilidad",delegate{RunJob("SMART",delegate{return AuditCommands.PowerShell("$ErrorActionPreference='Stop'; Get-PhysicalDisk | ForEach-Object { 'DISCO: '+$_.FriendlyName+' | SN: '+$_.SerialNumber+' | Estado proveedor: '+$_.HealthStatus; try { $_ | Get-StorageReliabilityCounter -ErrorAction Stop | Format-List DeviceId,Temperature,Wear,PowerOnHours,ReadErrorsUncorrected,WriteErrorsUncorrected | Out-String } catch { 'Contadores N/D: '+$_.Exception.Message } }",18000);});});
                AddAction("Escritura/lectura temporal",delegate{using(FolderBrowserDialog dialog=new FolderBrowserDialog()){dialog.Description="Selecciona una carpeta DEL DISCO a comprobar (64 MiB temporales)";if(dialog.ShowDialog(this)==DialogResult.OK){string folder=dialog.SelectedPath;RunJob("archivo-disco",delegate{return AdvancedChecks.FileProbe(folder,delegate{return cancel;});});}}});break;
            case 1:AddAction("Muestra RAM 32 MiB",delegate{RunJob("ram-muestra",delegate{return AdvancedChecks.MemoryProbe(delegate{return cancel;});});});AddAction("Diagnóstico memoria Windows",delegate{AuditCommands.Open("mdsched.exe");AuditTestLog.Write("RAM","Abierto diagnóstico de Windows; el técnico decide el reinicio en su ventana.");});break;
            case 2:AddAction("CPU 30 s",CpuLoad);AddAction("Temperaturas disponibles",delegate{RunJob("temperaturas",AdvancedChecks.ThermalReadout);});break;
            case 3:AddAction("Carga gráfica WinSAT 5 s",delegate{RunJob("gpu-winsat",delegate{
                string exe=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),"winsat.exe");if(!File.Exists(exe))throw new FileNotFoundException("WinSAT no está disponible en este Windows. Usa DxDiag y revisión visual.");
                return AuditCommands.Capture(exe,"d3d -time 5 -width 800 -height 600",30000)+"\r\nCarga breve de Windows finalizada. No certifica estabilidad prolongada; revisar artefactos. Puede requerir permisos y controladores compatibles.";
            });});AddAction("Patrón visual 60 s",delegate{OpenTest(new GpuVisualForm());});AddAction("DxDiag",delegate{AuditCommands.Open("dxdiag.exe");});break;
            case 4:AddAction("Grabar / reproducir",delegate{OpenTest(new MicrophoneTestForm());});break;
            case 5:AddAction("Probar ratón / touchpad",delegate{OpenTest(new PointerTestForm(false));});AddAction("Gestos / touchpad Windows",delegate{AuditCommands.Open("ms-settings:devices-touchpad");});break;
            case 6:AddAction("Cuadrícula táctil",delegate{OpenTest(new PointerTestForm(true));});AddAction("Prueba de colores",delegate{OpenTest(new PixelTestForm());});break;
            case 7:AddAction("Inventario / cambios",delegate{OpenTest(new InventoryForm());});AddAction("Pantallas conectadas",delegate{AuditCommands.Open("ms-settings:display");});AddAction("Sonido / jack",delegate{AuditCommands.Open("ms-settings:sound");});break;
            case 8:AddAction("Estado alimentación",delegate{RunJob("bateria-cargador",delegate{PowerStatus p=SystemInformation.PowerStatus;return "Red eléctrica: "+p.PowerLineStatus+" | Batería: "+p.BatteryChargeStatus+" | Carga: "+(p.BatteryLifePercent>=0 && p.BatteryLifePercent<=1?(p.BatteryLifePercent*100).ToString("0")+" %":"N/D")+"\r\nRepite tras desconectar/conectar el cargador. No es una prueba de autonomía.";});});AddAction("Energía Windows",delegate{AuditCommands.Open("ms-settings:powersleep");});break;
            case 9:AddAction("Comprobar Wi-Fi",delegate{OpenTest(new WirelessTestForm(true));});break;
            case 10:AddAction("Comprobar Bluetooth",delegate{OpenTest(new WirelessTestForm(false));});break;
            case 11:AddAction("Teclado / Fn",delegate{OpenTest(new KeyboardTestForm());});AddAction("Brillo / pantalla",delegate{AuditCommands.Open("ms-settings:display");});AddAction("Opciones de energía",delegate{AuditCommands.Open("powercfg.cpl");});break;
            case 12:AddAction("Consultar seguridad local",delegate{RunJob("seguridad",SecurityReadout);});break;
            case 13:AddAction("Instrucciones",delegate{details.Text=Guidance[13]+"\r\n\r\nRegistra una incidencia si observas anomalías. No se asigna un resultado automáticamente.";});break;
        }
    }
    private void SaveResult(){string state=Convert.ToString(result.SelectedItem);if(!AdvancedChecks.ValidResult(state)){MessageBox.Show(this,"Selecciona una valoración; PENDIENTE no equivale a una prueba realizada.","Auditoría avanzada");return;}results[active]=state;AuditTestLog.Write("valoracion-manual","Prueba="+active+"; resultado="+state+"; observación="+note.Text.Replace("\r"," ").Replace("\n"," "));running.Text="Valoración manual registrada: "+active+" · "+state;}
    private void Ui(Action action){if(!closing && IsHandleCreated)try{BeginInvoke((Action)delegate{if(!closing && !IsDisposed)action();});}catch(InvalidOperationException){}}
    private void RunJob(string stage,Func<string> job) {
        if(busy){MessageBox.Show(this,"Hay una prueba en curso. Espera o pulsa Cancelar prueba.");return;}
        cancel=false;busy=true;string name=active;running.Text="Ejecutando "+stage+"…";
        Thread worker=new Thread(delegate(){try{AuditTestLog.Write("avanzada-"+stage,"Inicio solicitado por técnico.");string text=job();Ui(delegate{if(active==name)details.AppendText("\r\n\r\n"+text);running.Text=cancel?"Prueba cancelada.":"Consulta terminada; revisa el resultado y registra tu valoración.";});AuditTestLog.Write("avanzada-"+stage,cancel?"Cancelada por técnico.":"Finalizada; resultado técnico en pantalla, pendiente de valoración manual.");}
            catch(Exception ex){AuditTestLog.Write("avanzada-"+stage,"Fallo de prueba",ex);Ui(delegate{details.AppendText("\r\nERROR: "+ex.Message);running.Text="Incidencia. Consulta el log del equipo.";});}finally{Ui(delegate{busy=false;if(closeAfterJob)Close();});}});worker.IsBackground=true;worker.Start();
    }
    private void CpuLoad(){RunJob("cpu",delegate{
        int count=Math.Max(1,Math.Min(4,Environment.ProcessorCount));Thread[] workers=new Thread[count];Stopwatch clock=Stopwatch.StartNew();
        for(int i=0;i<count;i++){workers[i]=new Thread(delegate(){double value=1;while(!cancel && clock.Elapsed.TotalSeconds<30){Stopwatch slice=Stopwatch.StartNew();while(!cancel && slice.ElapsedMilliseconds<40){for(int k=1;k<5000;k++)value=Math.Sqrt(value+k);}Thread.Sleep(40);}GC.KeepAlive(value);});workers[i].IsBackground=true;workers[i].Start();}
        foreach(Thread worker in workers)worker.Join();return cancel?"Carga cancelada.":"Carga acotada finalizada sin excepción del proceso. Revisa ventilador, temperatura y estabilidad. No certifica ausencia de errores de CPU ni regula temperatura: detén la prueba si observas anomalías.";
    });}
    private string SecurityReadout(){return AuditCommands.PowerShell(@"
'INFORME LOCAL: no certifica ausencia de Autopilot en nube.'
try { Get-Tpm -ErrorAction Stop | Select-Object TpmPresent,TpmReady,TpmEnabled | Format-List | Out-String } catch { 'TPM N/D: '+$_.Exception.Message }
try { 'Secure Boot: '+(Confirm-SecureBootUEFI -ErrorAction Stop) } catch { 'Secure Boot N/D: '+$_.Exception.Message }
& dsregcmd.exe /status
if ($LASTEXITCODE -ne 0) { 'dsregcmd N/D: código '+$LASTEXITCODE }
$path='HKLM:\SOFTWARE\Microsoft\Enrollments'
try { $entries=@(Get-ChildItem $path -ErrorAction Stop | ForEach-Object { Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue } | Where-Object { $_.ProviderID -or $_.EnrollmentType }); 'Entradas locales de inscripción (pueden ser residuales): '+$entries.Count } catch { 'Inscripciones locales N/D: '+$_.Exception.Message }
'AD/Azure AD/inscripciones son señales locales; no se hace consulta ni inscripción en Autopilot.'",20000);}
}

