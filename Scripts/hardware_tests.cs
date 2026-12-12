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

public static class AuditTestLog
{
    public static string PathName, Session;
    public static void Write(string stage, string message, Exception error = null)
    {
        if (String.IsNullOrEmpty(PathName))
            return;
        string line = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss.fff") + " session=" + Session + " stage=" + stage +
                      " | " + message;
        if (error != null)
            line +=
                " | " + error.GetType().Name + " | " + error.Message + " | HRESULT=0x" + error.HResult.ToString("X8");
        if (error is System.ComponentModel.Win32Exception)
            line += " | Win32=" + ((System.ComponentModel.Win32Exception)error).NativeErrorCode;
        line = Regex.Replace(line, @"(?i)\b[A-Z0-9]{5}(-[A-Z0-9]{5}){4}\b", "[CLAVE OCULTA]");
        bool held = false;
        using (Mutex mutex = new Mutex(false, "SegundaAuditoriaDiagnosticLog"))
        {
            try
            {
                try
                {
                    held = mutex.WaitOne(2000);
                }
                catch (AbandonedMutexException)
                {
                    held = true;
                }
                if (!held)
                    return;
                using (FileStream file = new FileStream(
                           PathName, FileMode.Append, FileAccess.Write,
                           FileShare.ReadWrite)) using (StreamWriter writer =
                                                            new StreamWriter(file, new UTF8Encoding(false)))
                    writer.WriteLine(line);
            }
            catch
            {
            }
            finally
            {
                if (held)
                    mutex.ReleaseMutex();
            }
        }
    }
}
public static class ChannelAudio
{
    public static byte[] CreateWave(byte[] mono, bool right)
    {
        if (mono == null || mono.Length == 0 || mono.Length % 2 != 0)
            throw new ArgumentException("PCM mono de 16 bits no válido.");
        using (MemoryStream stream = new MemoryStream()) using (BinaryWriter writer = new BinaryWriter(stream))
        {
            writer.Write(Encoding.ASCII.GetBytes("RIFF"));
            writer.Write(36 + mono.Length * 2);
            writer.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
            writer.Write(16);
            writer.Write((short)1);
            writer.Write((short)2);
            writer.Write(22050);
            writer.Write(88200);
            writer.Write((short)4);
            writer.Write((short)16);
            writer.Write(Encoding.ASCII.GetBytes("data"));
            writer.Write(mono.Length * 2);
            for (int i = 0; i < mono.Length; i += 2)
            {
                short sample = BitConverter.ToInt16(mono, i);
                writer.Write(right ? (short)0 : sample);
                writer.Write(right ? sample : (short)0);
            }
            return stream.ToArray();
        }
    }
}
public class AuditTestForm : Form
{
    public AuditTestForm(string title)
    {
        Text = title;
        BackColor = Color.FromArgb(16, 26, 40);
        ForeColor = Color.WhiteSmoke;
        Font = new Font("Segoe UI", 12);
        Size = new Size(780, 520);
        MinimumSize = new Size(420, 300);
        StartPosition = FormStartPosition.CenterScreen;
    }
    protected Button ActionButton(string text, Action action)
    {
        Button button = new Button();
        button.Text = text;
        button.AutoSize = true;
        button.Height = 38;
        button.FlatStyle = FlatStyle.Flat;
        button.Margin = new Padding(8);
        button.BackColor = Color.FromArgb(32, 55, 72);
        button.Click += delegate
        {
            try
            {
                action();
            }
            catch (Exception ex)
            {
                AuditTestLog.Write(Text, text, ex);
                MessageBox.Show(this, ex.Message, Text);
            }
        };
        return button;
    }
    protected void OpenSettings(string uri)
    {
        Process.Start(new ProcessStartInfo(uri) { UseShellExecute = true });
    }
}
// Pure colour progression shared by the renderer and regression checks.
public static class PixelPattern
{
    public static readonly int[] Colors = { unchecked((int)0xff000000), unchecked((int)0xffffffff),
                                            unchecked((int)0xffff0000), unchecked((int)0xff00ff00),
                                            unchecked((int)0xff0000ff) };
    public static int Next(int index)
    {
        return (index + 1) % Colors.Length;
    }
    public static int Interpolate(int from, int to, double elapsedMs)
    {
        double t = Math.Max(0, Math.Min(1, elapsedMs / 500.0));
        int value = unchecked((int)0xff000000);
        foreach (int shift in new int[] { 16, 8, 0 })
        {
            int a = (from >> shift) & 255, b = (to >> shift) & 255;
            value |= ((int)(a + (b - a) * t)) << shift;
        }
        return value;
    }
}
public class PixelTestForm : Form, IMessageFilter
{
    private int index;
    private int from = PixelPattern.Colors[0], target = PixelPattern.Colors[0], current = PixelPattern.Colors[0];
    private readonly Stopwatch watch = new Stopwatch();
    private readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
    private bool cursorHidden, filterInstalled, help = true;
    public PixelTestForm()
    {
        Text = "Prueba de pantalla · Tecla o clic: color · Esc: volver";
        FormBorderStyle = FormBorderStyle.None;
        StartPosition = FormStartPosition.Manual;
        Bounds = Screen.FromPoint(Cursor.Position).Bounds;
        TopMost = true;
        BackColor = Color.Black;
        DoubleBuffered = true;
        KeyPreview = true;
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer,
                 true);
        timer.Interval = 16;
        timer.Tick += delegate
        {
            current = PixelPattern.Interpolate(from, target, watch.Elapsed.TotalMilliseconds);
            Invalidate();
            if (watch.Elapsed.TotalMilliseconds >= 500)
            {
                current = target;
                timer.Stop();
                watch.Stop();
                Invalidate();
                AuditTestLog.Write("pantalla", "Color aplicado: " + Color.FromArgb(current).Name);
            }
        };
        MouseDown += delegate(object sender, MouseEventArgs e)
        {
            if (e.Button == MouseButtons.Left)
            {
                Activate();
                Focus();
                Advance();
            }
            else if (e.Button == MouseButtons.Right)
                Close();
        };
        Activated += delegate
        {
            HidePointer();
        };
        Deactivate += delegate
        {
            ShowPointer();
        };
        Shown += delegate
        {
            Application.AddMessageFilter(this);
            filterInstalled = true;
            // Focus the test after the modal/standalone window has finished opening.
            BeginInvoke((Action)delegate {
                if (IsDisposed || Disposing)
                    return;
                Activate();
                Focus();
                BringToFront();
                HidePointer();
                Invalidate();
            });
            AuditTestLog.Write("pantalla", "Prueba visual abierta; tecla o clic avanza, Esc/clic derecho vuelve. No " +
                                           "es detección automática de píxeles.");
        };
        FormClosed += delegate
        {
            if (filterInstalled)
            {
                Application.RemoveMessageFilter(this);
                filterInstalled = false;
            }
            timer.Dispose();
            ShowPointer();
            AuditTestLog.Write("pantalla", "Prueba visual cerrada; filtro de teclado retirado.");
        };
    }
    private void HidePointer()
    {
        if (ManualTestVerdict.ControlsVisible)
            return;
        if (!cursorHidden)
        {
            Cursor.Hide();
            cursorHidden = true;
        }
    }
    private void ShowPointer()
    {
        if (cursorHidden)
        {
            Cursor.Show();
            cursorHidden = false;
        }
    }
    private void Advance()
    {
        help = false;
        from = current;
        index = PixelPattern.Next(index);
        target = PixelPattern.Colors[index];
        watch.Restart();
        timer.Start();
        Invalidate();
        AuditTestLog.Write("pantalla", "Cambio solicitado: " + Color.FromArgb(target).Name + "; transición=500ms");
    }
    // Local to this application's message loop, and only while this test has focus.
    // Capturing before WinForms key preprocessing also handles Tab/arrows on an empty Form.
    public bool PreFilterMessage(ref Message message)
    {
        if (IsDisposed || !Visible || (Form.ActiveForm != this && !ContainsFocus))
            return false;
        if (message.Msg != 0x0100 && message.Msg != 0x0104)
            return false; // KEYDOWN / SYSKEYDOWN
        Keys key = (Keys)((int)message.WParam) & Keys.KeyCode;
        if (key == Keys.Escape)
        {
            Close();
            return true;
        }
        // Bit 30 distinguishes a new press from Windows auto-repeat; no key-up dependency.
        if ((((long)message.LParam) & (1L << 30)) == 0)
            Advance();
        return true;
    }
    protected override void OnPaintBackground(PaintEventArgs e)
    {
        e.Graphics.Clear(Color.FromArgb(current));
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        e.Graphics.Clear(Color.FromArgb(current));
        if (help)
            using (Font hint = new Font("Segoe UI", 14, FontStyle.Bold))
            {
                Rectangle area =
                    new Rectangle(16, Math.Max(16, ClientSize.Height - 100), Math.Max(1, ClientSize.Width - 32), 80);
                TextRenderer.DrawText(e.Graphics,
                                      "PRUEBA DE PANTALLA\r\nPulsa una tecla o haz clic para cambiar de color · ESC " +
                                      "/ clic derecho: volver",
                                      hint, area, Color.White,
                                      TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter |
                                          TextFormatFlags.WordBreak);
            }
        base.OnPaint(e);
    }
}
public class AudioTestForm : AuditTestForm
{
    private readonly AudioTestLevels levels = new AudioTestLevels(false);
    private readonly byte[] right, left;
    private readonly Label status = new Label();
    private volatile bool running, closing;
    private readonly object gate = new object();
    private SoundPlayer player;
    public AudioTestForm(byte[] r, byte[] l) : base("Prueba de audio estéreo")
    {
        right = r;
        left = l;
        Size = new Size(630, 290);
        Label info = new Label {
            Dock = DockStyle.Top, Height = 95, Padding = new Padding(12),
            Text = "Se utiliza la salida predeterminada de Windows.\nEscucha ambos lados. Desactiva Audio mono en " +
                   "Accesibilidad si está habilitado.\nEsta prueba requiere confirmación del técnico."
        };
        status.Dock = DockStyle.Fill;
        status.Padding = new Padding(12);
        FlowLayoutPanel buttons = new FlowLayoutPanel { Dock = DockStyle.Bottom, Height = 60 };
        buttons.Controls.Add(ActionButton("Repetir", Play));
        buttons.Controls.Add(ActionButton("Salida de audio", delegate { OpenSettings("ms-settings:sound"); }));
        Controls.Add(status);
        Controls.Add(info);
        Controls.Add(buttons);
        Shown += delegate
        {
            try
            {
                levels.Maximize();
                Play();
            }
            catch (Exception ex)
            {
                status.Text = "No se pudo preparar volumen: " + ex.Message;
            }
        };
        FormClosed += delegate
        {
            levels.Dispose();
        };
        FormClosing += delegate { lock (gate) { closing = true;
        if (player != null)
            player.Stop();
    }
};
}
private void SetStatus(string text)
{
    if (!IsDisposed && IsHandleCreated)
        try
        {
            BeginInvoke((Action)delegate { status.Text = text; });
        }
        catch (InvalidOperationException)
        {
        }
}
private void Play()
{
    if (running)
        return;
    levels.Maximize();
    running = true;
    Thread thread = new Thread(delegate() {
        try
        {
            byte[][] waves = { right, left };
            string[] labels = { "Canal derecho", "Canal izquierdo" };
            for (int i = 0; i < 2; i++)
            {
                lock (gate)
                {
                    if (closing)
                        return;
                }
                SetStatus(labels[i]);
                using (MemoryStream stream = new MemoryStream(waves[i])) using (SoundPlayer sound =
                                                                                    new SoundPlayer(stream))
                {
                    lock (gate)
                    {
                        if (closing)
                            return;
                        player = sound;
                    }
                    sound.PlaySync();
                    lock (gate)
                    {
                        player = null;
                    }
                }
                Thread.Sleep(400);
            }
            SetStatus("Reproducción finalizada · Confirma que has oído cada canal en su lado.");
            AuditTestLog.Write("audio", "Reproducción estéreo finalizada; pendiente de valoración humana.");
        }
        catch (Exception ex)
        {
            SetStatus("Error de reproducción. Consulta el log.");
            AuditTestLog.Write("audio", "Fallo de reproducción", ex);
        }
        finally
        {
            running = false;
        }
    });
    thread.IsBackground = true;
    thread.Start();
}
}
// The vtable declarations below include only the leading methods used here.
[ComImport, Guid("29840822-5B84-11D0-BD3B-00A0C911CE86"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICameraEnum
{
    [PreserveSig]
    int CreateClassEnumerator(ref Guid category, out IEnumMoniker enumerator, int flags);
}
[ComImport, Guid("55272A00-42CB-11CE-8135-00AA004BB851"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICameraBag
{
    [PreserveSig]
    int Read([MarshalAs(UnmanagedType.LPWStr)] string name, [MarshalAs(UnmanagedType.Struct)] out object value,
             IntPtr error);
    [PreserveSig]
    int Write([MarshalAs(UnmanagedType.LPWStr)] string name, ref object value);
}
[ComImport, Guid("56A86895-0AD4-11CE-B03A-0020AF0BA770"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICameraFilter
{
}
[ComImport, Guid("56A868A9-0AD4-11CE-B03A-0020AF0BA770"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICameraGraph
{
    [PreserveSig]
    int AddFilter(ICameraFilter filter, [MarshalAs(UnmanagedType.LPWStr)] string name);
}
[ComImport, Guid("93E5A4E0-2D50-11D2-ABFA-00A0C9C6E38D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICameraBuilder
{
    [PreserveSig]
    int SetFiltergraph(ICameraGraph graph);
    [PreserveSig]
    int GetFiltergraph(out ICameraGraph graph);
    [PreserveSig]
    int SetOutputFileName(IntPtr type, IntPtr file, IntPtr filter, IntPtr sink);
    [PreserveSig]
    int FindInterface(IntPtr category, IntPtr type, IntPtr filter, IntPtr iid, IntPtr result);
    [PreserveSig]
    int RenderStream(ref Guid category, ref Guid type, [MarshalAs(UnmanagedType.IUnknown)] object source,
                     ICameraFilter compressor, ICameraFilter renderer);
}
[ComImport, Guid("56A868B1-0AD4-11CE-B03A-0020AF0BA770"), InterfaceType(ComInterfaceType.InterfaceIsDual)]
public interface ICameraControl
{
    [PreserveSig]
    int Run();
    [PreserveSig]
    int Pause();
    [PreserveSig]
    int Stop();
}
[ComImport, Guid("56A868B4-0AD4-11CE-B03A-0020AF0BA770"), InterfaceType(ComInterfaceType.InterfaceIsDual)]
public interface ICameraWindow
{
    [PreserveSig]
    int put_Caption([MarshalAs(UnmanagedType.BStr)] string v);
    [PreserveSig]
    int get_Caption([MarshalAs(UnmanagedType.BStr)] out string v);
    [PreserveSig]
    int put_WindowStyle(int v);
    [PreserveSig]
    int get_WindowStyle(out int v);
    [PreserveSig]
    int put_WindowStyleEx(int v);
    [PreserveSig]
    int get_WindowStyleEx(out int v);
    [PreserveSig]
    int put_AutoShow(int v);
    [PreserveSig]
    int get_AutoShow(out int v);
    [PreserveSig]
    int put_WindowState(int v);
    [PreserveSig]
    int get_WindowState(out int v);
    [PreserveSig]
    int put_BackgroundPalette(int v);
    [PreserveSig]
    int get_BackgroundPalette(out int v);
    [PreserveSig]
    int put_Visible(int v);
    [PreserveSig]
    int get_Visible(out int v);
    [PreserveSig]
    int put_Left(int v);
    [PreserveSig]
    int get_Left(out int v);
    [PreserveSig]
    int put_Width(int v);
    [PreserveSig]
    int get_Width(out int v);
    [PreserveSig]
    int put_Top(int v);
    [PreserveSig]
    int get_Top(out int v);
    [PreserveSig]
    int put_Height(int v);
    [PreserveSig]
    int get_Height(out int v);
    [PreserveSig]
    int put_Owner(IntPtr v);
    [PreserveSig]
    int get_Owner(out IntPtr v);
}
public class WebcamTestForm : AuditTestForm
{
    private class Camera
    {
        public string Name;
        public IMoniker Moniker;
        public override string ToString()
        {
            return Name;
        }
    }
    private readonly ComboBox selector =
        new ComboBox { Dock = DockStyle.Top, DropDownStyle = ComboBoxStyle.DropDownList };
    private readonly Panel preview = new Panel { Dock = DockStyle.Fill, BackColor = Color.Black };
    private readonly Label status = new Label { Dock = DockStyle.Bottom, Height = 60 };
    private object graphObject, builderObject, sourceObject;
    private ICameraControl control;
    private ICameraWindow video;
    private readonly List<Camera> cameras = new List<Camera>();
    public WebcamTestForm() : base("Prueba de webcam · Vista en directo")
    {
        Size = new Size(720, 520);
        Controls.Add(preview);
        Controls.Add(selector);
        Controls.Add(status);
        FlowLayoutPanel buttons = new FlowLayoutPanel { Dock = DockStyle.Bottom, Height = 55 };
        buttons.Controls.Add(
            ActionButton("Permisos de cámara", delegate { OpenSettings("ms-settings:privacy-webcam"); }));
        Controls.Add(buttons);
        selector.SelectedIndexChanged += delegate
        {
            StartCamera();
        };
        preview.Resize += delegate
        {
            SizeVideo();
        };
        Shown += delegate
        {
            try
            {
                Enumerate();
                if (cameras.Count == 0)
                {
                    status.Text = "No se detecta una cámara compatible. Revisa controlador y permisos.";
                    AuditTestLog.Write("webcam", "No hay cámaras DirectShow disponibles.");
                }
                else
                    selector.SelectedIndex = 0;
            }
            catch (Exception ex)
            {
                Fail(ex);
            }
        };
        FormClosed += delegate
        {
            StopCamera();
            foreach (Camera camera in cameras)
                Release(camera.Moniker);
            AuditTestLog.Write("webcam", "Vista previa cerrada; recursos liberados. No se graban imágenes.");
        };
    }
    private static void Check(int hr)
    {
        if (hr < 0)
            Marshal.ThrowExceptionForHR(hr);
    }
    private static void Release(object value)
    {
        if (value != null && Marshal.IsComObject(value))
            Marshal.ReleaseComObject(value);
    }
    private void Enumerate()
    {
        object dev = Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("62BE5D10-60EB-11D0-BD3B-00A0C911CE86")));
        IEnumMoniker enumerator = null;
        try
        {
            Guid category = new Guid("860BB310-5D01-11D0-BD3B-00A0C911CE86");
            int hr = ((ICameraEnum)dev).CreateClassEnumerator(ref category, out enumerator, 0);
            Check(hr);
            if (hr != 0 || enumerator == null)
                return;
            IMoniker[] items = new IMoniker[1];
            while (enumerator.Next(1, items, IntPtr.Zero) == 0)
            {
                object bag = null;
                bool retained = false;
                try
                {
                    Guid iid = typeof(ICameraBag).GUID;
                    items[0].BindToStorage(null, null, ref iid, out bag);
                    object name;
                    Check(((ICameraBag)bag).Read("FriendlyName", out name, IntPtr.Zero));
                    Camera camera = new Camera { Name = Convert.ToString(name), Moniker = items[0] };
                    cameras.Add(camera);
                    selector.Items.Add(camera);
                    retained = true;
                }
                finally
                {
                    Release(bag);
                    if (!retained)
                        Release(items[0]);
                }
            }
        }
        finally
        {
            Release(enumerator);
            Release(dev);
        }
    }
    private void StartCamera()
    {
        StopCamera();
        Camera camera = selector.SelectedItem as Camera;
        if (camera == null)
            return;
        try
        {
            graphObject =
                Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("E436EBB3-524F-11CE-9F53-0020AF0BA770")));
            builderObject =
                Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BF87B6E1-8C27-11D0-B3F0-00AA003761C5")));
            Guid iid = typeof(ICameraFilter).GUID;
            camera.Moniker.BindToObject(null, null, ref iid, out sourceObject);
            ICameraGraph graph = (ICameraGraph)graphObject;
            ICameraBuilder builder = (ICameraBuilder)builderObject;
            Check(builder.SetFiltergraph(graph));
            Check(graph.AddFilter((ICameraFilter)sourceObject, "Webcam"));
            Guid pin = new Guid("FB6C4282-0353-11D1-905F-0000C0CC16BA"),
                 type = new Guid("73646976-0000-0010-8000-00AA00389B71");
            Check(builder.RenderStream(ref pin, ref type, sourceObject, null, null));
            video = (ICameraWindow)graphObject;
            control = (ICameraControl)graphObject;
            Check(video.put_Owner(preview.Handle));
            Check(video.put_WindowStyle(0x44000000));
            SizeVideo();
            Check(video.put_Visible(-1));
            Check(control.Run());
            status.Text = camera.Name + " · Vista en directo · Cierra para liberar la cámara";
            AuditTestLog.Write("webcam", "Vista iniciada: " + camera.Name + "; requiere revisión visual.");
        }
        catch (Exception ex)
        {
            StopCamera();
            Fail(ex);
        }
    }
    private void SizeVideo()
    {
        if (video != null)
            try
            {
                Check(video.put_Left(0));
                Check(video.put_Top(0));
                Check(video.put_Width(Math.Max(1, preview.Width)));
                Check(video.put_Height(Math.Max(1, preview.Height)));
            }
            catch (Exception ex)
            {
                AuditTestLog.Write("webcam", "No se pudo ajustar vista", ex);
            }
    }
    private void Fail(Exception ex)
    {
        status.Text = "No se puede abrir la cámara. Revisa permisos, controlador u otra aplicación. Consulta el log.";
        AuditTestLog.Write("webcam", "Error de vista previa", ex);
    }
    private void StopCamera()
    {
        try
        {
            if (control != null)
                control.Stop();
        }
        catch (Exception ex)
        {
            AuditTestLog.Write("webcam", "Error al detener", ex);
        }
        try
        {
            if (video != null)
            {
                video.put_Visible(0);
                video.put_Owner(IntPtr.Zero);
            }
        }
        catch (Exception ex)
        {
            AuditTestLog.Write("webcam", "Error al liberar ventana", ex);
        }
        control = null;
        video = null;
        Release(builderObject);
        Release(sourceObject);
        Release(graphObject);
        builderObject = null;
        sourceObject = null;
        graphObject = null;
    }
}
public class WirelessTestForm : AuditTestForm
{
    private readonly bool wifi;
    private readonly TextBox output = new TextBox { Dock = DockStyle.Fill,
                                                    Multiline = true,
                                                    ReadOnly = true,
                                                    ScrollBars = ScrollBars.Vertical,
                                                    BackColor = Color.FromArgb(16, 26, 40),
                                                    ForeColor = Color.WhiteSmoke };
    private volatile bool busy, closing, cancelRequested;
    private bool editPending;
    public WirelessTestForm(bool isWifi) : base(isWifi ? "Comprobar Wi-Fi" : "Comprobar Bluetooth")
    {
        wifi = isWifi;
        Size = new Size(850, 600);
        FlowLayoutPanel buttons = new FlowLayoutPanel { Dock = DockStyle.Bottom, Height = 100 };
        buttons.Controls.Add(ActionButton("Probar automáticamente", Run));
        if (wifi)
            buttons.Controls.Add(ActionButton("Configurar punto de acceso", delegate {
                if (busy)
                {
                    cancelRequested = true;
                    editPending = true;
                    output.Text = "Deteniendo intento para configurar punto de acceso…";
                    return;
                }
                HotspotEditor.Edit(this);
                Run();
            }));
        buttons.Controls.Add(ActionButton("Detener", delegate { cancelRequested = true; }));
        buttons.Controls.Add(ActionButton(wifi ? "Redes de Windows" : "Buscar / emparejar", delegate {
            OpenSettings(wifi ? "ms-settings:network-wifi" : "ms-settings:bluetooth");
        }));
        Controls.Add(output);
        Controls.Add(buttons);
        Shown += delegate
        {
            Run();
        };
        FormClosing += delegate
        {
            closing = true;
        };
    }
    private void Display(string text)
    {
        if (closing || !IsHandleCreated)
            return;
        try
        {
            BeginInvoke((Action)delegate {
                if (!closing)
                    output.Text = text;
            });
        }
        catch (InvalidOperationException)
        {
        }
    }
    private void Run()
    {
        if (busy)
            return;
        busy = true;
        cancelRequested = false;
        output.Text = "Comprobación automática en curso…";
        Thread thread = new Thread(delegate() {
            bool passed = false;
            try
            {
                passed = wifi ? WifiAutoTest.Run(delegate { return closing || cancelRequested; }, Display)
                              : BluetoothAutoTest.Run(delegate { return closing || cancelRequested; }, Display);
                AuditTestLog.Write(wifi ? "wifi" : "bluetooth",
                                   passed ? "PASS automático: conexión y comunicación/enlace verificados"
                                          : "PENDIENTE: sin evidencia suficiente de conexión");
            }
            catch (Exception ex)
            {
                Display("PENDIENTE · " + ex.Message + "\r\nRevisa radio, permisos y configuración.");
                AuditTestLog.Write(wifi ? "wifi" : "bluetooth", "Fallo en prueba automática (sin credenciales)", ex);
            }
            if (!closing && IsHandleCreated)
                try
                {
                    BeginInvoke((Action)delegate {
                        busy = false;
                        if (editPending)
                        {
                            editPending = false;
                            HotspotEditor.Edit(this);
                            Run();
                        }
                        else if (passed && !cancelRequested)
                            ManualTestVerdict.AutomaticPass(this, wifi ? "wifi" : "bluetooth");
                    });
                }
                catch (InvalidOperationException)
                {
                }
        });
        thread.IsBackground = true;
        thread.Start();
    }
}
public static class AuditHardwareTests
{
    [STAThread]
    public static void Run(string mode, byte[] right, byte[] left)
    {
        Application.EnableVisualStyles();
        ManualTestVerdict.Code = 0;
        Form form;
        switch (mode)
        {
        case "puertos":
            form = new PortsTestForm(PortAuditState.FromContext(AuditContext.Current ?? new AuditContext()));
            break;
        case "touchpad":
            form = new PointerTestForm(false) { Text = "Prueba del touchpad · movimiento, clic y desplazamiento" };
            break;
        case "microfono":
            form = new MicrophoneTestForm();
            break;
        case "avanzada":
            form = new AdvancedAuditForm();
            break;
        case "inventario":
            form = new InventoryForm();
            break;
        case "pantalla":
            form = new PixelTestForm();
            break;
        case "audio":
            form = new AudioTestForm(right, left);
            break;
        case "teclado":
            form = new KeyboardTestForm();
            break;
        case "webcam":
            form = new WebcamTestForm();
            break;
        case "wifi":
            form = new WirelessTestForm(true);
            break;
        case "bluetooth":
            form = new WirelessTestForm(false);
            break;
        default:
            throw new ArgumentException("Prueba desconocida.");
        }
        Application.ThreadException += delegate(object sender, ThreadExceptionEventArgs e)
        {
            AuditTestLog.Write(mode, "Error en ventana de prueba", e.Exception);
            MessageBox.Show(form, "Se ha producido un error. Consulta el log del equipo.", "Prueba de hardware");
        };
        if (mode != "avanzada" && mode != "inventario" && mode != "puertos")
            ManualTestVerdict.Attach(form, mode);
        using (form)
        {
            Application.Run(form);
        }
    }
}

// Read-only inventory: SetupAPI provides the present-device set; WMI enriches names/states.
public sealed class InventoryDevice
{
    public string Category, Name, Vendor, State, Id;
    public InventoryDevice(string category, string name, string vendor, string state, string id)
    {
        Category = category;
        Name = String.IsNullOrWhiteSpace(name) ? "Sin nombre publicado" : name;
        Vendor = vendor ?? "";
        State = state ?? "Sin estado publicado";
        Id = id ?? "";
    }
}
public static class DeviceInventory
{
    [StructLayout(LayoutKind.Sequential)]
    private struct DeviceInfo
    {
        public uint Size;
        public Guid ClassGuid;
        public uint DevInst;
        public UIntPtr Reserved;
    }
    [DllImport("setupapi.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr SetupDiGetClassDevs(IntPtr classGuid, string enumerator, IntPtr parent, uint flags);
    [DllImport("setupapi.dll", SetLastError = true)]
    private static extern bool SetupDiEnumDeviceInfo(IntPtr set, uint index, ref DeviceInfo info);
    [DllImport("setupapi.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool SetupDiGetDeviceInstanceId(IntPtr set, ref DeviceInfo info, StringBuilder id, uint size,
                                                          out uint required);
    [DllImport("setupapi.dll", SetLastError = true)]
    private static extern bool SetupDiDestroyDeviceInfoList(IntPtr set);

    public static string State(object code, object status)
    {
        if (code != null)
        {
            uint number = Convert.ToUInt32(code);
            if (number == 0)
                return "Sin error informado";
            if (number == 22)
                return "Deshabilitado (22)";
            if (number == 28)
                return "Sin controlador (28)";
            return "Incidencia · código " + number;
        }
        return String.IsNullOrWhiteSpace(Convert.ToString(status)) ? "Sin estado publicado" : Convert.ToString(status);
    }
    public static string Category(string kind)
    {
        switch ((kind ?? "").ToUpperInvariant())
        {
        case "MONITOR":
            return "Pantallas";
        case "KEYBOARD":
            return "Teclados";
        case "MOUSE":
            return "Ratones y paneles táctiles";
        case "DISPLAY":
            return "Gráficas";
        case "NET":
            return "Red";
        case "BLUETOOTH":
            return "Bluetooth";
        case "CAMERA":
        case "IMAGE":
            return "Cámaras e imagen";
        case "MEDIA":
        case "AUDIOENDPOINT":
            return "Audio";
        case "DISKDRIVE":
        case "VOLUME":
        case "CDROM":
        case "SCSIADAPTER":
        case "HDC":
            return "Almacenamiento";
        case "USB":
            return "USB";
        case "HIDCLASS":
            return "Dispositivos de entrada (HID)";
        case "SYSTEM":
        case "FIRMWARE":
        case "PROCESSOR":
            return "Sistema y placa";
        case "BATTERY":
            return "Baterías";
        case "PORTS":
            return "Puertos serie/paralelo";
        case "PRINTER":
        case "PRINTQUEUE":
            return "Impresión";
        default:
            return String.IsNullOrWhiteSpace(kind) ? "Otros / sin controlador" : kind;
        }
    }
    public static List<InventoryDevice> Merge(IDictionary<string, InventoryDevice> present,
                                              IEnumerable<InventoryDevice> details)
    {
        Dictionary<string, InventoryDevice> result =
            new Dictionary<string, InventoryDevice>(present, StringComparer.OrdinalIgnoreCase);
        foreach (InventoryDevice detail in details)
            if (result.ContainsKey(detail.Id))
                result[detail.Id] = detail;
        return new List<InventoryDevice>(result.Values);
    }
    public static bool Matches(InventoryDevice item, string category, string text)
    {
        if (!String.IsNullOrEmpty(category) && category != "Todos" && item.Category != category)
            return false;
        return String.IsNullOrWhiteSpace(text) ||
               (item.Category + " " + item.Name + " " + item.Vendor + " " + item.State + " " + item.Id)
                       .IndexOf(text, StringComparison.OrdinalIgnoreCase) >= 0;
    }
    private static Dictionary<string, InventoryDevice> PresentDevices(Func<bool> cancelled)
    {
        Dictionary<string, InventoryDevice> present =
            new Dictionary<string, InventoryDevice>(StringComparer.OrdinalIgnoreCase);
        IntPtr set = SetupDiGetClassDevs(IntPtr.Zero, null, IntPtr.Zero, 6); // DIGCF_PRESENT | DIGCF_ALLCLASSES
        if (set == new IntPtr(-1))
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        try
        {
            for (uint index = 0; !cancelled(); index++)
            {
                DeviceInfo info = new DeviceInfo();
                info.Size = (uint)Marshal.SizeOf(typeof(DeviceInfo));
                if (!SetupDiEnumDeviceInfo(set, index, ref info))
                {
                    int error = Marshal.GetLastWin32Error();
                    if (error == 259)
                        break;
                    throw new System.ComponentModel.Win32Exception(error);
                }
                uint required;
                StringBuilder id = new StringBuilder(512);
                if (!SetupDiGetDeviceInstanceId(set, ref info, id, (uint)id.Capacity, out required))
                {
                    int error = Marshal.GetLastWin32Error();
                    if (error == 122 && required > 0 && required < 32768)
                    {
                        id = new StringBuilder((int)required);
                        if (!SetupDiGetDeviceInstanceId(set, ref info, id, (uint)id.Capacity, out required))
                            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
                    }
                    else
                        throw new System.ComponentModel.Win32Exception(error);
                }
                string key = id.ToString();
                present[key] = new InventoryDevice("Otros / sin detalles", key, "", "Presente · sin detalles WMI", key);
            }
        }
        finally
        {
            SetupDiDestroyDeviceInfoList(set);
        }
        return present;
    }
    private static void Query(string query, Action<ManagementObject> consume, Func<bool> cancelled)
    {
        using (ManagementObjectSearcher search = new ManagementObjectSearcher(
                   new ManagementScope("root\\cimv2"), new ObjectQuery(query),
                   new EnumerationOptions { Timeout = TimeSpan.FromSeconds(8),
                                            ReturnImmediately = false })) using (ManagementObjectCollection objects =
                                                                                     search.Get())
        {
            foreach (ManagementObject item in objects)
                using (item)
                {
                    if (cancelled())
                        return;
                    consume(item);
                }
        }
    }
    public static List<InventoryDevice> Collect(Func<bool> cancelled, Action<string> progress, out int failures)
    {
        failures = 0;
        Dictionary<string, InventoryDevice> present =
            new Dictionary<string, InventoryDevice>(StringComparer.OrdinalIgnoreCase);
        progress("Enumerando dispositivos presentes…");
        try
        {
            present = PresentDevices(cancelled);
        }
        catch (Exception ex)
        {
            failures++;
            AuditTestLog.Write("inventario-presencia",
                               "No se pudo completar SetupAPI. No se suponen conectados los dispositivos históricos.",
                               ex);
        }
        List<InventoryDevice> details = new List<InventoryDevice>();
        progress("Leyendo nombres, clases y estados…");
        try
        {
            Query("SELECT DeviceID, Name, Manufacturer, PNPClass, Status, ConfigManagerErrorCode FROM Win32_PnPEntity",
                  delegate(ManagementObject item) {
                      string id = Convert.ToString(item["DeviceID"]);
                      object code = item["ConfigManagerErrorCode"];
                      string state = State(code, item["Status"]);
                      details.Add(new InventoryDevice(Category(Convert.ToString(item["PNPClass"])),
                                                      Convert.ToString(item["Name"]),
                                                      Convert.ToString(item["Manufacturer"]), state, id));
                      if (present.ContainsKey(id) && code != null && Convert.ToUInt32(code) != 0)
                          AuditTestLog.Write("inventario-dispositivo",
                                             "Incidencia de dispositivo presente; id=" + id + "; estado=" + state);
                  },
                  cancelled);
        }
        catch (Exception ex)
        {
            failures++;
            AuditTestLog.Write("inventario-PnP",
                               "No se pudieron completar los detalles WMI. Se conservan las identidades presentes.",
                               ex);
        }
        List<InventoryDevice> rows = Merge(present, details);
        // Physical RAM and board components are not always represented individually in PnP.
        string[] queries = {
            "SELECT DeviceID, Name, Manufacturer FROM Win32_Processor",
            "SELECT DeviceLocator, BankLabel, Capacity, Manufacturer, PartNumber FROM Win32_PhysicalMemory",
            "SELECT Product, Manufacturer, SerialNumber FROM Win32_BaseBoard",
            "SELECT Name, Manufacturer, SMBIOSBIOSVersion FROM Win32_BIOS"
        };
        for (int i = 0; i < queries.Length && !cancelled(); i++)
        {
            int source = i;
            progress("Leyendo componentes internos…");
            try
            {
                Query(queries[i], delegate(ManagementObject item) {
                    if (source == 0)
                        rows.Add(new InventoryDevice("Procesador", Convert.ToString(item["Name"]),
                                                     Convert.ToString(item["Manufacturer"]), "Informado por WMI",
                                                     Convert.ToString(item["DeviceID"])));
                    else if (source == 1)
                    {
                        double bytes = Convert.ToDouble(item["Capacity"] ?? 0);
                        string capacity =
                            bytes > 0 ? (bytes / 1073741824.0).ToString("0.##") + " GB" : "Capacidad no publicada";
                        rows.Add(new InventoryDevice(
                            "Módulos RAM", capacity + " | " + Convert.ToString(item["PartNumber"]).Trim(),
                            Convert.ToString(item["Manufacturer"]), "Informado por WMI",
                            Convert.ToString(item["DeviceLocator"]) + " | " + Convert.ToString(item["BankLabel"])));
                    }
                    else if (source == 2)
                        rows.Add(new InventoryDevice("Placa base", Convert.ToString(item["Product"]),
                                                     Convert.ToString(item["Manufacturer"]), "Informada por WMI",
                                                     Convert.ToString(item["SerialNumber"])));
                    else
                        rows.Add(new InventoryDevice("BIOS / UEFI", Convert.ToString(item["Name"]),
                                                     Convert.ToString(item["Manufacturer"]), "Informada por WMI",
                                                     Convert.ToString(item["SMBIOSBIOSVersion"])));
                }, cancelled);
            }
            catch (Exception ex)
            {
                failures++;
                AuditTestLog.Write("inventario-componentes", "Consulta parcial: " + queries[i], ex);
            }
        }
        rows.Sort(delegate(InventoryDevice a, InventoryDevice b) {
            int value = StringComparer.CurrentCultureIgnoreCase.Compare(a.Category, b.Category);
            return value != 0 ? value : StringComparer.CurrentCultureIgnoreCase.Compare(a.Name, b.Name);
        });
        AuditTestLog.Write("inventario", "Lectura finalizada; presentes PnP=" + present.Count +
                                             "; filas=" + rows.Count + "; fuentes fallidas=" + failures +
                                             ". Detección no equivale a prueba funcional.");
        return rows;
    }
}
public sealed class InventoryForm : AuditTestForm
{
    private readonly ComboBox categories = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 240 };
    private readonly TextBox search = new TextBox { Width = 280 };
    private readonly ListView list =
        new ListView { Dock = DockStyle.Fill, View = View.Details,   FullRowSelect = true,
                       GridLines = true,      HideSelection = false, ShowItemToolTips = true };
    private readonly Label summary = new Label { Dock = DockStyle.Bottom, Height = 70, Padding = new Padding(8) };
    private List<InventoryDevice> data = new List<InventoryDevice>();
    private volatile bool closing;
    private bool busy;
    private int failures;
    public InventoryForm() : base("Inventario de dispositivos y componentes")
    {
        Size = new Size(1100, 700);
        MinimumSize = new Size(650, 430);
        FlowLayoutPanel controls =
            new FlowLayoutPanel { Dock = DockStyle.Top, Height = 100, Padding = new Padding(8), AutoScroll = true };
        controls.Controls.Add(new Label { Text = "Categoría:", AutoSize = true, Margin = new Padding(5, 8, 2, 0) });
        controls.Controls.Add(categories);
        controls.Controls.Add(new Label { Text = "Buscar:", AutoSize = true, Margin = new Padding(8, 8, 2, 0) });
        controls.Controls.Add(search);
        controls.Controls.Add(ActionButton("Actualizar", RefreshInventory));
        controls.Controls.Add(ActionButton("Cerrar", Close));
        categories.Items.Add("Todos");
        categories.SelectedIndex = 0;
        list.Columns.Add("Categoría", 185);
        list.Columns.Add("Dispositivo / componente", 350);
        list.Columns.Add("Fabricante", 170);
        list.Columns.Add("Estado informado", 210);
        list.Columns.Add("Identificador / ubicación", 420);
        list.BackColor = Color.FromArgb(16, 26, 40);
        list.ForeColor = Color.WhiteSmoke;
        list.Font = new Font("Segoe UI", 10);
        Controls.Add(list);
        Controls.Add(summary);
        Controls.Add(controls);
        search.TextChanged += delegate
        {
            Filter();
        };
        categories.SelectedIndexChanged += delegate
        {
            Filter();
        };
        Shown += delegate
        {
            RefreshInventory();
        };
        FormClosing += delegate
        {
            closing = true;
        };
        FormClosed += delegate
        {
            AuditTestLog.Write("inventario", "Lista cerrada por el técnico.");
        };
        list.DoubleClick += delegate
        {
            if (list.SelectedItems.Count > 0)
                MessageBox.Show(this, list.SelectedItems[0].ToolTipText, "Detalles del dispositivo");
        };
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
    private void RefreshInventory()
    {
        if (busy)
            return;
        busy = true;
        summary.Text = "Consultando hardware… Puedes cerrar esta ventana sin detener la auditoría.";
        Thread worker = new Thread(delegate() {
            try
            {
                int errors;
                List<InventoryDevice> result = DeviceInventory.Collect(
                    delegate { return closing; }, delegate(string stage) { Ui(delegate { summary.Text = stage; }); },
                    out errors);
                Ui(delegate {
                    failures = errors;
                    data = result;
                    string selected = Convert.ToString(categories.SelectedItem);
                    categories.BeginUpdate();
                    categories.Items.Clear();
                    categories.Items.Add("Todos");
                    SortedSet<string> kinds = new SortedSet<string>(StringComparer.CurrentCultureIgnoreCase);
                    foreach (InventoryDevice row in data)
                        kinds.Add(row.Category);
                    foreach (string kind in kinds)
                        categories.Items.Add(kind);
                    categories.SelectedItem = selected;
                    if (categories.SelectedIndex < 0)
                        categories.SelectedIndex = 0;
                    categories.EndUpdate();
                    busy = false;
                    Filter();
                });
            }
            catch (Exception ex)
            {
                AuditTestLog.Write("inventario", "Error inesperado de lectura", ex);
                Ui(delegate {
                    busy = false;
                    failures++;
                    Filter();
                });
            }
        });
        worker.IsBackground = true;
        worker.Start();
    }
    private void Filter()
    {
        string category = Convert.ToString(categories.SelectedItem);
        list.BeginUpdate();
        try
        {
            list.Items.Clear();
            foreach (InventoryDevice row in data)
                if (DeviceInventory.Matches(row, category, search.Text))
                {
                    ListViewItem item =
                        new ListViewItem(new string[] { row.Category, row.Name, row.Vendor, row.State, row.Id });
                    item.ToolTipText =
                        row.Category + "\r\n" + row.Name + "\r\n" + row.Vendor + "\r\n" + row.State + "\r\n" + row.Id;
                    if (row.State.StartsWith("Incidencia") || row.State.StartsWith("Sin controlador") ||
                        row.State.StartsWith("Deshabilitado"))
                        item.ForeColor = Color.Orange;
                    list.Items.Add(item);
                }
        }
        finally
        {
            list.EndUpdate();
        }
        if (!busy)
            summary.Text =
                list.Items.Count + " mostrados / " + data.Count + " filas. " +
                (failures > 0 ? "LECTURA PARCIAL: " + failures + " fuente(s) fallidas. Consulta el log.\r\n" : "\r\n") +
                ("Incluye dispositivos lógicos e integrados publicados por Windows. Un dispositivo detectado no " +
                 "confirma funcionamiento ni identifica todas las tomas físicas.");
    }
}

// A verdict is always an explicit technician action; closing/Escape has no verdict.
public static class ManualTestVerdict
{
    public static int Code;
    public static bool ControlsVisible;
    public static string DecisionMethod = "manual";
    public static void Publish(string test, bool passed, string method)
    {
        DecisionMethod = method;
        AuditDecision data =
            new AuditDecision { Version = 1,
                                Test = test,
                                Verdict = passed ? "OK" : "F",
                                Method = method,
                                Evidence = method == "automatic" ? "Conexión/enlace verificado por la prueba"
                                                                 : "Valoración explícita del técnico",
                                RecordedUtc = DateTime.UtcNow.ToString("o") };
        using (MemoryStream stream = new MemoryStream())
        {
            new System.Runtime.Serialization.Json.DataContractJsonSerializer(typeof(AuditDecision))
                .WriteObject(stream, data);
            Console.WriteLine("AUDIT_RESULT:" + Convert.ToBase64String(stream.ToArray()));
            Console.Out.Flush();
        }
        AuditTestLog.Write(test, "RESULTADO " + data.Verdict + "; origen=" + method + "; " + data.Evidence);
    }
    static readonly Dictionary<Form, Action> automatic = new Dictionary<Form, Action>();
    public static void AutomaticPass(Form form, string mode)
    {
        Action done;
        if (automatic.TryGetValue(form, out done))
        {
            AuditTestLog.Write(mode, "PASS automático verificado");
            done();
        }
    }
    public static void Attach(Form form, string mode)
    {
        Attach(form, mode, null);
    }
    public static void Attach(Form form, string mode, Action<bool> evaluated)
    {
        ControlsVisible = true;
        // Reserve a side strip so verdict controls never cover camera, text or keyboard keys.
        if (!(form is PixelTestForm))
        {
            Padding space = form.Padding;
            form.Padding = new Padding(space.Left, space.Top, space.Right + 72, space.Bottom);
        }
        form.KeyPreview = true;
        form.KeyDown += delegate(object sender, KeyEventArgs e)
        {
            if (e.KeyCode == Keys.Escape && !(form is KeyboardTestForm))
            {
                e.Handled = true;
                form.Close();
            }
        };
        Panel panel = new Panel { Size = new Size(56, 94), BackColor = Color.FromArgb(16, 26, 40),
                                  Anchor = AnchorStyles.Top | AnchorStyles.Right };
        Button pass = new Button { Text = "✓",
                                   AccessibleName = "Aprobar prueba",
                                   Dock = DockStyle.Top,
                                   Height = 44,
                                   Font = new Font("Segoe UI", 22, FontStyle.Bold),
                                   BackColor = Color.DarkGreen,
                                   ForeColor = Color.White,
                                   TabStop = false };
        Button fail = new Button { Text = "✕",
                                   AccessibleName = "Suspender prueba",
                                   Dock = DockStyle.Bottom,
                                   Height = 44,
                                   Font = new Font("Segoe UI", 22, FontStyle.Bold),
                                   BackColor = Color.DarkRed,
                                   ForeColor = Color.White,
                                   TabStop = false };
        automatic[form] = delegate
        {
            Publish(mode, true, "automatic");
            if (evaluated == null)
                Code = 20;
            else
                evaluated(true);
            form.Close();
        };
        form.FormClosed += delegate
        {
            automatic.Remove(form);
        };
        pass.Click += delegate
        {
            Publish(mode, true, "manual");
            if (evaluated == null)
                Code = 20;
            else
                evaluated(true);
            AuditTestLog.Write(mode, "VALORACIÓN DEL TÉCNICO: OK");
            form.Close();
        };
        fail.Click += delegate
        {
            Publish(mode, false, "manual");
            if (evaluated == null)
                Code = 21;
            else
                evaluated(false);
            AuditTestLog.Write(mode, "VALORACIÓN DEL TÉCNICO: F / INCIDENCIA");
            form.Close();
        };
        panel.Controls.Add(pass);
        panel.Controls.Add(fail);
        form.Controls.Add(panel);
        Action position = delegate
        {
            panel.Location = new Point(Math.Max(0, form.ClientSize.Width - panel.Width - 8), 8);
            panel.BringToFront();
        };
        form.Shown += delegate
        {
            position();
        };
        form.Resize += delegate
        {
            position();
        };
        position();
    }
}
