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

public static class BluetoothAutoTest
{
    [StructLayout(LayoutKind.Sequential)]
    struct Find
    {
        public uint Size;
        [MarshalAs(UnmanagedType.Bool)]
        public bool Authenticated, Remembered, Unknown, Connected, Inquiry;
        public byte Timeout;
        public IntPtr Radio;
    }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct Device
    {
        public uint Size;
        public ulong Address;
        public uint Class;
        [MarshalAs(UnmanagedType.Bool)]
        public bool Connected, Remembered, Authenticated;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 16)]
        public byte[] Seen;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 16)]
        public byte[] Used;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 248)]
        public string Name;
    }
    [DllImport("bthprops.cpl", SetLastError = true)]
    static extern IntPtr BluetoothFindFirstDevice(ref Find find, ref Device device);
    [DllImport("bthprops.cpl", SetLastError = true)]
    [return:MarshalAs(UnmanagedType.Bool)]
    static extern bool BluetoothFindNextDevice(IntPtr find, ref Device device);
    [DllImport("bthprops.cpl")]
    static extern bool BluetoothFindDeviceClose(IntPtr find);
    sealed class Endpoint : EndPoint
    {
        readonly ulong address;
        public Endpoint(ulong a)
        {
            address = a;
        }
        public override AddressFamily AddressFamily
        {
            get {
                return (AddressFamily)32;
            }
        }
        public override SocketAddress Serialize()
        {
            SocketAddress result = new SocketAddress(AddressFamily, 30);
            byte[] addr = BitConverter.GetBytes(address),
                   service = new Guid("00001101-0000-1000-8000-00805f9b34fb").ToByteArray();
            for (int i = 0; i < 8; i++)
                result[2 + i] = addr[i];
            for (int i = 0; i < 16; i++)
                result[10 + i] = service[i];
            return result;
        }
        public override EndPoint Create(SocketAddress a)
        {
            return new Endpoint(address);
        }
    }
    public static bool Run(Func<bool> cancelled, Action<string> progress)
    {
        Find options = new Find { Size = (uint)Marshal.SizeOf(typeof(Find)),
                                  Authenticated = true,
                                  Remembered = true,
                                  Unknown = true,
                                  Connected = true,
                                  Inquiry = true,
                                  Timeout = 2 };
        Device device = new Device { Size = (uint)Marshal.SizeOf(typeof(Device)) };
        IntPtr find = BluetoothFindFirstDevice(ref options, ref device);
        if (find == IntPtr.Zero)
        {
            progress("PENDIENTE · sin dispositivos Bluetooth accesibles; revisa radio y visibilidad.");
            return false;
        }
        try
        {
            int count = 0;
            do
            {
                if (cancelled())
                    return false;
                progress("Bluetooth: dispositivo detectado. Comprobando enlace/servicio…");
                if (device.Connected)
                {
                    progress("PASS · Windows confirma una conexión Bluetooth activa.");
                    return true;
                }
                if (count++ < 5)
                    try
                    {
                        using (Socket socket = new Socket((AddressFamily)32, SocketType.Stream, (ProtocolType)3))
                        {
                            IAsyncResult attempt = socket.BeginConnect(new Endpoint(device.Address), null, null);
                            try
                            {
                                for (int tick = 0; tick < 30 && !cancelled(); tick++)
                                    if (attempt.AsyncWaitHandle.WaitOne(100))
                                    {
                                        socket.EndConnect(attempt);
                                        progress("PASS · conexión Bluetooth RFCOMM/SPP establecida.");
                                        return true;
                                    }
                            }
                            finally
                            {
                                attempt.AsyncWaitHandle.Close();
                            }
                        }
                    }
                    catch (SocketException ex)
                    {
                        AuditTestLog.Write("bluetooth", "Servicio RFCOMM no accesible; código=" + ex.SocketErrorCode);
                    }
                device.Size = (uint)Marshal.SizeOf(typeof(Device));
            } while (count < 16 && BluetoothFindNextDevice(find, ref device));
        }
        finally
        {
            BluetoothFindDeviceClose(find);
        }
        progress("PENDIENTE · detección sin conexión. No todos los dispositivos ofrecen RFCOMM/SPP. Usa Buscar / " +
                 "emparejar si requieren PIN/confirmación; vuelve a probar tras conectar.");
        return false;
    }
}
