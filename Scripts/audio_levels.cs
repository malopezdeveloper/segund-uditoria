// Shared Windows audio and wireless automation; credentials never enter logs or command lines.
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using System.Xml;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
class AudioEnumerator
{
}
[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEnumerator
{
    [PreserveSig]
    int EnumAudioEndpoints(int flow, uint state, out IntPtr collection);
    [PreserveSig]
    int GetDefaultAudioEndpoint(int flow, int role, out IAudioDevice device);
}
[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioDevice
{
    [PreserveSig]
    int Activate(ref Guid iid, uint context, IntPtr activation,
                 [MarshalAs(UnmanagedType.Interface)] out IAudioVolume volume);
    [PreserveSig]
    int OpenPropertyStore(uint mode, out IntPtr store);
    [PreserveSig]
    int GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
    [PreserveSig]
    int GetState(out uint state);
}
[ComImport, Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioVolume
{
    [PreserveSig]
    int RegisterControlChangeNotify(IntPtr notify);
    [PreserveSig]
    int UnregisterControlChangeNotify(IntPtr notify);
    [PreserveSig]
    int GetChannelCount(out uint count);
    [PreserveSig]
    int SetMasterVolumeLevel(float db, ref Guid context);
    [PreserveSig]
    int SetMasterVolumeLevelScalar(float value, ref Guid context);
    [PreserveSig]
    int GetMasterVolumeLevel(out float db);
    [PreserveSig]
    int GetMasterVolumeLevelScalar(out float value);
    [PreserveSig]
    int SetChannelVolumeLevel(uint channel, float value, ref Guid context);
    [PreserveSig]
    int SetChannelVolumeLevelScalar(uint channel, float value, ref Guid context);
    [PreserveSig]
    int GetChannelVolumeLevel(uint channel, out float value);
    [PreserveSig]
    int GetChannelVolumeLevelScalar(uint channel, out float value);
    [PreserveSig]
    int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, ref Guid context);
    [PreserveSig]
    int GetMute([MarshalAs(UnmanagedType.Bool)] out bool mute);
}
public sealed class AudioTestLevels : IDisposable
{
    sealed class Saved
    {
        public IAudioVolume Volume;
        public float Level;
        public bool Mute;
    }
    readonly Dictionary<string, Saved> saved = new Dictionary<string, Saved>();
    readonly bool capture;
    public AudioTestLevels(bool input)
    {
        capture = input;
    }
    static void Check(int hr)
    {
        Marshal.ThrowExceptionForHR(hr);
    }
    public void Maximize()
    {
        IAudioEnumerator enumerator = null;
        bool foundCapture = false;
        try
        {
            enumerator = (IAudioEnumerator) new AudioEnumerator();
            for (int flow = 0; flow <= (capture ? 1 : 0); flow++)
                for (int role = 0; role < 3; role++)
                {
                    IAudioDevice device = null;
                    IAudioVolume volume = null;
                    try
                    {
                        int hr = enumerator.GetDefaultAudioEndpoint(flow, role, out device);
                        if (hr < 0)
                            continue;
                        if (flow == 1)
                            foundCapture = true;
                        string id;
                        Check(device.GetId(out id));
                        Saved state;
                        if (!saved.TryGetValue(id, out state))
                        {
                            Guid iid = typeof(IAudioVolume).GUID;
                            Check(device.Activate(ref iid, 23, IntPtr.Zero, out volume));
                            float level;
                            bool mute;
                            Check(volume.GetMasterVolumeLevelScalar(out level));
                            Check(volume.GetMute(out mute));
                            state = new Saved { Volume = volume, Level = level, Mute = mute };
                            saved.Add(id, state);
                            volume = null;
                        }
                        Guid context = Guid.Empty;
                        Check(state.Volume.SetMute(false, ref context));
                        Check(state.Volume.SetMasterVolumeLevelScalar(1, ref context));
                        float actual;
                        bool muted;
                        Check(state.Volume.GetMasterVolumeLevelScalar(out actual));
                        Check(state.Volume.GetMute(out muted));
                        if (actual < .999f || muted)
                            throw new InvalidOperationException(
                                "El controlador no confirma volumen máximo sin silencio.");
                    }
                    finally
                    {
                        if (volume != null)
                            Marshal.ReleaseComObject(volume);
                        if (device != null)
                            Marshal.ReleaseComObject(device);
                    }
                }
            if (saved.Count == 0 || (capture && !foundCapture))
                throw new InvalidOperationException("No hay dispositivo de audio predeterminado para esta prueba.");
            AuditTestLog.Write(
                capture ? "microfono" : "audio",
                "Niveles predeterminados preparados al 100 %, sin silencio; restauración al cerrar. Dispositivos=" +
                    saved.Count);
        }
        catch (Exception ex)
        {
            AuditTestLog.Write("audio-niveles", "No se pudo preparar todo el audio", ex);
            throw;
        }
        finally
        {
            if (enumerator != null)
                Marshal.ReleaseComObject(enumerator);
        }
    }
    public void Dispose()
    {
        foreach (Saved s in saved.Values)
        {
            try
            {
                Guid context = Guid.Empty;
                Check(s.Volume.SetMasterVolumeLevelScalar(s.Level, ref context));
                Check(s.Volume.SetMute(s.Mute, ref context));
            }
            catch (Exception ex)
            {
                AuditTestLog.Write("audio-niveles", "No se pudo restaurar nivel/silencio", ex);
            }
            finally
            {
                Marshal.ReleaseComObject(s.Volume);
            }
        }
        saved.Clear();
    }
}
