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

public static class AuditCommands
{
    public static string Capture(string exe, string arguments, int timeout)
    {
        using (Process p = new Process())
        {
            p.StartInfo =
                new ProcessStartInfo(exe, arguments) { UseShellExecute = false, CreateNoWindow = true,
                                                       RedirectStandardOutput = true, RedirectStandardError = true };
            if (Path.GetFileName(exe).Equals("powershell.exe", StringComparison.OrdinalIgnoreCase))
            {
                p.StartInfo.StandardOutputEncoding = Encoding.UTF8;
                p.StartInfo.StandardErrorEncoding = Encoding.UTF8;
            }
            p.Start();
            string text = "", errors = "";
            Thread a = new Thread(delegate() {
                try
                {
                    text = p.StandardOutput.ReadToEnd();
                }
                catch
                {
                }
            }),
                   b = new Thread(delegate() {
                       try
                       {
                           errors = p.StandardError.ReadToEnd();
                       }
                       catch
                       {
                       }
                   });
            a.IsBackground = true;
            b.IsBackground = true;
            a.Start();
            b.Start();
            if (!p.WaitForExit(timeout))
            {
                try
                {
                    p.Kill();
                }
                catch
                {
                }
                throw new TimeoutException("El diagnóstico excedió " + timeout / 1000 + " segundos.");
            }
            a.Join(2000);
            b.Join(2000);
            if (p.ExitCode != 0)
                throw new InvalidOperationException(Path.GetFileName(exe) + " terminó con código " + p.ExitCode + ". " +
                                                    errors);
            return text + (String.IsNullOrWhiteSpace(errors) ? "" : "\r\nAvisos: " + errors);
        }
    }
    public static string PowerShell(string script, int timeout)
    {
        string exe = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),
                                  "WindowsPowerShell\\v1.0\\powershell.exe");
        string encoded = Convert.ToBase64String(
            Encoding.Unicode.GetBytes("[Console]::OutputEncoding=[Text.Encoding]::UTF8;$ProgressPreference='" +
                                      "SilentlyContinue';$ErrorActionPreference='Stop';" + script));
        string output = Capture(exe, "-NoProfile -NonInteractive -EncodedCommand " + encoded, timeout);
        foreach (string line in output.Split(new char[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries))
            if (line.Contains("N/D:"))
                AuditTestLog.Write("consulta-PS", line);
        return output;
    }
    public static void Open(string target)
    {
        Process.Start(new ProcessStartInfo(target) { UseShellExecute = true });
    }
}
public class MicrophoneTestForm : AuditTestForm
{
    [DllImport("winmm.dll", CharSet = CharSet.Unicode)]
    private static extern uint mciSendString(string command, StringBuilder output, int size, IntPtr callback);
    [DllImport("winmm.dll", CharSet = CharSet.Unicode)]
    private static extern bool mciGetErrorString(uint code, StringBuilder text, int size);
    private readonly AudioTestLevels levels = new AudioTestLevels(true);
    private readonly string alias = "audit" + Guid.NewGuid().ToString("N");
    private readonly Label status = new Label { Dock = DockStyle.Fill, Padding = new Padding(12) };
    private readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
    private readonly Stopwatch watch = new Stopwatch();
    private bool opened, recording, ready;
    public MicrophoneTestForm() : base("Micrófono · Grabación temporal")
    {
        Size = new Size(780, 330);
        Label info = new Label { Dock = DockStyle.Top, Height = 100, Padding = new Padding(12),
                                 Text = "Graba hasta 15 segundos y reproduce tu voz con los botones.\r\nSe utiliza " +
                                        "la entrada predeterminada de Windows. Cambia la entrada para probar otro " +
                                        "micrófono.\r\nNo se guarda el audio en snapshoot ni se incorpora al log." };
        FlowLayoutPanel buttons = new FlowLayoutPanel { Dock = DockStyle.Bottom, Height = 90, AutoScroll = true };
        buttons.Controls.Add(ActionButton("● Grabar", Record));
        buttons.Controls.Add(ActionButton("■ Detener", Stop));
        buttons.Controls.Add(ActionButton("▶ Reproducir", Play));
        buttons.Controls.Add(ActionButton("Entrada / permisos", delegate { AuditCommands.Open("ms-settings:sound"); }));
        buttons.Controls.Add(
            ActionButton("Privacidad", delegate { AuditCommands.Open("ms-settings:privacy-microphone"); }));
        Controls.Add(status);
        Controls.Add(info);
        Controls.Add(buttons);
        status.Text = "Listo. Pulsa Grabar y habla.";
        Shown += delegate
        {
            try
            {
                levels.Maximize();
            }
            catch (Exception ex)
            {
                status.Text = "No se pudo preparar micrófono/volumen: " + ex.Message;
            }
        };
        timer.Interval = 100;
        timer.Tick += delegate
        {
            if (recording)
            {
                status.Text = "Grabando… " + Math.Min(15, watch.Elapsed.TotalSeconds).ToString("0.0") + " / 15 s";
                if (watch.Elapsed.TotalSeconds >= 15)
                    Stop();
            }
        };
        FormClosing += delegate
        {
            timer.Stop();
            if (opened)
            {
                uint code = mciSendString("close " + alias, null, 0, IntPtr.Zero);
                if (code != 0)
                    AuditTestLog.Write("microfono", "Error cerrando captura MCI: " + code);
                opened = false;
            }
            recording = false;
            ready = false;
        };
        FormClosed += delegate
        {
            levels.Dispose();
            timer.Dispose();
            AuditTestLog.Write("microfono", "Captura temporal cerrada sin guardar audio.");
        };
    }
    private void Send(string command)
    {
        uint code = mciSendString(command, null, 0, IntPtr.Zero);
        if (code != 0)
        {
            StringBuilder text = new StringBuilder(512);
            mciGetErrorString(code, text, text.Capacity);
            throw new InvalidOperationException("MCI " + code + ": " + text);
        }
    }
    private void Record()
    {
        if (recording)
            return;
        levels.Maximize();
        if (opened)
        {
            Send("close " + alias);
            opened = false;
        }
        ready = false;
        try
        {
            Send("open new type waveaudio alias " + alias);
            opened = true;
            Send("set " + alias + " time format ms bitspersample 16 channels 1 samplespersec 22050");
            Send("record " + alias + " from 0 to 15000");
            recording = true;
            watch.Restart();
            timer.Start();
            AuditTestLog.Write("microfono", "Grabación temporal iniciada; máximo 15 s; sin archivo persistente.");
        }
        catch
        {
            if (opened)
            {
                mciSendString("close " + alias, null, 0, IntPtr.Zero);
                opened = false;
            }
            throw;
        }
    }
    private void Stop()
    {
        if (!opened)
            return;
        bool wasRecording = recording;
        try
        {
            Send("stop " + alias);
            if (wasRecording)
                ready = watch.ElapsedMilliseconds > 100;
        }
        catch
        {
            ready = false;
            throw;
        }
        finally
        {
            recording = false;
            timer.Stop();
        }
        status.Text =
            ready ? "Grabación detenida. Pulsa Reproducir y comprueba la voz." : "Sin grabación útil. Pulsa Grabar.";
    }
    private void Play()
    {
        levels.Maximize();
        if (recording)
            Stop();
        if (!ready)
        {
            status.Text = "Primero graba tu voz.";
            return;
        }
        Send("play " + alias + " from 0");
        status.Text = "Reproduciendo la grabación temporal. Valora claridad, nivel y ruido.";
        AuditTestLog.Write("microfono", "Reproducción solicitada; requiere valoración del técnico.");
    }
}
public sealed class PointerTestForm : AuditTestForm
{
    private readonly Label status = new Label { Dock = DockStyle.Bottom, Height = 65 };
    private readonly bool touch;
    private readonly List<Point> trail = new List<Point>();
    private readonly HashSet<int> contacts = new HashSet<int>();
    private int left, right, middle, wheel;
    [StructLayout(LayoutKind.Sequential)]
    private struct TouchInput
    {
        public int X, Y;
        public IntPtr Source;
        public uint Id, Flags, Mask, Time;
        public UIntPtr Extra;
        public uint Width, Height;
    }
    [DllImport("user32.dll", SetLastError = true)]
    private static extern bool RegisterTouchWindow(IntPtr window, uint flags);
    [DllImport("user32.dll", SetLastError = true)]
    private static extern bool GetTouchInputInfo(IntPtr handle, uint count, [In, Out] TouchInput[] inputs, int size);
    [DllImport("user32.dll")]
    private static extern bool CloseTouchInputHandle(IntPtr handle);
    public PointerTestForm(bool touchscreen) : base(touchscreen ? "Pantalla táctil / lápiz" : "Ratón / touchpad")
    {
        touch = touchscreen;
        Size = new Size(920, 650);
        DoubleBuffered = true;
        Controls.Add(status);
        status.Text =
            touch ? "Toca todas las zonas y prueba varios dedos. Prueba también el lápiz si existe. Cierra con X."
                  : "Dibuja moviendo el ratón/touchpad, pulsa los botones y gira la rueda. Cierra con X.";
        MouseMove += delegate(object sender, MouseEventArgs e)
        {
            AddPoint(e.Location);
        };
        MouseDown += delegate(object sender, MouseEventArgs e)
        {
            if (e.Button == MouseButtons.Left)
                left++;
            if (e.Button == MouseButtons.Right)
                right++;
            if (e.Button == MouseButtons.Middle)
                middle++;
            UpdateStatus();
        };
        MouseWheel += delegate(object sender, MouseEventArgs e)
        {
            wheel += e.Delta;
            UpdateStatus();
        };
        Shown += delegate
        {
            if (touch && !RegisterTouchWindow(Handle, 0))
                AuditTestLog.Write("tactil",
                                   "Windows no permitió registrar WM_TOUCH; revisar compatibilidad/controlador.");
            Focus();
        };
        FormClosed += delegate
        {
            AuditTestLog.Write(touch ? "tactil" : "puntero",
                               "Observaciones: clics I/D/C=" + left + "/" + right + "/" + middle + "; rueda=" + wheel +
                                   "; IDs táctiles observados=" + contacts.Count + ". No equivale a PASS.");
        };
    }
    private void AddPoint(Point p)
    {
        trail.Add(p);
        if (trail.Count > 5000)
            trail.RemoveRange(0, 1000);
        Invalidate();
    }
    private void UpdateStatus()
    {
        status.Text = "Clic izquierdo: " + left + " | Derecho: " + right + " | Central: " + middle +
                      " | Rueda: " + wheel + (touch ? " | IDs táctiles: " + contacts.Count : "");
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        using (Pen grid = new Pen(Color.FromArgb(42, 65, 84)))
        {
            for (int x = 0; x < Width; x += 60)
                e.Graphics.DrawLine(grid, x, 0, x, Height - 65);
            for (int y = 0; y < Height - 65; y += 60)
                e.Graphics.DrawLine(grid, 0, y, Width, y);
        }
        using (Brush ink = new SolidBrush(Color.Turquoise)) foreach (Point p in trail)
            e.Graphics.FillEllipse(ink, p.X - 3, p.Y - 3, 6, 6);
    }
    protected override void WndProc(ref Message m)
    {
        if (m.Msg == 0x0240)
        {
            uint n = (uint)((long)m.WParam & 0xffff);
            TouchInput[] inputs = new TouchInput[n];
            try
            {
                if (GetTouchInputInfo(m.LParam, n, inputs, Marshal.SizeOf(typeof(TouchInput))))
                    foreach (TouchInput t in inputs)
                    {
                        contacts.Add((int)t.Id);
                        AddPoint(PointToClient(new Point(t.X / 100, t.Y / 100)));
                    }
                else
                    AuditTestLog.Write("tactil", "No se pudieron leer contactos; Win32=" + Marshal.GetLastWin32Error());
            }
            finally
            {
                CloseTouchInputHandle(m.LParam);
            }
            UpdateStatus();
            m.Result = IntPtr.Zero;
            return;
        }
        base.WndProc(ref m);
    }
}
public sealed class GpuVisualForm : AuditTestForm
{
    private readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
    private double angle;
    private readonly Stopwatch watch = new Stopwatch();
    public GpuVisualForm() : base("Gráficos · Revisión visual")
    {
        DoubleBuffered = true;
        Size = new Size(900, 620);
        timer.Interval = 16;
        timer.Tick += delegate
        {
            angle += .025;
            Invalidate();
            if (watch.Elapsed.TotalSeconds >= 30)
                Close();
        };
        Shown += delegate
        {
            watch.Start();
            timer.Start();
        };
        FormClosed += delegate
        {
            timer.Dispose();
            AuditTestLog.Write("gpu-visual",
                               "Patrón animado cerrado. Prueba GDI: no certifica estabilidad 3D ni carga GPU.");
        };
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        for (int i = 0; i < 80; i++)
        {
            float x = (float)(Width * .5 + Math.Cos(angle + i * .12) * Width * .4),
                  y = (float)(Height * .5 + Math.Sin(angle * 1.3 + i * .18) * Height * .35);
            using (Brush b = new SolidBrush(Color.FromArgb(255, (i * 17) % 256, (i * 37) % 256, (i * 53) % 256)))
                e.Graphics.FillRectangle(b, x, y, 32, 32);
        }
        e.Graphics.DrawString(
            "Observa parpadeos y artefactos · 60 s · Cierra con X\nEste patrón no es una prueba de estrés 3D.", Font,
            Brushes.White, 12, 12);
    }
}
public static class AdvancedChecks
{
    public static readonly string[] Names = { "SSD / HDD y SMART",
                                              "Memoria RAM",
                                              "CPU y refrigeración",
                                              "GPU y gráficos",
                                              "Micrófono",
                                              "Ratón y touchpad",
                                              "Pantalla táctil y lápiz",
                                              "Puertos físicos",
                                              "Batería y cargador",
                                              "Wi-Fi",
                                              "Bluetooth",
                                              "Fn, brillo, tapa y suspensión",
                                              "Seguridad y gestión",
                                              "Inspección física",
                                              "Equipo y Windows",
                                              "Pantalla",
                                              "Webcam",
                                              "Teclado y audio" };
    public static bool ValidResult(string state)
    {
        return state == "OK (manual)" || state == "OK (automático)" || state == "INCIDENCIA" || state == "NO APLICA";
    }
    public static string ThermalReadout()
    {
        StringBuilder text =
            new StringBuilder("Temperaturas ACPI publicadas por Windows (no necesariamente CPU/GPU):\r\n");
        int n = 0;
        using (ManagementObjectSearcher q = new ManagementObjectSearcher(
                   new ManagementScope("root\\wmi"),
                   new ObjectQuery("SELECT InstanceName,CurrentTemperature FROM MSAcpi_ThermalZoneTemperature"),
                   new EnumerationOptions {
                       Timeout = TimeSpan.FromSeconds(5), ReturnImmediately = false
                   })) using (ManagementObjectCollection rows =
                                  q.Get()) foreach (ManagementObject row in rows) using (row)
        {
            double value = Convert.ToDouble(row["CurrentTemperature"]) / 10 - 273.15;
            if (value > -50 && value < 200)
            {
                n++;
                text.AppendLine(Convert.ToString(row["InstanceName"]) + ": " + value.ToString("0.0") + " °C");
            }
        }
        if (n == 0)
            text.AppendLine("No se publican sensores válidos. Temperatura CPU/GPU y velocidad de ventilador: N/D.");
        return text.ToString();
    }
    public static string MemoryProbe(Func<bool> cancelled)
    {
        byte[] buffer = new byte[32 * 1024 * 1024];
        byte[] patterns = { 0, 255, 170, 85 };
        foreach (byte pattern in patterns)
        {
            for (int i = 0; i < buffer.Length; i++)
            {
                if ((i & 65535) == 0 && cancelled())
                    return "Prueba cancelada.";
                buffer[i] = (byte)(pattern ^ (i & 255));
            }
            for (int i = 0; i < buffer.Length; i++)
            {
                if ((i & 65535) == 0 && cancelled())
                    return "Prueba cancelada.";
                if (buffer[i] != (byte)(pattern ^ (i & 255)))
                    throw new InvalidOperationException("Error de memoria en la muestra comprobada.");
            }
        }
        return "Muestra de 32 MiB y cuatro patrones sin diferencias. No comprueba toda la RAM ni sustituye un " +
               "diagnóstico fuera de Windows.";
    }
    public static string FileProbe(string directory, Func<bool> cancelled)
    {
        string path = Path.Combine(directory, "audit-test-" + Guid.NewGuid().ToString("N") + ".tmp");
        bool created = false;
        byte[] block = new byte[1024 * 1024];
        using (RandomNumberGenerator random = RandomNumberGenerator.Create()) random.GetBytes(block);
        try
        {
            using (FileStream file = new FileStream(path, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.None))
            {
                created = true;
                for (int n = 0; n < 64; n++)
                {
                    if (cancelled())
                        return "Prueba cancelada.";
                    file.Write(block, 0, block.Length);
                }
                file.Flush(true);
                file.Position = 0;
                byte[] read = new byte[block.Length];
                for (int n = 0; n < 64; n++)
                {
                    if (cancelled())
                        return "Prueba cancelada.";
                    int offset = 0;
                    while (offset < read.Length)
                    {
                        int count = file.Read(read, offset, read.Length - offset);
                        if (count == 0)
                            throw new IOException("Lectura incompleta.");
                        offset += count;
                    }
                    for (int i = 0; i < read.Length; i++)
                        if (read[i] != block[i])
                            throw new IOException("Diferencia entre escritura y lectura en archivo temporal.");
                }
            }
            return "64 MiB escritos y leídos sin diferencias en la carpeta elegida. No es una prueba de superficie " +
                   "completa ni descarta fallos fuera de esa zona.";
        }
        finally
        {
            if (created)
                try
                {
                    File.Delete(path);
                }
                catch (Exception ex)
                {
                    AuditTestLog.Write("disco-temporal", "No se pudo borrar archivo temporal: " + path, ex);
                }
        }
    }
}
// A viewport can scroll; card content is never reduced to a percentage of a short window.
public static class AuditLayoutRules
{
    public static int FlowHeight(int available, int[] widths, int[] heights, int gap)
    {
        if (widths.Length != heights.Length)
            throw new ArgumentException("Medidas de controles incoherentes.");
        int x = 0, y = 0, line = 0;
        available = Math.Max(1, available);
        for (int i = 0; i < widths.Length; i++)
        {
            int w = Math.Min(available, Math.Max(1, widths[i])) + gap;
            if (x > 0 && x + w > available)
            {
                y += line + gap;
                x = 0;
                line = 0;
            }
            x += w;
            line = Math.Max(line, heights[i]);
        }
        return y + line + (widths.Length > 0 ? gap : 0);
    }
    public static int CardHeight(int heading, int body, int padding)
    {
        return Math.Max(1, heading) + Math.Max(64, body) + 2 * Math.Max(0, padding) + 4;
    }
}
public sealed class AdvancedAuditForm : AuditTestForm
{
    private static readonly Color Canvas = Color.FromArgb(10, 16, 28), CardColor = Color.FromArgb(18, 31, 46),
                                  Accent = Color.FromArgb(86, 223, 213), Muted = Color.FromArgb(173, 192, 212);
    private readonly ListBox choices = new ListBox {
        Dock = DockStyle.Left,          Width = 242,           DrawMode = DrawMode.OwnerDrawFixed, ItemHeight = 49,
        BorderStyle = BorderStyle.None, IntegralHeight = false
    };
    private readonly TextBox details = new TextBox { Dock = DockStyle.Fill, Multiline = true, ReadOnly = true,
                                                     ScrollBars = ScrollBars.Vertical, BorderStyle = BorderStyle.None };
    private readonly RichTextBox dataBox =
        new RichTextBox { Dock = DockStyle.Fill, ReadOnly = true, BorderStyle = BorderStyle.None, DetectUrls = false };
    private readonly RichTextBox guide =
        new RichTextBox { Dock = DockStyle.Fill, ReadOnly = true, BorderStyle = BorderStyle.None, DetectUrls = false };
    private readonly FlowLayoutPanel actions =
        new FlowLayoutPanel { Dock = DockStyle.Fill, AutoScroll = true, WrapContents = true };
    private readonly ComboBox result = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 160 };
    private readonly TextBox note = new TextBox { Width = 235 };
    private readonly Label running =
        new Label { Dock = DockStyle.Bottom, Height = 34, Padding = new Padding(12, 5, 12, 0) };
    private readonly Label progress =
        new Label { Dock = DockStyle.Right, Width = 250, TextAlign = ContentAlignment.MiddleRight };
    private readonly Label areaTitle =
        new Label { Dock = DockStyle.Fill, Font = new Font("Segoe UI", 18, FontStyle.Bold), AutoEllipsis = true };
    private readonly Panel work = new Panel { Dock = DockStyle.Fill, AutoScroll = true };
    private readonly TableLayoutPanel stack =
        new TableLayoutPanel { ColumnCount = 1, RowCount = 5, AutoSize = false, Location = new Point(0, 0) };
    private readonly List<Panel> workCards = new List<Panel>();
    private FlowLayoutPanel footerValues;
    private Label footerHeading;
    private Button compactReview;
    private bool ratingOpen, footerFallback;
    private Button approve, reject, pause;
    private bool guided = true, modalOpen, advancing;
    private string modalDecision;
    private readonly HashSet<string> autoStarted = new HashSet<string>();
    private Panel topHeader;
    private Label topHeading, machineIdentity;
    private Button topClose;
    private readonly HashSet<string> layoutWarnings = new HashSet<string>();
    private bool layoutQueued, layoutBusy;
    private readonly ToolTip fullText = new ToolTip();
    public static bool LayoutTestMode;
    private readonly Panel footer =
        new Panel { Dock = DockStyle.Bottom, Height = 118, Padding = new Padding(12), BackColor = CardColor };
    private readonly FlowLayoutPanel overview =
        new FlowLayoutPanel { Dock = DockStyle.Fill, AutoScroll = true, WrapContents = true, Padding = new Padding(2) };
    private readonly List<Panel> overviewCards = new List<Panel>();
    private readonly ComponentSpec[] components;
    private readonly PortAuditState portState;
    private readonly Dictionary<string, string> basic =
        new Dictionary<string, string> { { "Procesador", "✓ Básico confirmado" },
                                         { "Memoria RAM", "✓ Básico confirmado" },
                                         { "Placa base / BIOS", "✓ Básico confirmado" } };
    private readonly Dictionary<string, string> results = new Dictionary<string, string>();
    private readonly Dictionary<string, string> notes = new Dictionary<string, string>();
    private readonly Dictionary<string, string> outputs = new Dictionary<string, string>();
    private readonly AuditContext snapshot;
    private readonly Dictionary<string, string> componentData = new Dictionary<string, string>();
    private readonly HashSet<string> componentLoading = new HashSet<string>();
    private volatile bool cancel, closing;
    private bool busy, closeAfterJob, switching;
    private string active;
    private static readonly string[] Guidance = {
        "Consulta SMART y fiabilidad; N/D no significa sano. La prueba de archivo crea 64 MiB en la carpeta que " +
            "elijas y los elimina. No escribe en dispositivos físicos ni sobrescribe archivos existentes.",
        "Prueba rápida de una muestra de 32 MiB. Para comprobar toda la memoria abre el diagnóstico de Windows: su " +
            "ventana permite elegir cuándo reiniciar. Esta aplicación no reinicia el equipo por sí sola.",
        "Carga acotada de CPU durante 30 s, como máximo cuatro hilos y aproximadamente 50 % de actividad por hilo. " +
            "Observa ventilador, ruido y estabilidad. Las temperaturas ACPI pueden no corresponder al procesador. " +
            "Puedes " + "cancelar.",
        "Revisa imagen, artefactos y parpadeos con el patrón visual animado. El patrón no certifica estabilidad GPU " +
            "bajo carga 3D.",
        "Graba y reproduce tu voz. Selecciona otra entrada en Windows para probar cada micrófono. Comprueba ruido, " +
            "nivel y claridad.",
        "Recorre la superficie del touchpad, dibuja, pulsa botones y prueba rueda/gestos. Los gestos deben revisarse " +
            "también en Windows.",
        "Toca la cuadrícula completa, usa varios dedos y prueba el lápiz si existe. La pantalla muestra puntos/IDs " +
            "recibidos; su ausencia no demuestra por sí sola avería.",
        "Prueba CADA toma con un dispositivo/cable: USB-A/C, HDMI, VGA, DP, jack, LAN y lector SD. Un controlador " +
            "detectado no confirma la toma. Revisa cambios en Inventario y registra el resultado manual.",
        "Desconecta/reconecta el cargador y comprueba cambio de estado, carga real y funcionamiento sin " +
            "alimentación. La salud estimada no certifica autonomía. No se fuerza una descarga completa.",
        "Conecta a una red real y prueba transferencia. La detección del adaptador no acredita transmisión. Usa el " +
            "botón Wi-Fi y la conexión a internet de la pantalla principal.",
        "Empareja un periférico y úsalo. Detectar el adaptador no acredita transmisión.",
        "Prueba brillo, Fn, volumen, retroiluminación, cierre de tapa y suspensión/reanudación. Haz las acciones " +
            "físicas tú mismo; el programa no cambia la política de energía ni fuerza suspensión.",
        "Consulta TPM, Secure Boot y señales locales de dominio/Azure AD/MDM. Un registro local puede ser residual. " +
            "Ausencia de señales NO certifica ausencia de Autopilot/MDM en la nube. No se inscribe ni desvincula el " +
            "equipo.",
        "Comprueba carcasa, bisagras, tornillos, conectores, pantalla, ruidos y posible batería hinchada. Revisión " +
            "visual del técnico; el software no puede certificar estas condiciones.",
        "Contrasta marca, modelo, SN, edición y activación con los datos recibidos de la pantalla principal. La " +
            "clave y la activación no se modifican. Puedes consultar activación y revisar el inventario completo.",
        "Comprueba resolución, colores, píxeles, brillo y uniformidad. La prueba de colores comienza en negro; " +
            "cualquier tecla cambia de color y Esc vuelve al panel. Revisa también salidas externas con un monitor y " +
            "cable.",
        "Abre la vista en directo, selecciona cada cámara y revisa imagen, enfoque y ruido. La detección no equivale " +
            "a una imagen correcta. Cerrar la ventana libera la cámara.",
        "Prueba todas las teclas con el teclado virtual, escribe caracteres y escucha cada canal en su lado. La voz " +
            "se reproduce en la salida predeterminada de Windows; el micrófono tiene su propia sección."
    };
    public AdvancedAuditForm() : base("Auditoría avanzada")
    {
        snapshot = AuditContext.Current ??
                   new AuditContext { Version = 1, Serial = "N/D", Sections = new AuditContextSection[0] };
        if (!LayoutTestMode && (snapshot.Optional == null || snapshot.Optional.Pending))
        {
            snapshot.Optional = OptionalHardwareProbe.Read();
            foreach (string error in snapshot.Optional.Errors ?? new string[0])
                AuditTestLog.Write("hardware-opcional", error);
        }
        snapshot.Optional =
            OptionalHardwareRules.Resolve(snapshot.Optional, snapshot.Device, ComponentInfo.BatteryInContext(snapshot));
        components = LayoutTestMode ? ComponentInfo.All : ComponentInfo.Available(snapshot);
        portState = PortAuditState.FromContext(snapshot);
        PortAuditState.Current = portState;
        portState.Changed += PortsChanged;
        BackColor = Canvas;
        Size = new Size(1280, 860);
        MinimumSize = new Size(Math.Min(720, Screen.FromPoint(Cursor.Position).WorkingArea.Width),
                               Math.Min(480, Screen.FromPoint(Cursor.Position).WorkingArea.Height));
        WindowState = FormWindowState.Maximized;
        topHeader = new Panel { Dock = DockStyle.Top, Height = 118, Padding = new Padding(18, 10, 18, 10),
                                BackColor = CardColor };
        topHeading = new Label { Text = "AUDITORÍA AVANZADA", Font = new Font("Segoe UI", 22, FontStyle.Bold) };
        string identity = "SN: " + (snapshot.Serial ?? "N/D") + " · " + snapshot.Find("equipo", "MARCA") + " · " +
                          snapshot.Find("equipo", "MODELO");
        machineIdentity =
            new Label { Text = identity + " · " + snapshot.Device, Font = new Font("Segoe UI", 11), ForeColor = Muted };
        topClose = ActionButton("Cerrar", Close);
        topClose.AutoSize = false;
        topClose.Margin = new Padding(0);
        progress.Dock = DockStyle.None;
        progress.TextAlign = ContentAlignment.MiddleLeft;
        approve = ActionButton("✓", delegate { Rate("OK (manual)"); });
        reject = ActionButton("✕", delegate { Rate("INCIDENCIA"); });
        pause = ActionButton("Pausar", ToggleGuided);
        approve.Font = reject.Font = new Font("Segoe UI", 22, FontStyle.Bold);
        approve.AutoSize = reject.AutoSize = false;
        approve.BackColor = Color.DarkGreen;
        reject.BackColor = Color.DarkRed;
        topHeader.Controls.Add(approve);
        topHeader.Controls.Add(reject);
        topHeader.Controls.Add(pause);
        topHeader.Controls.Add(topHeading);
        topHeader.Controls.Add(machineIdentity);
        topHeader.Controls.Add(progress);
        topHeader.Controls.Add(topClose);
        Panel body = new Panel { Dock = DockStyle.Fill, Padding = new Padding(12) };
        choices.BackColor = Canvas;
        choices.ForeColor = Color.WhiteSmoke;
        choices.Items.Add("Resumen del equipo");
        foreach (ComponentSpec component in components)
            choices.Items.Add(component.Name);
        choices.DrawItem += DrawNavigation;
        Panel main = new Panel { Dock = DockStyle.Fill, Padding = new Padding(12, 0, 0, 0) };
        stack.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        for (int row = 0; row < 5; row++)
            stack.RowStyles.Add(new RowStyle(SizeType.Absolute, 100));
        stack.Controls.Add(areaTitle, 0, 0);
        dataBox.BackColor = CardColor;
        dataBox.ForeColor = Color.WhiteSmoke;
        dataBox.Font = new Font("Segoe UI", 11);
        dataBox.ScrollBars = RichTextBoxScrollBars.Both;
        details.BackColor = CardColor;
        details.ForeColor = Color.WhiteSmoke;
        details.Font = new Font("Consolas", 10);
        details.ScrollBars = ScrollBars.Both;
        details.WordWrap = true;
        guide.BackColor = CardColor;
        guide.ForeColor = Muted;
        guide.Font = new Font("Segoe UI", 10);
        guide.ScrollBars = RichTextBoxScrollBars.Vertical;
        actions.AutoScroll = false;
        actions.Padding = new Padding(0);
        Control[] contents = { dataBox, actions, guide, details };
        string[] titles = { "CARACTERÍSTICAS Y DATOS DE AUDITORÍA", "PRUEBAS DISPONIBLES · AUTOMÁTICO / REPETIR",
                            "CÓMO COMPROBARLO", "RESULTADOS Y OBSERVACIONES DE LAS PRUEBAS" };
        for (int row = 0; row < 4; row++)
        {
            Panel card = Card(titles[row], contents[row]);
            workCards.Add(card);
            stack.Controls.Add(card, 0, row + 1);
        }
        work.Controls.Add(stack);
        result.Items.AddRange(
            new object[] { "PENDIENTE", "OK (manual)", "OK (automático)", "INCIDENCIA", "NO APLICA" });
        result.SelectedIndex = 0;
        FlowLayoutPanel values = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoScroll = false, WrapContents = true };
        footerValues = values;
        values.Controls.Add(result);
        values.Controls.Add(
            new Label { Text = "Observación:", AutoSize = true, Margin = new Padding(8, 7, 3, 0), ForeColor = Muted });
        values.Controls.Add(note);
        values.Controls.Add(ActionButton("Registrar valoración", SaveResult));
        values.Controls.Add(ActionButton("Cancelar prueba", delegate {
            cancel = true;
            running.Text = "Cancelación solicitada; esperando limpieza o fin de consulta.";
        }));
        Label footerTitle =
            new Label { Text = "VALORACIÓN DEL TÉCNICO · NUNCA SE ASIGNA OK AUTOMÁTICAMENTE", Dock = DockStyle.Top,
                        Height = 26, Font = new Font("Segoe UI", 9, FontStyle.Bold), ForeColor = Accent };
        footerHeading = footerTitle;
        compactReview = ActionButton("Valorar / observación…", OpenRating);
        compactReview.Dock = DockStyle.Fill;
        compactReview.AutoSize = false;
        compactReview.Font = new Font("Segoe UI", 9, FontStyle.Bold);
        compactReview.Visible = false;
        footer.Controls.Add(values);
        footer.Controls.Add(footerTitle);
        footer.Controls.Add(compactReview);
        main.Controls.Add(work);
        main.Controls.Add(overview);
        main.Controls.Add(footer);
        body.Controls.Add(main);
        body.Controls.Add(choices);
        running.ForeColor = Muted;
        Controls.Add(body);
        Controls.Add(running);
        Controls.Add(topHeader);
        note.TextChanged += delegate
        {
            if (!switching && active != null)
                notes[active] = note.Text;
        };
        choices.SelectedIndexChanged += delegate
        {
            SelectCheck();
        };
        overview.SizeChanged += delegate
        {
            ResizeCards();
        };
        Resize += delegate
        {
            footerFallback = false;
            QueueLayout();
        };
        work.SizeChanged += delegate
        {
            QueueLayout();
        };
        Shown += delegate
        {
            QueueLayout();
        };
        FontChanged += delegate
        {
            QueueLayout();
        };
        guide.TextChanged += delegate
        {
            QueueLayout();
        };
        running.TextChanged += delegate
        {
            QueueLayout();
        };
        choices.MouseMove += delegate(object sender, MouseEventArgs e)
        {
            int index = choices.IndexFromPoint(e.Location);
            fullText.SetToolTip(choices, index >= 0 ? Convert.ToString(choices.Items[index]) : "");
        };
        BuildOverview();
        UpdateProgress();
        choices.SelectedIndex = 0;
        Shown += delegate
        {
            if (!LayoutTestMode)
                BeginInvoke((Action)delegate { choices.SelectedIndex = 1; });
        };
        Shown += delegate
        {
            if (!LayoutTestMode)
            {
                portState.Publish();
                if (portState.DiscoveryOnly)
                    return;
                Thread initial = new Thread(delegate() {
                    try
                    {
                        List<PortConnection> observed = NativePortConnections.Read();
                        Ui(delegate { portState.Observe(observed); });
                    }
                    catch (Exception ex)
                    {
                        AuditTestLog.Write("puertos", "No se pudo leer conexiones iniciales", ex);
                    }
                });
                initial.IsBackground = true;
                initial.Start();
            }
        };
        FormClosing += delegate(object sender, FormClosingEventArgs e)
        {
            cancel = true;
            if (busy)
            {
                e.Cancel = true;
                closeAfterJob = true;
                running.Text = "Cancelando y limpiando archivos temporales…";
            }
            else
                closing = true;
        };
        FormClosed += delegate
        {
            portState.Changed -= PortsChanged;
            fullText.Dispose();
            AuditTestLog.Write("avanzada", "Panel cerrado; valoraciones registradas=" + results.Count);
        };
    }
    private Panel Card(string title, Control content)
    {
        Panel card = new Panel { Dock = DockStyle.Fill,
                                 BackColor = CardColor,
                                 BorderStyle = BorderStyle.FixedSingle,
                                 Padding = new Padding(12),
                                 Margin = new Padding(0, 0, 0, 10),
                                 AccessibleName = title };
        Label label = new Label { Text = title, Dock = DockStyle.Fill, Font = new Font("Segoe UI", 9, FontStyle.Bold),
                                  ForeColor = Accent };
        Panel heading = new Panel { Dock = DockStyle.Top, Height = 32, Tag = "card-heading" };
        Button expand = ActionButton("Ampliar", delegate { ExpandSegment(title, content); });
        expand.Dock = DockStyle.Right;
        expand.AutoSize = false;
        expand.Width = 88;
        expand.Height = 30;
        expand.Margin = new Padding(0);
        expand.Font = new Font("Segoe UI", 9, FontStyle.Bold);
        heading.Controls.Add(label);
        heading.Controls.Add(expand);
        if (content == dataBox)
        {
            Button technical = ActionButton("Ver detalles", ShowTechnicalDetails);
            technical.Dock = DockStyle.Right;
            technical.AutoSize = false;
            technical.Width = 105;
            technical.Font = new Font("Segoe UI", 9, FontStyle.Bold);
            heading.Controls.Add(technical);
        }
        card.Controls.Add(content);
        card.Controls.Add(heading);
        content.AccessibleName = title;
        content.Enter += delegate
        {
            work.ScrollControlIntoView(content);
        };
        expand.Enter += delegate
        {
            work.ScrollControlIntoView(expand);
        };
        fullText.SetToolTip(label, title);
        fullText.SetToolTip(expand, "Abrir el apartado completo en una ventana amplia.");
        return card;
    }
    private void ExpandSegment(string title, Control content)
    {
        Button chosen = null;
        using (AuditTestForm dialog = new AuditTestForm(title))
        {
            Rectangle bounds = Screen.FromControl(this).WorkingArea;
            dialog.MinimumSize = new Size(Math.Min(500, bounds.Width), Math.Min(350, bounds.Height));
            dialog.Size = new Size(Math.Min(1000, bounds.Width), Math.Min(720, bounds.Height));
            if (content == actions)
            {
                FlowLayoutPanel all = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoScroll = true,
                                                            Padding = new Padding(16), WrapContents = true };
                foreach (Control item in actions.Controls)
                {
                    Button original = item as Button;
                    if (original == null)
                        continue;
                    Button launch = ActionButton(original.Text, delegate {
                        chosen = original;
                        dialog.Close();
                    });
                    launch.MinimumSize = new Size(210, 52);
                    all.Controls.Add(launch);
                }
                dialog.Controls.Add(all);
            }
            else
            {
                RichTextBox text = new RichTextBox { Dock = DockStyle.Fill,
                                                     Text = content.Text,
                                                     ReadOnly = true,
                                                     DetectUrls = false,
                                                     BackColor = CardColor,
                                                     ForeColor = Color.WhiteSmoke,
                                                     Font = new Font("Segoe UI", 12),
                                                     ScrollBars = RichTextBoxScrollBars.Both,
                                                     WordWrap = true };
                dialog.Controls.Add(text);
            }
            dialog.ShowDialog(this);
        }
        if (chosen != null && !chosen.IsDisposed)
            chosen.PerformClick();
    }
    private void OpenRating()
    {
        ratingOpen = true;
        try
        {
            using (AuditTestForm dialog = new AuditTestForm("Valoración · " + active))
            {
                Rectangle area = Screen.FromControl(this).WorkingArea;
                dialog.MinimumSize = new Size(Math.Min(450, area.Width), Math.Min(300, area.Height));
                dialog.Size = new Size(Math.Min(850, area.Width), Math.Min(450, area.Height));
                Panel scroll = new Panel { Dock = DockStyle.Fill, AutoScroll = true, Padding = new Padding(12) };
                dialog.Controls.Add(scroll);
                footer.Controls.Remove(footerValues);
                footerValues.Dock = DockStyle.Top;
                footerValues.Visible = true;
                scroll.Controls.Add(footerValues);
                dialog.Shown += delegate
                {
                    footerValues.Height =
                        FlowContentHeight(footerValues, Math.Max(100, scroll.ClientSize.Width - 30)) + 12;
                };
                dialog.Resize += delegate
                {
                    footerValues.Height =
                        FlowContentHeight(footerValues, Math.Max(100, scroll.ClientSize.Width - 30)) + 12;
                };
                dialog.ShowDialog(this);
                scroll.Controls.Remove(footerValues);
            }
        }
        finally
        {
            footerValues.Dock = DockStyle.Fill;
            footer.Controls.Clear();
            footer.Controls.Add(footerValues);
            footer.Controls.Add(footerHeading);
            footer.Controls.Add(compactReview);
            ratingOpen = false;
            QueueLayout();
        }
    }
    private void QueueLayout()
    {
        if (layoutQueued || layoutBusy || closing || IsDisposed || !IsHandleCreated)
            return;
        layoutQueued = true;
        BeginInvoke((Action)delegate {
            layoutQueued = false;
            if (!closing && !IsDisposed)
                EnsureReadableLayout();
        });
    }
    private static int MeasureHeight(string text, Font font, int width)
    {
        return TextRenderer
            .MeasureText(text ?? "", font, new Size(Math.Max(60, width), int.MaxValue),
                         TextFormatFlags.WordBreak | TextFormatFlags.TextBoxControl | TextFormatFlags.NoPrefix)
            .Height;
    }
    private int FlowContentHeight(FlowLayoutPanel flow, int width)
    {
        List<int> widths = new List<int>(), heights = new List<int>();
        foreach (Control item in flow.Controls)
        {
            Button button = item as Button;
            if (button != null)
            {
                int preferred = TextRenderer.MeasureText(button.Text, button.Font).Width + 28;
                button.AutoSize = false;
                button.MinimumSize = Size.Empty;
                button.Width = Math.Min(Math.Max(150, preferred), Math.Max(80, width - 10));
                button.Height = Math.Max(42, MeasureHeight(button.Text, button.Font, button.Width - 18) + 18);
                button.Margin = new Padding(0, 0, 8, 8);
            }
            ComboBox combo = item as ComboBox;
            if (combo != null)
            {
                int longest = 100;
                foreach (object option in combo.Items)
                    longest = Math.Max(longest, TextRenderer.MeasureText(Convert.ToString(option), combo.Font).Width +
                                                    SystemInformation.VerticalScrollBarWidth + 20);
                combo.Width = Math.Min(width - 8, longest);
                combo.DropDownWidth = longest;
            }
            if (item == note)
                item.Width = Math.Min(235, Math.Max(120, width / 3));
            widths.Add(item.Width + item.Margin.Left + item.Margin.Right);
            heights.Add(item.Height + item.Margin.Top + item.Margin.Bottom);
        }
        return AuditLayoutRules.FlowHeight(width, widths.ToArray(), heights.ToArray(), 0);
    }
    public void EnsureReadableLayout()
    {
        if (layoutBusy || ratingOpen || workCards.Count != 4)
            return;
        layoutBusy = true;
        try
        {
            bool small = ClientSize.Height < 560;
            if (topHeading.Font.Size != (small ? 16 : 22))
                topHeading.Font = new Font("Segoe UI", small ? 16 : 22, FontStyle.Bold);
            if (machineIdentity.Font.Size != (small ? 9 : 11))
                machineIdentity.Font = new Font("Segoe UI", small ? 9 : 11);
            if (progress.Font.Size != (small ? 9 : 12))
                progress.Font = new Font("Segoe UI", small ? 9 : 12);
            int closeWidth = Math.Max(90, Math.Max(TextRenderer.MeasureText(topClose.Text, topClose.Font).Width,
                                                   TextRenderer.MeasureText(pause.Text, pause.Font).Width) +
                                              28),
                available = Math.Max(120, ClientSize.Width - 120 - closeWidth);
            approve.SetBounds(ClientSize.Width - 66, 8, 50, 44);
            reject.SetBounds(ClientSize.Width - 66, 56, 50, 44);
            topClose.SetBounds(ClientSize.Width - 84 - closeWidth, 10, closeWidth,
                               Math.Max(40, topClose.Font.Height + 16));
            pause.AutoSize = false;
            pause.SetBounds(ClientSize.Width - 84 - closeWidth, 54, closeWidth, 38);
            int titleHeight = Math.Max(small ? 28 : 38, MeasureHeight(topHeading.Text, topHeading.Font, available));
            topHeading.SetBounds(18, 10, available, titleHeight);
            int identityHeight =
                small ? Math.Max(20, machineIdentity.Font.Height + 4)
                      : Math.Max(25, MeasureHeight(machineIdentity.Text, machineIdentity.Font, available));
            machineIdentity.AutoEllipsis = small;
            machineIdentity.SetBounds(18, 14 + titleHeight, available, identityHeight);
            int progressHeight = Math.Max(small ? 18 : 25, MeasureHeight(progress.Text, progress.Font, available));
            progress.SetBounds(18, 18 + titleHeight + identityHeight, available, progressHeight);
            topHeader.Height = Math.Max(108, (small ? 22 : 28) + titleHeight + identityHeight + progressHeight);
            fullText.SetToolTip(machineIdentity, machineIdentity.Text);
            fullText.SetToolTip(progress, progress.Text);
            choices.Width = Math.Min(242, Math.Max(145, ClientSize.Width / 5));
            choices.ItemHeight = Math.Max(49, (int)Math.Ceiling(Font.Height * 2.7));
            if (running.Font.Size != (small ? 9 : 12))
                running.Font = new Font("Segoe UI", small ? 9 : 12);
            running.AutoEllipsis = small;
            running.Height =
                small ? running.Font.Height + 10
                      : Math.Max(32,
                                 MeasureHeight(running.Text, running.Font, Math.Max(100, ClientSize.Width - 24)) + 10);
            fullText.SetToolTip(running, running.Text);
            int footerWidth = Math.Max(150, footer.Width - 28);
            footerHeading.Height = MeasureHeight(footerHeading.Text, footerHeading.Font, footerWidth) + 10;
            int needed = 24 + footerHeading.Height + FlowContentHeight(footerValues, footerWidth) + 10;
            bool compact = footerFallback || ClientSize.Height - topHeader.Height - running.Height - 24 - needed < 150;
            compactReview.Visible = compact;
            footerValues.Visible = !compact;
            footerHeading.Visible = !compact;
            footer.Padding = new Padding(compact ? 6 : 12);
            footer.Height = compact ? 54 : needed;
            int width = Math.Max(180, work.ClientSize.Width - SystemInformation.VerticalScrollBarWidth - 6);
            stack.Width = width;
            int areaHeight = Math.Max(42, MeasureHeight(areaTitle.Text, areaTitle.Font, width) + 10);
            stack.RowStyles[0].Height = areaHeight;
            int total = areaHeight;
            for (int index = 0; index < 4; index++)
            {
                Panel card = workCards[index];
                int innerWidth = Math.Max(100, width - card.Padding.Horizontal - 4);
                Panel heading = null;
                foreach (Control child in card.Controls)
                    if (Convert.ToString(child.Tag) == "card-heading")
                        heading = (Panel)child;
                Label label = heading.Controls[0] as Label;
                Button expand = heading.Controls[1] as Button;
                if (expand != null)
                {
                    expand.Width = Math.Max(88, TextRenderer.MeasureText(expand.Text, expand.Font).Width + 18);
                }
                int rightWidth = 0;
                foreach (Control child in heading.Controls)
                {
                    Button button = child as Button;
                    if (button != null)
                    {
                        button.Width =
                            Math.Max(button.Width, TextRenderer.MeasureText(button.Text, button.Font).Width + 18);
                        rightWidth += button.Width;
                    }
                }
                int headingHeight =
                    Math.Max(34, MeasureHeight(label.Text, label.Font, innerWidth - rightWidth - 4) + 8);
                heading.Height = headingHeight;
                int body = index == 0   ? Math.Max(160, dataBox.Font.Height * 9)
                           : index == 1 ? Math.Max(64, FlowContentHeight(actions, innerWidth))
                           : index == 2 ? Math.Max(88, MeasureHeight(guide.Text, guide.Font, innerWidth - 24) + 12)
                                        : Math.Max(120, details.Font.Height * 7);
                int height = AuditLayoutRules.CardHeight(headingHeight, body, card.Padding.Top) + card.Margin.Vertical;
                card.MinimumSize = new Size(0, height - card.Margin.Vertical);
                stack.RowStyles[index + 1].Height = height;
                total += height;
            }
            stack.Height = total + 8;
            work.AutoScrollMinSize = new Size(0, total + 8);
            stack.PerformLayout();
            foreach (Panel fitted in workCards)
                fitted.PerformLayout();
            actions.PerformLayout();
            footer.PerformLayout();
            footerValues.PerformLayout();
            // Runtime guard: an unexpected font/layout calculation can only grow a card.
            for (int index = 0; index < 4; index++)
            {
                Control content = index == 0   ? (Control)dataBox
                                  : index == 1 ? (Control)actions
                                  : index == 2 ? (Control)guide
                                               : details;
                if (content.Height < 64)
                {
                    int grow = 64 - content.Height + 12;
                    stack.RowStyles[index + 1].Height += grow;
                    stack.Height += grow;
                    work.AutoScrollMinSize = new Size(0, stack.Height);
                    if (layoutWarnings.Add("content-" + index))
                        AuditTestLog.Write("layout", "Protección aplicada a segmento " + index +
                                                         "; altura previa=" + content.Height);
                }
            }
            int actionsBottom = 0;
            foreach (Control button in actions.Controls)
                actionsBottom = Math.Max(actionsBottom, button.Bottom + button.Margin.Bottom);
            if (actionsBottom > actions.ClientSize.Height)
            {
                int extra = actionsBottom - actions.ClientSize.Height + 12;
                stack.RowStyles[2].Height += extra;
                stack.Height += extra;
                work.AutoScrollMinSize = new Size(0, stack.Height);
                if (layoutWarnings.Add("actions"))
                    AuditTestLog.Write("layout", "Altura de pruebas ampliada para evitar recortes.");
            }
            if (footerValues.Visible)
            {
                bool clipped = false;
                foreach (Control item in footerValues.Controls)
                    if (item.Bottom > footerValues.ClientSize.Height || item.Right > footerValues.ClientSize.Width)
                        clipped = true;
                if (clipped)
                {
                    footerFallback = true;
                    footerValues.Visible = false;
                    footerHeading.Visible = false;
                    compactReview.Visible = true;
                    footer.Padding = new Padding(6);
                    footer.Height = 54;
                    if (layoutWarnings.Add("footer"))
                        AuditTestLog.Write("layout", "Valoración trasladada al editor ampliado para evitar recortes.");
                }
            }
        }
        finally
        {
            layoutBusy = false;
        }
    }
    public void SelectForLayoutValidation(int index)
    {
        if (!LayoutTestMode)
            throw new InvalidOperationException("Sólo disponible en prueba de distribución.");
        choices.SelectedIndex = index + 1;
        EnsureReadableLayout();
    }
    public string[] ValidateReadableSegments()
    {
        EnsureReadableLayout();
        List<string> errors = new List<string>();
        stack.PerformLayout();
        for (int i = 0; i < workCards.Count; i++)
        {
            workCards[i].PerformLayout();
            Control content = i == 0 ? (Control)dataBox : i == 1 ? (Control)actions : i == 2 ? (Control)guide : details;
            if (content.ClientSize.Height < 64 || content.ClientSize.Width < 80)
                errors.Add("Área sin tamaño legible: " + i + "; " + content.ClientSize);
            if (content.Top < 0 || content.Bottom > workCards[i].ClientSize.Height)
                errors.Add("Contenido fuera del recuadro: " + i);
        }
        actions.PerformLayout();
        foreach (Control button in actions.Controls)
            if (button.Left < 0 || button.Right > actions.ClientSize.Width || button.Top < 0 ||
                button.Bottom > actions.ClientSize.Height)
                errors.Add("Botón recortado: " + button.Text);
        footer.PerformLayout();
        footerValues.PerformLayout();
        if (footerValues.Visible)
            foreach (Control item in footerValues.Controls)
                if (item.Bottom > footerValues.ClientSize.Height || item.Right > footerValues.ClientSize.Width)
                    errors.Add("Valoración recortada: " + item.Text);
        return errors.ToArray();
    }
    private void DrawNavigation(object sender, DrawItemEventArgs e)
    {
        if (e.Index < 0)
            return;
        bool selected = (e.State & DrawItemState.Selected) != 0;
        using (Brush background = new SolidBrush(selected ? Color.FromArgb(31, 59, 76) : Canvas))
            e.Graphics.FillRectangle(background, e.Bounds);
        string name = Convert.ToString(choices.Items[e.Index]);
        string state = e.Index == 0                ? "Información y acceso a pruebas"
                       : results.ContainsKey(name) ? results[name]
                       : basic.ContainsKey(name)   ? basic[name]
                                                   : "Pendiente";
        Color color = state == "INCIDENCIA" ? Color.Salmon
                      : (state == "OK (manual)" || state == "OK (automático)" || state == "✓ Conexiones comprobadas" ||
                         state == "✓ Básico confirmado")
                          ? Color.LightGreen
                      : state == "NO APLICA" ? Color.SlateGray
                                             : Accent;
        using (Brush dot = new SolidBrush(color)) e.Graphics.FillEllipse(dot, e.Bounds.X + 9, e.Bounds.Y + 13, 7, 7);
        using (Font label = new Font("Segoe UI", 10, FontStyle.Bold)) using (Font status = new Font("Segoe UI", 8))
        {
            int line = (int)Math.Ceiling(label.GetHeight(e.Graphics)) + 4,
                small = (int)Math.Ceiling(status.GetHeight(e.Graphics)) + 4;
            Rectangle text = new Rectangle(e.Bounds.X + 25, e.Bounds.Y + 5, e.Bounds.Width - 30, line);
            TextRenderer.DrawText(e.Graphics, name, label, text, color == Color.LightGreen ? color : Color.WhiteSmoke,
                                  TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
            TextRenderer.DrawText(e.Graphics, state, status, new Rectangle(text.X, text.Bottom + 2, text.Width, small),
                                  Muted, TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix);
        }
    }
    private void UpdateProgress()
    {
        int incidents = 0;
        foreach (string value in results.Values)
            if (value == "INCIDENCIA")
                incidents++;
        progress.Text =
            results.Count + " / " + components.Length + " valoradas · " + incidents + " incidencias · 3 básicas";
        progress.ForeColor = incidents > 0 ? Color.Salmon : Accent;
        choices.Invalidate();
    }
    private int LocalIndex(string key)
    {
        int original = ComponentInfo.SectionIndex(key);
        if (original < 0)
            return -1;
        string component = ComponentInfo.All[original].Key;
        for (int i = 0; i < components.Length; i++)
            if (components[i].Key == component)
                return i;
        return -1;
    }
    private void BuildOverview()
    {
        overview.Controls.Clear();
        overviewCards.Clear();
        Panel intro = new Panel { Height = 125, BackColor = CardColor, Margin = new Padding(0, 0, 10, 10),
                                  Padding = new Padding(14) };
        Label explanation = new Label {
            Dock = DockStyle.Fill,
            Text = "RESUMEN DEL EQUIPO\r\nDatos recibidos de la pantalla principal al abrir este panel. Selecciona " +
                   "una tarjeta o un área del menú para revisar datos y ejecutar pruebas.\r\nLectura: " +
                   (snapshot.Captured ?? "no recibida") +
                   " · Los puertos se verifican con inserciones y confirmación física.",
            ForeColor = Muted, Font = new Font("Segoe UI", 11)
        };
        intro.Controls.Add(explanation);
        overview.Controls.Add(intro);
        foreach (AuditContextSection section in snapshot.Sections ?? new AuditContextSection[0])
        {
            if (section == null)
                continue;
            RichTextBox text = new RichTextBox { Dock = DockStyle.Fill,
                                                 ReadOnly = true,
                                                 BorderStyle = BorderStyle.None,
                                                 BackColor = CardColor,
                                                 ForeColor = Color.WhiteSmoke,
                                                 Font = new Font("Segoe UI", 11),
                                                 DetectUrls = false };
            RenderRows(text, new AuditContextSection[] { section });
            Panel card = Card(section.Title ?? section.Key, text);
            card.Dock = DockStyle.None;
            card.Height = 340;
            card.Margin = new Padding(0, 0, 10, 10);
            FlowLayoutPanel buttons = new FlowLayoutPanel { Dock = DockStyle.Bottom, Height = 47 };
            int target = LocalIndex(section.Key);
            buttons.Controls.Add(ActionButton("Ver datos y pruebas  →", delegate {
                if (target >= 0)
                    choices.SelectedIndex = target + 1;
            }));
            card.Controls.Add(buttons);
            overview.Controls.Add(card);
            overviewCards.Add(card);
        }
        if (overviewCards.Count == 0)
            intro.Height = 170;
        ResizeCards();
    }
    private void ResizeCards()
    {
        if (overview.Controls.Count == 0)
            return;
        int width = Math.Max(180, overview.ClientSize.Width - 30);
        Control intro = overview.Controls[0];
        intro.Width = width;
        if (intro.Controls.Count > 0)
            intro.Height =
                Math.Max(125, MeasureHeight(intro.Controls[0].Text, intro.Controls[0].Font, width - 28) + 28);
        int columns = width >= 1050 ? 3 : width >= 720 ? 2 : 1;
        foreach (Panel card in overviewCards)
        {
            card.Width = (width - 10 * (columns - 1)) / columns - 1;
            card.Height = Math.Max(340, Font.Height * 18);
            foreach (Control child in card.Controls)
                if (Convert.ToString(child.Tag) == "card-heading")
                {
                    Panel heading = (Panel)child;
                    Label label = heading.Controls[0] as Label;
                    Button expand = heading.Controls[1] as Button;
                    expand.Width = Math.Max(88, TextRenderer.MeasureText(expand.Text, expand.Font).Width + 18);
                    heading.Height = Math.Max(
                        34, MeasureHeight(label.Text, label.Font, Math.Max(60, card.Width - 28 - expand.Width)) + 8);
                }
        }
    }
    private void RenderRows(RichTextBox box, AuditContextSection[] sections)
    {
        box.Clear();
        if (sections.Length == 0)
        {
            box.Text = "No hay datos específicos publicados en la pantalla principal para esta área. Utiliza las " +
                       "pruebas o el inventario para comprobarla.";
            return;
        }
        foreach (AuditContextSection section in sections)
        {
            box.SelectionColor = Accent;
            box.AppendText((section.Title ?? section.Key) + "\r\n");
            if (section.Status == "loading")
                box.AppendText("Lectura pendiente al abrir el panel.\r\n");
            foreach (AuditContextRow row in section.Rows ?? new AuditContextRow[0])
            {
                if (row == null)
                    continue;
                box.SelectionColor = row.Tone == "warning" ? Color.Orange
                                     : row.Tone == "good"  ? Color.LightGreen
                                                           : Color.WhiteSmoke;
                string display = row.Label;
                if (section.Key == "puertos")
                {
                    AuditPort port = portState.Ports.Find(delegate(AuditPort p) { return p.Label == row.Label; });
                    if (port != null)
                        display = port.Verified ? (port.Display ?? port.Kind) : port.Kind;
                }
                box.AppendText((String.IsNullOrEmpty(display) ? "" : display + ": ") + (row.Value ?? "N/D") + "\r\n");
            }
            box.AppendText("\r\n");
        }
        box.SelectionStart = 0;
        box.ScrollToCaret();
        QueueLayout();
    }
    private static List<Control> CopyControls(Control parent)
    {
        List<Control> all = new List<Control>();
        foreach (Control child in parent.Controls)
            all.Add(child);
        return all;
    }
    private void AddAction(string label, Action action)
    {
        Button button = ActionButton(label, action);
        button.MinimumSize = new Size(150, 42);
        button.Font = new Font("Segoe UI", 10, FontStyle.Bold);
        button.Margin = new Padding(0, 0, 8, 8);
        actions.Controls.Add(button);
        button.Enter += delegate
        {
            work.ScrollControlIntoView(button);
        };
        QueueLayout();
    }
    private void OpenTest(Form form)
    {
        modalOpen = true;
        modalDecision = null;
        try
        {
            ManualTestVerdict.Attach(form, active, delegate(bool passed) {
                modalDecision =
                    passed ? (ManualTestVerdict.DecisionMethod == "automatic" ? "OK (automático)" : "OK (manual)")
                           : "INCIDENCIA";
            });
            using (form) form.ShowDialog(this);
        }
        finally
        {
            modalOpen = false;
        }
        if (modalDecision != null)
            Rate(modalDecision);
        else
        {
            guided = false;
            pause.Text = "Continuar";
            running.Text = "Prueba cerrada sin valorar · puedes continuar o repetirla.";
        }
    }
    private void OpenPorts()
    {
        modalOpen = true;
        modalDecision = null;
        try
        {
            using (PortsTestForm dialog = new PortsTestForm(portState, delegate(bool passed) {
                       modalDecision = passed ? "OK (manual)" : "INCIDENCIA";
                   })) dialog.ShowDialog(this);
        }
        finally
        {
            modalOpen = false;
        }
        PortsChanged();
        if (modalDecision != null)
            Rate(modalDecision);
        else
        {
            guided = false;
            pause.Text = "Continuar";
        }
    }
    public string SelectedComponentForValidation()
    {
        return choices.SelectedIndex > 0 ? components[choices.SelectedIndex - 1].Key : "overview";
    }
    public void RateForValidation(bool passed)
    {
        if (!LayoutTestMode)
            throw new InvalidOperationException("Sólo validación de interfaz");
        Rate(passed ? "OK (manual)" : "INCIDENCIA");
    }
    private void ToggleGuided()
    {
        guided = !guided;
        pause.Text = guided ? "Pausar" : "Continuar";
        if (!guided)
        {
            cancel = true;
            running.Text = "Recorrido pausado. El menú lateral sigue disponible.";
            return;
        }
        cancel = false;
        if (choices.SelectedIndex == 0)
        {
            autoStarted.Clear();
            choices.SelectedIndex = 1;
        }
        else if (active != null && results.ContainsKey(active) && !busy)
        {
            if (choices.SelectedIndex < components.Length)
                choices.SelectedIndex++;
            else
            {
                guided = false;
                pause.Text = "Continuar";
                choices.SelectedIndex = 0;
            }
        }
        else
        {
            autoStarted.Remove(active ?? "");
            QueueAutomatic();
        }
    }
    private void Rate(string state)
    {
        if (active == null)
            return;
        if (busy)
        {
            MessageBox.Show(this, "Espera a que termine la prueba o cancélala antes de valorar.");
            return;
        }
        result.SelectedItem = state;
        SaveResult();
    }
    private void QueueAutomatic()
    {
        if (!guided || LayoutTestMode || active == null || busy || modalOpen || autoStarted.Contains(active) ||
            !IsHandleCreated)
            return;
        string name = active;
        BeginInvoke((Action)delegate {
            if (closing || !guided || active != name || busy || modalOpen || autoStarted.Contains(name))
                return;
            autoStarted.Add(name);
            StartAutomatic(components[choices.SelectedIndex - 1]);
        });
    }
    private void StartAutomatic(ComponentSpec component)
    {
        AuditTestLog.Write("recorrido", "Inicio automático de " + component.Name);
        switch (component.Key)
        {
        case "boot":
            RunJob("arranque", ComponentSummary.InitialChecks);
            break;
        case "disk":
            RunJob("SMART-lectura", delegate { return AuditCommands.PowerShell(StorageAudit.Command, 18000); });
            break;
        case "ram":
            RunJob("ram-muestra", delegate { return AdvancedChecks.MemoryProbe(delegate { return cancel; }); });
            break;
        case "cpu":
            CpuLoad();
            break;
        case "gpu":
            OpenTest(new GpuLoadForm());
            break;
        case "keyboard":
            OpenTest(new KeyboardTestForm());
            break;
        case "mouse":
        case "touchpad":
            OpenTest(new PointerTestForm(false) { Text = "Prueba de " + component.Name });
            break;
        case "touch":
            OpenTest(new PointerTestForm(true));
            break;
        case "screen":
            OpenTest(new PixelTestForm());
            break;
        case "camera":
            OpenTest(new WebcamTestForm());
            break;
        case "microphone":
            OpenTest(new MicrophoneTestForm());
            break;
        case "audio":
            try
            {
                byte[][] waves = AdvancedVoice.Create();
                OpenTest(new AudioTestForm(waves[0], waves[1]));
            }
            catch (Exception ex)
            {
                AuditTestLog.Write("audio", "No se pudo preparar audio", ex);
                StoreOutput(active, "Audio no disponible: " + ex.Message);
            }
            break;
        case "wifi":
            OpenTest(new WirelessTestForm(true));
            break;
        case "bluetooth":
            OpenTest(new WirelessTestForm(false));
            break;
        case "ports":
            OpenPorts();
            break;
        case "battery":
            OpenTest(new LivePowerTestForm(snapshot.Optional.Battery == true));
            break;
        case "security":
            RunJob("seguridad", SecurityReadout);
            break;
        default:
            running.Text = "Revisa los datos y realiza la inspección física necesaria. Pulsa ✓ o ✕ para avanzar.";
            break;
        }
    }
    private void SelectCheck()
    {
        advancing = false;
        approve.Enabled = reject.Enabled = !busy;
        int selected = choices.SelectedIndex - 1;
        int i = selected < 0 ? -1 : components[selected].Test;
        if (i < 0)
        {
            approve.Enabled = reject.Enabled = false;
            QueueLayout();
            active = null;
            work.Visible = false;
            footer.Visible = false;
            overview.Visible = true;
            overview.BringToFront();
            running.Text =
                "Resumen recibido al abrir. Cierra y vuelve a abrir para incorporar cambios de la pantalla principal.";
            return;
        }
        overview.Visible = false;
        work.Visible = true;
        footer.Visible = true;
        work.BringToFront();
        work.AutoScrollPosition = Point.Empty;
        active = components[selected].Name;
        running.Text = "Desplázate para ver todos los apartados · Ampliar abre su contenido completo.";
        areaTitle.Text = (selected + 1).ToString("00") + "  ·  " + active;
        guide.Text = i < Guidance.Length ? Guidance[i]
                                         : "Comprueba los datos de arranque publicados. POST y checksum no se " +
                                               "suponen correctos por ejecutar la aplicación.";
        ShowComponentData(components[selected]);
        details.Text = outputs.ContainsKey(active) ? outputs[active]
                                                   : "Todavía no se ha ejecutado una prueba en esta área. Elige una " +
                                                         "acción arriba. La valoración del técnico es independiente.";
        switching = true;
        result.SelectedItem = results.ContainsKey(active) ? results[active] : "PENDIENTE";
        note.Text = notes.ContainsKey(active) ? notes[active] : "";
        switching = false;
        foreach (Control old in CopyControls(actions))
            old.Dispose();
        actions.Controls.Clear();
        ComponentSpec current = components[selected];
        if (current.Key != "gpu")
            AddAction("Actualizar información", delegate {
                componentData.Remove(current.Key);
                ShowComponentData(current);
            });
        switch (i)
        {
        case 18:
            AddAction("Comprobar arranque", delegate { RunJob("arranque", ComponentSummary.InitialChecks); });
            break;
        case 0:
            AddAction("SMART / fiabilidad", delegate {
                RunJob("SMART", delegate { return AuditCommands.PowerShell(StorageAudit.Command, 18000); });
            });
                AddAction("Escritura/lectura temporal",delegate{using(FolderBrowserDialog dialog=new FolderBrowserDialog()){dialog.Description="Selecciona una carpeta DEL DISCO a comprobar (64 MiB temporales)";if(dialog.ShowDialog(this)==DialogResult.OK){
                string folder = dialog.SelectedPath;
                RunJob("archivo-disco",
                       delegate { return AdvancedChecks.FileProbe(folder, delegate { return cancel; }); });}
        }
    });
    break;
case 1:
    AddAction("Muestra RAM 32 MiB", delegate {
        RunJob("ram-muestra", delegate { return AdvancedChecks.MemoryProbe(delegate { return cancel; }); });
    });
    AddAction("Diagnóstico memoria Windows", delegate {
        AuditCommands.Open("mdsched.exe");
        AuditTestLog.Write("RAM", "Abierto diagnóstico de Windows; el técnico decide el reinicio en su ventana.");
    });
    break;
case 2:
    AddAction("Identificar CPU", delegate {
        RunJob("cpu-datos", delegate {
            return AuditCommands.PowerShell(
                "Get-CimInstance Win32_Processor | Format-List " +
                    "Name,Manufacturer,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed | Out-String",
                12000);
        });
    });
    AddAction("CPU 30 s", CpuLoad);
    AddAction("Temperaturas disponibles", delegate { RunJob("temperaturas", AdvancedChecks.ThermalReadout); });
    break;
case 3:
    AddAction("Esfuerzo / rendimiento · 30 s", delegate { OpenTest(new GpuLoadForm()); });
    AddAction("Patrón visual", delegate { OpenTest(new GpuVisualForm()); });
    break;
case 4:
    AddAction("Grabar / reproducir", delegate { OpenTest(new MicrophoneTestForm()); });
    break;
case 5:
    AddAction("Probar ratón / touchpad",
              delegate { OpenTest(new PointerTestForm(false) { Text = "Prueba de " + current.Name }); });
    AddAction("Gestos / touchpad Windows", delegate { AuditCommands.Open("ms-settings:devices-touchpad"); });
    break;
case 6:
    AddAction("Cuadrícula táctil", delegate { OpenTest(new PointerTestForm(true)); });
    AddAction("Prueba de colores", delegate { OpenTest(new PixelTestForm()); });
    break;
case 7:
    AddAction("Probar puertos", OpenPorts);
    break;
case 8:
    AddAction("Prueba de alimentación",
              delegate { OpenTest(new LivePowerTestForm(snapshot.Optional.Battery == true)); });
    AddAction("Estado alimentación", delegate {
        RunJob("bateria-cargador", delegate {
            PowerStatus p = SystemInformation.PowerStatus;
            if (snapshot.Optional.Battery != true)
                return "Entrada CA publicada: " + p.PowerLineStatus +
                       ". Sin batería: comprueba fuente, cable y estabilidad; desconecta sólo con el equipo apagado.";
            return "Red eléctrica: " + p.PowerLineStatus + " | Batería: " + p.BatteryChargeStatus + " | Carga: " +
                   (p.BatteryLifePercent >= 0 && p.BatteryLifePercent <= 1
                        ? (p.BatteryLifePercent * 100).ToString("0") + " %"
                        : "N/D") +
                   "\r\nRepite tras desconectar/conectar el cargador. No es una prueba de autonomía.";
        });
    });
    AddAction("Energía Windows", delegate { AuditCommands.Open("ms-settings:powersleep"); });
    break;
case 9:
    AddAction("Comprobar Wi-Fi", delegate { OpenTest(new WirelessTestForm(true)); });
    break;
case 10:
    AddAction("Comprobar Bluetooth", delegate { OpenTest(new WirelessTestForm(false)); });
    break;
case 11:
    AddAction("Teclado / Fn", delegate { OpenTest(new KeyboardTestForm()); });
    AddAction("Brillo / pantalla", delegate { AuditCommands.Open("ms-settings:display"); });
    AddAction("Opciones de energía", delegate { AuditCommands.Open("powercfg.cpl"); });
    break;
case 12:
    AddAction("Consultar seguridad local", delegate { RunJob("seguridad", SecurityReadout); });
    break;
case 13:
    AddAction("Inventario y carcasa", delegate { OpenTest(new InventoryForm()); });
    break;
case 14:
    AddAction("Inventario completo", delegate { OpenTest(new InventoryForm()); });
    AddAction("Activación Windows", delegate { AuditCommands.Open("ms-settings:activation"); });
    AddAction("Consultar seguridad", delegate { RunJob("seguridad", SecurityReadout); });
    break;
case 15:
    AddAction("Colores / píxeles", delegate { OpenTest(new PixelTestForm()); });
    AddAction("Resolución / brillo", delegate { AuditCommands.Open("ms-settings:display"); });
    AddAction("Táctil / lápiz", delegate { OpenTest(new PointerTestForm(true)); });
    break;
case 16:
    AddAction("Vista en directo", delegate { OpenTest(new WebcamTestForm()); });
    AddAction("Permisos cámara", delegate { AuditCommands.Open("ms-settings:privacy-webcam"); });
    break;
case 17:
    AddAction("Teclado virtual", delegate { OpenTest(new KeyboardTestForm()); });
    AddAction("Canales derecho/izquierdo", delegate {
        byte[][] waves = AdvancedVoice.Create();
        OpenTest(new AudioTestForm(waves[0], waves[1]));
    });
    AddAction("Micrófono", delegate { OpenTest(new MicrophoneTestForm()); });
    AddAction("Salida de sonido", delegate { AuditCommands.Open("ms-settings:sound"); });
    break;
}
if (current.Key == "keyboard" || current.Key == "audio" || current.Key == "screen" || current.Key == "windows" ||
    current.Key == "board")
{
    foreach (Control button in CopyControls(actions))
    {
        bool remove =
            current.Key == "keyboard" &&
                (button.Text.Contains("Canales") || button.Text == "Micrófono" || button.Text.Contains("Salida")) ||
            current.Key == "audio" && (button.Text.Contains("Teclado") || button.Text == "Micrófono") ||
            current.Key == "screen" && button.Text.Contains("Táctil") ||
            current.Key == "windows" && button.Text.Contains("seguridad") ||
            current.Key == "board" && button.Text != "Actualizar información" && !button.Text.Contains("Inventario");
        if (remove)
            button.Dispose();
    }
}
if (current.Key == "keyboard")
    guide.Text =
        "Identificación y propiedades del teclado. Prueba todas las teclas, caracteres, Fn, volumen y " +
        "retroiluminación; usa cada teclado físico conectado. Las teclas Fn pueden no producir eventos Windows.";
if (current.Key == "audio")
    guide.Text = "Escucha canal derecho e izquierdo en su lado. Selecciona la salida de audio en Windows. El " +
                 "micrófono se comprueba en su apartado independiente.";
if (current.Key == "battery" && snapshot.Optional.Battery != true)
    guide.Text = "Comprueba fuente externa, cable, conector y estabilidad. Sin batería, la desconexión se realiza " +
                 "con el equipo apagado. Windows puede no publicar modelo, SN o potencia de la fuente.";
if (current.Key == "charger")
    guide.Text = "Conecta/desconecta el cargador y comprueba alimentación y carga real. Modelo, SN y potencia sólo " +
                 "se muestran si el hardware los publica; el estado de la batería no identifica el cargador.";
if (current.Key == "board")
    guide.Text = "Revisa fabricante, modelo, SN y firmware de la placa, y comprueba estabilidad y conectores. Una " +
                 "carga de CPU aislada no certifica toda la placa.";
if (current.Key == "keyboard")
    AddAction("Fn / retroiluminación", delegate {
        StoreOutput(active, "Comprueba físicamente Fn, volumen y retroiluminación. Algunas teclas Fn no producen " +
                                "eventos en Windows. Registra la valoración del teclado.");
    });
if (current.Key == "board")
    AddAction("Estabilidad / placa", CpuLoad);
QueueLayout();
if (current.Key == "mouse" || current.Key == "touchpad")
{
    foreach (Control button in CopyControls(actions))
        if (button.Text.Contains("ratón / touchpad"))
            button.Text = current.Key == "mouse" ? "Probar ratón" : "Probar touchpad";
}
QueueAutomatic();
}
private void ShowComponentData(ComponentSpec component)
{
    if (LayoutTestMode)
    {
        dataBox.Text = "Datos simulados para validar distribución.\r\n" + new string('X', 300);
        QueueLayout();
        return;
    }
    AuditContextSection[] related = snapshot.Select(ComponentInfo.ContextKeys(component.Key));
    dataBox.Clear();
    if (componentData.ContainsKey(component.Key))
    {
        dataBox.AppendText(componentData[component.Key]);
        ColourSummary();
        ColourVerifiedPorts();
        dataBox.SelectionStart = 0;
        dataBox.ScrollToCaret();
        return;
    }
    dataBox.AppendText("\r\nConsultando identificación y propiedades del componente…");
    if (componentLoading.Contains(component.Key))
        return;
    componentLoading.Add(component.Key);
    Thread reader = new Thread(delegate() {
        string text;
        try
        {
            text = ComponentSummary.Read(component.Key, snapshot, delegate { return closing; });
        }
        catch (Exception ex)
        {
            text = "ERROR / N/D: " + ex.Message;
            AuditTestLog.Write("componente-" + component.Key, "No se pudo completar identificación", ex);
        }
        Ui(delegate {
            componentLoading.Remove(component.Key);
            componentData[component.Key] = text;
            if (active == component.Name)
                ShowComponentData(component);
        });
    });
    reader.IsBackground = true;
    reader.Start();
}
private void ShowTechnicalDetails()
{
    if (choices.SelectedIndex < 1)
        return;
    string key = components[choices.SelectedIndex - 1].Key;
    using (AuditTestForm dialog = new AuditTestForm("Detalles técnicos · " + active))
    {
        dialog.Size = new Size(1000, 720);
        RichTextBox text = new RichTextBox { Dock = DockStyle.Fill,
                                             ReadOnly = true,
                                             Text = "Leyendo propiedades completas…",
                                             BackColor = CardColor,
                                             ForeColor = Color.WhiteSmoke,
                                             Font = new Font("Segoe UI", 11) };
        dialog.Controls.Add(text);
        dialog.Shown += delegate
        {
            Thread reader = new Thread(delegate() {
                string value = ComponentInfo.Read(key, delegate { return dialog.IsDisposed; });
                if (!dialog.IsDisposed && dialog.IsHandleCreated)
                    try
                    {
                        dialog.BeginInvoke((Action)delegate {
                            if (!dialog.IsDisposed)
                                text.Text = value;
                        });
                    }
                    catch (InvalidOperationException)
                    {
                    }
            });
            reader.IsBackground = true;
            reader.Start();
        };
        dialog.ShowDialog(this);
    }
}
private void ColourSummary()
{
    int start = 0;
    foreach (string line in dataBox.Text.Split('\n'))
    {
        if (line.Contains("✓") || line.Contains("ALERTA"))
        {
            dataBox.Select(start, line.Length);
            dataBox.SelectionColor = line.Contains("ALERTA") ? Color.Orange : Color.LightGreen;
        }
        start += line.Length + 1;
    }
    dataBox.Select(0, 0);
}
private void ColourVerifiedPorts()
{
    if (active != "Puertos / conectores")
        return;
    foreach (AuditPort port in portState.Ports)
    {
        int start = dataBox.Text.IndexOf((port.Verified ? "✓ " : "○ ") +
                                             (port.Verified ? (port.Display ?? port.Kind) : port.Kind) + " |",
                                         StringComparison.Ordinal);
        if (start < 0)
            continue;
        int end = dataBox.Text.IndexOf('\n', start);
        dataBox.Select(start, (end < 0 ? dataBox.Text.Length : end) - start);
        dataBox.SelectionColor = port.Verified ? Color.LightGreen : Color.WhiteSmoke;
    }
    dataBox.Select(0, 0);
}
private void PortsChanged()
{
    Ui(delegate {
        if (portState.Verdict != null)
            results["Puertos / conectores"] = portState.Verdict;
        else if (portState.Complete)
            results["Puertos / conectores"] = "✓ Conexiones comprobadas";
        else if (results.ContainsKey("Puertos / conectores") &&
                 results["Puertos / conectores"] == "✓ Conexiones comprobadas")
            results.Remove("Puertos / conectores");
        componentData.Remove("ports");
        UpdateProgress();
        if (active == "Puertos / conectores")
            ShowComponentData(components[LocalIndex("ports")]);
    });
}
private void SaveResult()
{
    if (advancing || busy)
        return;
    string state = Convert.ToString(result.SelectedItem);
    if (!AdvancedChecks.ValidResult(state))
    {
        MessageBox.Show(this, "Selecciona una valoración; PENDIENTE no equivale a una prueba realizada.",
                        "Auditoría avanzada");
        return;
    }
    results[active] = state;
    notes[active] = note.Text;
    UpdateProgress();
    AuditTestLog.Write("valoracion-manual", "Prueba=" + active + "; resultado=" + state +
                                                "; observación=" + note.Text.Replace("\r", " ").Replace("\n", " "));
    running.Text = "Valoración manual registrada: " + active + " · " + state;
    if (guided && !modalOpen)
    {
        advancing = true;
        approve.Enabled = reject.Enabled = false;
        string rated = active;
        BeginInvoke((Action)delegate {
            if (closing || !guided || active != rated)
            {
                advancing = false;
                approve.Enabled = reject.Enabled = !busy;
                return;
            }
            if (choices.SelectedIndex < components.Length)
                choices.SelectedIndex++;
            else
            {
                guided = false;
                pause.Text = "Continuar";
                choices.SelectedIndex = 0;
                running.Text = "Recorrido finalizado · revisa las valoraciones e incidencias.";
            }
        });
    }
}
private void StoreOutput(string category, string text)
{
    string prior = outputs.ContainsKey(category) ? outputs[category] + "\r\n\r\n" : "";
    outputs[category] = prior + DateTime.Now.ToString("HH:mm:ss") + "\r\n" + text;
    if (active == category)
        details.Text = outputs[category];
}
private void Ui(Action action)
{
    if (!closing && IsHandleCreated)
        try
        {
            BeginInvoke((Action)delegate {
                if (!closing && !IsDisposed)
                    action();
            });
        }
        catch (InvalidOperationException)
        {
        }
}
private void RunJob(string stage, Func<string> job)
{
    if (busy)
    {
        MessageBox.Show(this, "Hay una prueba en curso. Espera o pulsa Cancelar prueba.");
        return;
    }
    cancel = false;
    busy = true;
    choices.Enabled = false;
    approve.Enabled = reject.Enabled = false;
    string name = active;
    running.Text = "Ejecutando " + stage + "…";
    Thread worker = new Thread(delegate() {
        try
        {
            AuditTestLog.Write("avanzada-" + stage, "Inicio solicitado por técnico.");
            string text = job();
            Ui(delegate {
                StoreOutput(name, text);
                running.Text =
                    cancel ? "Prueba cancelada." : "Consulta terminada; revisa el resultado y registra tu valoración.";
            });
            AuditTestLog.Write("avanzada-" + stage,
                               cancel ? "Cancelada por técnico."
                                      : "Finalizada; resultado técnico en pantalla, pendiente de valoración manual.");
        }
        catch (Exception ex)
        {
            AuditTestLog.Write("avanzada-" + stage, "Fallo de prueba", ex);
            Ui(delegate {
                StoreOutput(name, "ERROR: " + ex.Message);
                running.Text = "Incidencia. Consulta el log del equipo.";
            });
        }
        finally
        {
            Ui(delegate {
                busy = false;
                choices.Enabled = true;
                approve.Enabled = reject.Enabled = true;
                if (closeAfterJob)
                    Close();
            });
        }
    });
    worker.IsBackground = true;
    worker.Start();
}
private void CpuLoad()
{
    RunJob("cpu", delegate {
        int count = Math.Max(1, Math.Min(4, Environment.ProcessorCount));
        Thread[] workers = new Thread[count];
        Stopwatch clock = Stopwatch.StartNew();
        for (int i = 0; i < count; i++)
        {
            workers[i] = new Thread(delegate() {
                double value = 1;
                while (!cancel && clock.Elapsed.TotalSeconds < 30)
                {
                    Stopwatch slice = Stopwatch.StartNew();
                    while (!cancel && slice.ElapsedMilliseconds < 40)
                    {
                        for (int k = 1; k < 5000; k++)
                            value = Math.Sqrt(value + k);
                    }
                    Thread.Sleep(40);
                }
                GC.KeepAlive(value);
            });
            workers[i].IsBackground = true;
            workers[i].Start();
        }
        foreach (Thread worker in workers)
            worker.Join();
        return cancel ? "Carga cancelada."
                      : "Carga acotada finalizada sin excepción del proceso. Revisa ventilador, temperatura y " +
                            "estabilidad. No certifica ausencia de errores de CPU ni regula temperatura: detén la " +
                            "prueba " + "si observas anomalías.";
    });
}
private string SecurityReadout()
{
    return AuditCommands.PowerShell(@"
'INFORME LOCAL: no certifica ausencia de Autopilot en nube.'
try { Get-Tpm -ErrorAction Stop | Select-Object TpmPresent,TpmReady,TpmEnabled | Format-List | Out-String } catch { 'TPM N/D: '+$_.Exception.Message }
try { 'Secure Boot: '+(Confirm-SecureBootUEFI -ErrorAction Stop) } catch { 'Secure Boot N/D: '+$_.Exception.Message }
& dsregcmd.exe /status
if ($LASTEXITCODE -ne 0) { 'dsregcmd N/D: código '+$LASTEXITCODE }
$path='HKLM:\SOFTWARE\Microsoft\Enrollments'
try { $entries=@(Get-ChildItem $path -ErrorAction Stop | ForEach-Object { Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue } | Where-Object { $_.ProviderID -or $_.EnrollmentType }); 'Entradas locales de inscripción (pueden ser residuales): '+$entries.Count } catch { 'Inscripciones locales N/D: '+$_.Exception.Message }
'AD/Azure AD/inscripciones son señales locales; no se hace consulta ni inscripción en Autopilot.'",
                                    20000);
}
}

// On-demand voice synthesis via the installed Windows assembly. No voice DLL needed at panel startup.
public static class AdvancedVoice
{
    public static byte[][] Create()
    {
        System.Reflection.Assembly speech = System.Reflection.Assembly.Load(
            "System.Speech, Version=4.0.0.0, Culture=neutral, PublicKeyToken=31bf3856ad364e35");
        Type synthType = speech.GetType("System.Speech.Synthesis.SpeechSynthesizer", true);
        object synth = Activator.CreateInstance(synthType);
        try
        {
            Type formatType = speech.GetType("System.Speech.AudioFormat.SpeechAudioFormatInfo", true);
            Type bits = speech.GetType("System.Speech.AudioFormat.AudioBitsPerSample", true),
                 channel = speech.GetType("System.Speech.AudioFormat.AudioChannel", true);
            object format = Activator.CreateInstance(
                formatType, new object[] { 22050, Enum.ToObject(bits, 16), Enum.ToObject(channel, 1) });
            System.Collections.IEnumerable voices =
                (System.Collections.IEnumerable)synthType.GetMethod("GetInstalledVoices", Type.EmptyTypes)
                    .Invoke(synth, null);
            bool spanish = false;
            foreach (object voice in voices)
            {
                if (!(bool)voice.GetType().GetProperty("Enabled").GetValue(voice, null))
                    continue;
                object info = voice.GetType().GetProperty("VoiceInfo").GetValue(voice, null);
                System.Globalization.CultureInfo culture =
                    (System.Globalization.CultureInfo)info.GetType().GetProperty("Culture").GetValue(info, null);
                if (culture.TwoLetterISOLanguageName == "es")
                {
                    synthType.GetMethod("SelectVoice", new Type[] { typeof(string) })
                        .Invoke(synth, new object[] { info.GetType().GetProperty("Name").GetValue(info, null) });
                    spanish = true;
                    break;
                }
            }
            if (!spanish)
                AuditTestLog.Write("audio", "No hay voz española; se utiliza la voz disponible de Windows.");
            byte[][] result = new byte[2][];
            string[] phrases = { "canal derecho", "canal izquierdo" };
            for (int i = 0; i < 2; i++)
                using (MemoryStream stream = new MemoryStream())
                {
                    synthType.GetMethod("SetOutputToAudioStream", new Type[] { typeof(Stream), formatType })
                        .Invoke(synth, new object[] { stream, format });
                    synthType.GetMethod("Speak", new Type[] { typeof(string) })
                        .Invoke(synth, new object[] { phrases[i] });
                    synthType.GetMethod("SetOutputToNull", Type.EmptyTypes).Invoke(synth, null);
                    result[i] = ChannelAudio.CreateWave(stream.ToArray(), i == 0);
                }
            return result;
        }
        catch (System.Reflection.TargetInvocationException ex)
        {
            throw ex.InnerException ?? ex;
        }
        finally
        {
            ((IDisposable)synth).Dispose();
        }
    }
}

public sealed class LivePowerTestForm : AuditTestForm
{
    private readonly Label info =
        new Label { Dock = DockStyle.Fill, Padding = new Padding(18), Font = new Font("Segoe UI", 16, FontStyle.Bold) };
    private readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
    private PowerLineStatus last = PowerLineStatus.Unknown;
    private int changes;
    private readonly bool hasBattery;
    public LivePowerTestForm(bool battery = true)
        : base(battery ? "Batería y cargador · prueba en directo" : "Cargador / alimentación externa")
    {
        hasBattery = battery;
        Size = new Size(850, 420);
        Controls.Add(info);
        timer.Interval = 1000;
        timer.Tick += delegate
        {
            RefreshState();
        };
        Shown += delegate
        {
            RefreshState();
            timer.Start();
        };
        FormClosed += delegate
        {
            timer.Dispose();
            AuditTestLog.Write("bateria-cargador",
                               "Cambios de alimentación observados=" + changes + "; requiere valoración del técnico");
        };
    }
    private void RefreshState()
    {
        PowerStatus power = SystemInformation.PowerStatus;
        if (last != PowerLineStatus.Unknown && power.PowerLineStatus != last)
            changes++;
        last = power.PowerLineStatus;
        if (!hasBattery)
        {
            info.Text = "Comprueba fuente externa, cable, conector y estabilidad de alimentación.\r\n\r\nSin " +
                        "batería: desconecta sólo con el equipo apagado.\r\n\r\nEntrada CA publicada por Windows: " +
                        power.PowerLineStatus +
                        "\r\nModelo, SN y potencia del adaptador: sólo si los publica el hardware.";
            return;
        }
        info.Text = "Conecta y desconecta el cargador. Comprueba que el equipo sigue funcionando y que cambia su " +
                    "estado.\r\n\r\nAlimentación: " + power.PowerLineStatus +
                    "\r\nBatería: " + power.BatteryChargeStatus + "\r\nCarga: " +
                    (power.BatteryLifePercent >= 0 && power.BatteryLifePercent <= 1
                         ? (power.BatteryLifePercent * 100).ToString("0") + " %"
                         : "No publicada") +
                    "\r\nCambios observados: " + changes;
    }
}
