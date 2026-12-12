// Native Direct3D 11 pixel-shader workload. No software fallback or inferred adapter type.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

public sealed class AuditGpu
{
    public uint Index;
    public string Name, Id;
    public ulong Memory;
    public bool? Integrated;
    public override string ToString()
    {
        return (Integrated == true    ? "Integrada"
                : Integrated == false ? "Dedicada"
                                      : "Tipo no publicado") +
               " · " + Name + " · " + (Memory / 1048576) + " MiB dedicados";
    }
}
public sealed class GpuSamples
{
    public const int LimitSeconds = 30, Width = 1280, Height = 720;
    public readonly List<double> Times = new List<double>();
    public void Add(double milliseconds)
    {
        if (milliseconds > 0 && !Double.IsNaN(milliseconds) && !Double.IsInfinity(milliseconds))
            Times.Add(milliseconds);
    }
    public string Summary(double seconds)
    {
        if (Times.Count == 0)
            return "Sin fotogramas completados; sin resultado de rendimiento.";
        double total = 0, max = 0;
        foreach (double t in Times)
        {
            total += t;
            max = Math.Max(max, t);
        }
        List<double> sorted = new List<double>(Times);
        sorted.Sort();
        double p95 = sorted[(int)Math.Ceiling(sorted.Count * .95) - 1];
        return String.Format(CultureInfo.InvariantCulture,
                             "Carga GPU v1 | 1280x720 | D3D11 | {0} frames | {1:F2} s | FPS medios: {2:F2} | FPS " +
                             "peor frame: {3:F2} | frame medio: {4:F2} ms | P95: {5:F2} ms",
                             Times.Count, seconds, Times.Count / Math.Max(.001, seconds), 1000 / max,
                             total / Times.Count, p95);
    }
}
public static class GpuNative
{
    [StructLayout(LayoutKind.Sequential)]
    public struct Luid
    {
        public uint Low;
        public int High;
        public override string ToString()
        {
            return High.ToString("X8") + Low.ToString("X8");
        }
    }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct AdapterDesc
    {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)]
        public string Description;
        public uint Vendor, Device, SubSys, Revision;
        public UIntPtr VideoMemory, SystemMemory, SharedMemory;
        public Luid Luid;
        public uint Flags;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct Rational
    {
        public uint Numerator, Denominator;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct Mode
    {
        public uint Width, Height;
        public Rational Refresh;
        public uint Format, Scanline, Scaling;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct Sample
    {
        public uint Count, Quality;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct SwapDesc
    {
        public Mode Mode;
        public Sample Sample;
        public uint Usage, Count;
        public IntPtr Window;
        [MarshalAs(UnmanagedType.Bool)]
        public bool Windowed;
        public uint Effect, Flags;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct Viewport
    {
        public float X, Y, Width, Height, MinDepth, MaxDepth;
    }
    [StructLayout(LayoutKind.Sequential)]
    public struct QueryDesc
    {
        public uint Query, Flags;
    }
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int EnumAdapter(IntPtr self, uint index, out IntPtr adapter);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int GetDesc(IntPtr self, out AdapterDesc desc);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int ByLuid(IntPtr self, ref Luid luid, ref Guid iid, out IntPtr adapter);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    [return:MarshalAs(UnmanagedType.I1)]
    public delegate bool Supported(IntPtr self, uint property);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int Property(IntPtr self, uint property, UIntPtr size, IntPtr data);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int Buffer(IntPtr self, uint index, ref Guid iid, out IntPtr buffer);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int RenderTarget(IntPtr self, IntPtr resource, IntPtr desc, out IntPtr view);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int Shader(IntPtr self, IntPtr bytes, UIntPtr length, IntPtr linkage, out IntPtr shader);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate IntPtr BlobPointer(IntPtr self);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate UIntPtr BlobSize(IntPtr self);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate void SetShader(IntPtr self, IntPtr shader, IntPtr instances, uint count);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate void Topology(IntPtr self, uint topology);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate void Targets(IntPtr self, uint count, ref IntPtr view, IntPtr depth);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate void SetViewport(IntPtr self, uint count, ref Viewport viewport);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate void Draw(IntPtr self, uint vertices, uint start);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int Present(IntPtr self, uint sync, uint flags);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int CreateQuery(IntPtr self, ref QueryDesc desc, out IntPtr query);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate void EndQuery(IntPtr self, IntPtr query);
    [UnmanagedFunctionPointer(CallingConvention.StdCall)]
    public delegate int QueryData(IntPtr self, IntPtr query, IntPtr data, uint size, uint flags);
    [DllImport("dxgi.dll")]
    static extern int CreateDXGIFactory1(ref Guid iid, out IntPtr factory);
    [DllImport("dxcore.dll")]
    static extern int DXCoreCreateAdapterFactory(ref Guid iid, out IntPtr factory);
    [DllImport("d3d11.dll")]
    static extern int D3D11CreateDeviceAndSwapChain(IntPtr adapter, uint type, IntPtr software, uint flags,
                                                    [In] uint[] levels, uint count, uint sdk, ref SwapDesc desc,
                                                    out IntPtr swap, out IntPtr device, out uint level,
                                                    out IntPtr context);
    [DllImport("d3dcompiler_47.dll", CharSet = CharSet.Ansi)]
    static extern int D3DCompile(byte[] code, UIntPtr length, string source, IntPtr defines, IntPtr include,
                                 string entry, string target, uint flags, uint flags2, out IntPtr blob,
                                 out IntPtr errors);
    public static T Call<T>(IntPtr obj, int slot)
        where T : class
    {
        return (T)(object)Marshal.GetDelegateForFunctionPointer(
            Marshal.ReadIntPtr(Marshal.ReadIntPtr(obj), slot * IntPtr.Size), typeof(T));
    }
    public static void Check(int hr, string action)
    {
        if (hr < 0)
            throw new InvalidOperationException(action + " · HRESULT 0x" + hr.ToString("X8"));
    }
    public static void Release(ref IntPtr p)
    {
        if (p != IntPtr.Zero)
        {
            Marshal.Release(p);
            p = IntPtr.Zero;
        }
    }
    static IntPtr Factory()
    {
        Guid id = new Guid("770aae78-f26f-4dba-a829-253c83d1b387");
        IntPtr p;
        Check(CreateDXGIFactory1(ref id, out p), "Enumerar GPU DXGI");
        return p;
    }
    static bool? IsIntegrated(Luid luid)
    {
        IntPtr factory = IntPtr.Zero, adapter = IntPtr.Zero, data = IntPtr.Zero;
        try
        {
            Guid f = new Guid("78ee5945-c36e-4b13-a669-005dd11c0f06"),
                 a = new Guid("f0db4c7f-fe5a-42a2-bd62-f2a6cf6fc83e");
            Check(DXCoreCreateAdapterFactory(ref f, out factory), "DXCore");
            Check(Call<ByLuid>(factory, 4)(factory, ref luid, ref a, out adapter), "DXCore LUID");
            if (!Call<Supported>(adapter, 5)(adapter, 12))
                return null;
            data = Marshal.AllocHGlobal(1);
            Check(Call<Property>(adapter, 6)(adapter, 12, new UIntPtr(1), data), "DXCore IsIntegrated");
            return Marshal.ReadByte(data) != 0;
        }
        catch (Exception ex)
        {
            AuditTestLog.Write("gpu", "Tipo integrada/dedicada no publicado: " + ex.Message);
            return null;
        }
        finally
        {
            if (data != IntPtr.Zero)
                Marshal.FreeHGlobal(data);
            Release(ref adapter);
            Release(ref factory);
        }
    }
    public static List<AuditGpu> Enumerate()
    {
        List<AuditGpu> result = new List<AuditGpu>();
        IntPtr factory = Factory();
        try
        {
            for (uint i = 0; i < 32; i++)
            {
                IntPtr adapter = IntPtr.Zero;
                int hr = Call<EnumAdapter>(factory, 12)(factory, i, out adapter);
                if (hr == unchecked((int)0x887A0002))
                    break;
                Check(hr, "EnumAdapters1");
                try
                {
                    AdapterDesc d;
                    Check(Call<GetDesc>(adapter, 10)(adapter, out d), "Descripción GPU");
                    if ((d.Flags & 2) != 0)
                        continue;
                    result.Add(new AuditGpu { Index = i, Name = d.Description.Trim(), Id = d.Luid.ToString(),
                                              Memory = d.VideoMemory.ToUInt64(), Integrated = IsIntegrated(d.Luid) });
                }
                finally
                {
                    Release(ref adapter);
                }
            }
        }
        finally
        {
            Release(ref factory);
        }
        return result;
    }
    // Fullscreen triangle, ray-marched 3D object: fixed 48 steps, no external assets, no unbounded shader loop.
    const string Source = @"
 struct V {float4 p:SV_Position;};
 V VS(uint id:SV_VertexID){V v;float2 p=float2((id<<1)&2,id&2);v.p=float4(p*float2(2,-2)+float2(-1,1),0,1);return v;}
 float4 PS(V v):SV_Target {float2 uv=(v.p.xy-float2(640,360))/720;float3 ro=float3(0,0,-3.5),rd=normalize(float3(uv,1.4));float t=0;float light=0;[loop]for(int i=0;i<48;i++){float3 p=ro+rd*t;float torus=length(float2(length(p.xz)-.72,p.y))-.27;float ripple=.025*sin(p.x*18)*sin(p.y*18)*sin(p.z*18);float d=torus+ripple;t+=max(.006,abs(d)*.7);light+=exp(-abs(d)*24)*.022;}float3 c=float3(.12,.65,1)*light+float3(uv.x+.5,uv.y+.5,.2)*.12;return float4(saturate(c),1);}
 ";
    static IntPtr Compile(string entry, string target)
    {
        byte[] source = Encoding.ASCII.GetBytes(Source);
        IntPtr blob = IntPtr.Zero, errors = IntPtr.Zero;
        try
        {
            int hr = D3DCompile(source, new UIntPtr((uint)source.Length), "AuditGpuV1", IntPtr.Zero, IntPtr.Zero, entry,
                                target, 0x8000, 0, out blob, out errors);
            if (hr < 0)
            {
                string message =
                    errors == IntPtr.Zero ? "" : Marshal.PtrToStringAnsi(Call<BlobPointer>(errors, 3)(errors));
                throw new InvalidOperationException("Shader " + entry + ": " + message);
            }
            return blob;
        }
        catch
        {
            Release(ref blob);
            throw;
        }
        finally
        {
            Release(ref errors);
        }
    }
    public static string Run(AuditGpu selected, IntPtr window, Func<bool> cancelled, Action<int, double> progress)
    {
        IntPtr factory = IntPtr.Zero, adapter = IntPtr.Zero, device = IntPtr.Zero, context = IntPtr.Zero,
               swap = IntPtr.Zero, texture = IntPtr.Zero, rtv = IntPtr.Zero, vs = IntPtr.Zero, ps = IntPtr.Zero,
               vblob = IntPtr.Zero, pblob = IntPtr.Zero, query = IntPtr.Zero, data = IntPtr.Zero;
        Stopwatch deadline = Stopwatch.StartNew(), measure = new Stopwatch();
        GpuSamples samples = new GpuSamples();
        bool completed = false;
        AuditTestLog.Write("gpu", "SOLICITUD: " + selected + "; LUID=" + selected.Id + "; máximo 30 s");
        try
        {
            factory = Factory();
            Check(Call<EnumAdapter>(factory, 12)(factory, selected.Index, out adapter),
                  "GPU seleccionada ya no disponible");
            AdapterDesc desc;
            Check(Call<GetDesc>(adapter, 10)(adapter, out desc), "GPU seleccionada");
            if (desc.Luid.ToString() != selected.Id || (desc.Flags & 2) != 0)
                throw new InvalidOperationException("El adaptador cambió; vuelve a seleccionar la GPU.");
            SwapDesc sd = new SwapDesc { Mode = new Mode { Width = 1280, Height = 720, Format = 28,
                                                           Refresh = new Rational { Denominator = 1 } },
                                         Sample = new Sample { Count = 1 },
                                         Usage = 32,
                                         Count = 1,
                                         Window = window,
                                         Windowed = true };
            uint level;
            Check(D3D11CreateDeviceAndSwapChain(adapter, 0, IntPtr.Zero, 0, new uint[] { 0xb000 }, 1, 7, ref sd,
                                                out swap, out device, out level, out context),
                  "Crear Direct3D11 en GPU elegida (sin fallback software)");
            Guid textureId = new Guid("6f15aaf2-d208-4e89-9ab4-489535d34f9c");
            Check(Call<Buffer>(swap, 9)(swap, 0, ref textureId, out texture), "Buffer 1280x720");
            Check(Call<RenderTarget>(device, 9)(device, texture, IntPtr.Zero, out rtv), "Render target");
            vblob = Compile("VS", "vs_5_0");
            pblob = Compile("PS", "ps_5_0");
            Check(Call<Shader>(device, 12)(device, Call<BlobPointer>(vblob, 3)(vblob), Call<BlobSize>(vblob, 4)(vblob),
                                           IntPtr.Zero, out vs),
                  "Vertex shader");
            Check(Call<Shader>(device, 15)(device, Call<BlobPointer>(pblob, 3)(pblob), Call<BlobSize>(pblob, 4)(pblob),
                                           IntPtr.Zero, out ps),
                  "Pixel shader");
            Call<SetShader>(context, 11)(context, vs, IntPtr.Zero, 0);
            Call<SetShader>(context, 9)(context, ps, IntPtr.Zero, 0);
            Call<Topology>(context, 24)(context, 4);
            Call<Targets>(context, 33)(context, 1, ref rtv, IntPtr.Zero);
            Viewport vp = new Viewport { Width = 1280, Height = 720, MaxDepth = 1 };
            Call<SetViewport>(context, 44)(context, 1, ref vp);
            QueryDesc q = new QueryDesc();
            Check(Call<CreateQuery>(device, 24)(device, ref q, out query), "Consulta de finalización GPU");
            data = Marshal.AllocHGlobal(4);
            Draw draw = Call<Draw>(context, 13);
            EndQuery end = Call<EndQuery>(context, 28);
            QueryData get = Call<QueryData>(context, 29);
            Present present = Call<Present>(swap, 8);
            AuditTestLog.Write(
                "gpu", "INICIO GPU=" + desc.Description + "; LUID=" + selected.Id + "; tipo=" + selected.Integrated +
                           "; feature=11_0; 1280x720; v1; máximo 30 s incl. preparación; sin VSync solicitado");
            measure.Start();
            while (deadline.Elapsed.TotalSeconds < GpuSamples.LimitSeconds && !cancelled())
            {
                long start = measure.ElapsedTicks;
                draw(context, 3, 0);
                end(context, query);
                bool ready = false;
                while (deadline.Elapsed.TotalSeconds < GpuSamples.LimitSeconds && !cancelled())
                {
                    int hr = get(context, query, data, 4, 0);
                    Check(hr, "Esperar GPU (posible reinicio del controlador)");
                    if (hr == 0 && Marshal.ReadInt32(data) != 0)
                    {
                        ready = true;
                        break;
                    }
                    Thread.Sleep(1);
                }
                if (!ready)
                    break;
                int result = present(swap, 0, 0);
                Check(result, "Presentar fotograma");
                if (result == 0x087A0001)
                    throw new InvalidOperationException("Ventana oculta/minimizada: resultado no comparable.");
                samples.Add(1000.0 * (measure.ElapsedTicks - start) / Stopwatch.Frequency);
                progress(samples.Times.Count, deadline.Elapsed.TotalSeconds);
            }
            completed = !cancelled() && deadline.Elapsed.TotalSeconds >= GpuSamples.LimitSeconds;
            return (completed ? "FINALIZADA (límite 30 s)" : "INTERRUMPIDA / PARCIAL") + "\r\nGPU: " + selected +
                   " | LUID: " + selected.Id + "\r\n" + samples.Summary(measure.Elapsed.TotalSeconds) +
                   ("\r\nSin aprobación automática. Revisa artefactos, bloqueos y estabilidad. FPS incluye " +
                    "presentación y sincronización; compara sólo esta versión, resolución y condiciones. " +
                    "Temperatura/uso no medidos; no certifica VRAM ni estabilidad prolongada.");
        }
        finally
        {
            measure.Stop();
            AuditTestLog.Write("gpu", "Fin de carga; frames=" + samples.Times.Count + "; límite/tiempo total=" +
                                          deadline.Elapsed.TotalSeconds.ToString("F2", CultureInfo.InvariantCulture) +
                                          " s; cancelada=" + cancelled());
            if (data != IntPtr.Zero)
                Marshal.FreeHGlobal(data);
            Release(ref query);
            Release(ref ps);
            Release(ref vs);
            Release(ref pblob);
            Release(ref vblob);
            Release(ref rtv);
            Release(ref texture);
            Release(ref context);
            Release(ref device);
            Release(ref swap);
            Release(ref adapter);
            Release(ref factory);
        }
    }
}
public sealed class GpuLoadForm : AuditTestForm
{
    readonly ComboBox selector = new ComboBox { Dock = DockStyle.Top, DropDownStyle = ComboBoxStyle.DropDownList };
    readonly Label status = new Label { Dock = DockStyle.Top, Height = 120, AutoSize = false };
    readonly Panel view = new Panel { Dock = DockStyle.Fill, BackColor = Color.Black };
    readonly Button start = new Button { Text = "Iniciar · máximo 30 s", AutoSize = true },
                    stop = new Button { Text = "Detener", AutoSize = true, Enabled = false };
    readonly TextBox result = new TextBox { Dock = DockStyle.Bottom,
                                            Height = 125,
                                            Multiline = true,
                                            ReadOnly = true,
                                            ScrollBars = ScrollBars.Vertical,
                                            BackColor = Color.FromArgb(16, 26, 40),
                                            ForeColor = Color.WhiteSmoke,
                                            Font = new Font("Segoe UI", 10) };
    readonly System.Windows.Forms.Timer timer = new System.Windows.Forms.Timer();
    Thread worker;
    volatile bool cancel;
    bool closePending;
    string output;
    readonly object sync = new object();
    int frames;
    double elapsed;
    public GpuLoadForm() : base("GPU · Esfuerzo y rendimiento · máximo 30 segundos")
    {
        Size = new Size(1100, 820);
        MinimumSize = new Size(760, 600);
        KeyPreview = true;
        selector.BackColor = Color.FromArgb(32, 55, 72);
        selector.ForeColor = Color.WhiteSmoke;
        selector.DropDownWidth = 900;
        start.BackColor = stop.BackColor = Color.FromArgb(32, 55, 72);
        start.ForeColor = stop.ForeColor = Color.WhiteSmoke;
        status.Font = new Font("Segoe UI", 10);
        FlowLayoutPanel buttons = new FlowLayoutPanel { Dock = DockStyle.Top, Height = 50 };
        buttons.Controls.Add(start);
        buttons.Controls.Add(stop);
        status.Text = "Selecciona la GPU por nombre. Integrada/dedicada procede de DXCore; si Windows no publica el " +
                      "tipo se indica.\r\nCarga 3D D3D11 a 1280×720, hasta 30 s. Detener o Esc cancela. La " +
                      "preparación cuenta dentro del límite.\r\nLa prueba no aprueba automáticamente ni mide " +
                      "temperatura. En híbridos prueba cada adaptador por separado.";
        Controls.Add(view);
        Controls.Add(result);
        Controls.Add(buttons);
        Controls.Add(selector);
        Controls.Add(status);
        Shown += delegate
        {
            try
            {
                foreach (AuditGpu gpu in GpuNative.Enumerate())
                    selector.Items.Add(gpu);
                if (selector.Items.Count > 0)
                    selector.SelectedIndex = 0;
                else
                {
                    start.Enabled = false;
                    result.Text = "No hay GPU hardware disponible. Revisa controladores o sesión remota.";
                }
            }
            catch (Exception ex)
            {
                start.Enabled = false;
                result.Text = ex.Message;
                AuditTestLog.Write("gpu", "Enumeración no disponible", ex);
            }
        };
        start.Click += delegate
        {
            if (worker != null || selector.SelectedItem == null)
                return;
            AuditGpu gpu = (AuditGpu)selector.SelectedItem;
            IntPtr handle = view.Handle;
            cancel = false;
            output = null;
            frames = 0;
            elapsed = 0;
            start.Enabled = false;
            selector.Enabled = false;
            stop.Enabled = true;
            result.Text = "Preparando Direct3D 11…";
            worker = new Thread(delegate() {
                string text;
                try
                {text=GpuNative.Run(gpu,handle,delegate{
                        return cancel;},delegate(int count,double seconds){lock(sync){frames=count;elapsed=seconds;
                }
            });
        }
        catch (Exception ex)
        {
            text = "ERROR · " + ex.Message + "\r\nSin resultado válido; revisa el log.";
            AuditTestLog.Write("gpu", "Fallo de la prueba", ex);
        }
        AuditTestLog.Write("gpu", text);
        lock (sync)
        {
            output = text;
        }
    });
    worker.IsBackground = true;
    worker.Start();
    timer.Start();
};
stop.Click += delegate
{
    cancel = true;
    stop.Enabled = false;
    result.Text = "Deteniendo carga…";
};
KeyDown += delegate(object sender, KeyEventArgs e)
{
    if (e.KeyCode == Keys.Escape)
    {
        e.Handled = true;
        e.SuppressKeyPress = true;
        if (worker != null)
        {
            cancel = true;
        }
        else
            Close();
    }
};
timer.Interval = 100;
timer.Tick += delegate
{
    string text;
    lock (sync)
    {
        text = output;
        if (text == null)
            result.Text =
                "Prueba activa: " + elapsed.ToString("F1") + " / 30 s · " + frames + " fotogramas completados";
    }
    if (worker != null && !worker.IsAlive)
    {
        worker = null;
        timer.Stop();
        result.Text = text ?? "Sin resultado";
        stop.Enabled = false;
        selector.Enabled = true;
        start.Enabled = selector.Items.Count > 0;
        if (closePending)
            Close();
    }
};
FormClosing += delegate(object sender, FormClosingEventArgs e)
{
    if (worker != null && worker.IsAlive)
    {
        cancel = true;
        closePending = true;
        e.Cancel = true;
        result.Text = "Cancelando y liberando GPU…";
    }
};
FormClosed += delegate
{
    timer.Dispose();
};
}
}
