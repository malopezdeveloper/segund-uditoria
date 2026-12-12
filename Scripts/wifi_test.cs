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

public static class WifiAutoTest
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct Interface
    {
        public Guid Id;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 256)]
        public string Description;
        public uint State;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct Ssid
    {
        public uint Length;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 32)]
        public byte[] Bytes;
    }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct Network
    {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 256)]
        public string Profile;
        public Ssid Ssid;
        public uint BssType, Bssids;
        [MarshalAs(UnmanagedType.Bool)]
        public bool Connectable;
        public uint Reason, PhyCount;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 8)]
        public uint[] Phys;
        [MarshalAs(UnmanagedType.Bool)]
        public bool More;
        public uint Signal;
        [MarshalAs(UnmanagedType.Bool)]
        public bool Secure;
        public uint Auth, Cipher, Flags, Reserved;
    }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct Connection
    {
        public uint Mode;
        [MarshalAs(UnmanagedType.LPWStr)]
        public string Profile;
        public IntPtr Ssid, BssidList;
        public uint BssType, Flags;
    }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct Association
    {
        public Ssid Ssid;
        public uint BssType;
        [MarshalAs(UnmanagedType.ByValArray, SizeConst = 6)]
        public byte[] Bssid;
        public uint Phy, PhyIndex, Signal, Rx, Tx;
    }
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct Current
    {
        public uint State, Mode;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 256)]
        public string Profile;
        public Association Association;
    }
    [DllImport("wlanapi.dll")]
    static extern uint WlanOpenHandle(uint version, IntPtr reserved, out uint negotiated, out IntPtr handle);
    [DllImport("wlanapi.dll")]
    static extern uint WlanCloseHandle(IntPtr handle, IntPtr reserved);
    [DllImport("wlanapi.dll")]
    static extern uint WlanEnumInterfaces(IntPtr handle, IntPtr reserved, out IntPtr list);
    [DllImport("wlanapi.dll")]
    static extern void WlanFreeMemory(IntPtr memory);
    [DllImport("wlanapi.dll")]
    static extern uint WlanScan(IntPtr handle, ref Guid id, IntPtr ssid, IntPtr ies, IntPtr reserved);
    [DllImport("wlanapi.dll")]
    static extern uint WlanGetAvailableNetworkList(IntPtr handle, ref Guid id, uint flags, IntPtr reserved,
                                                   out IntPtr list);
    [DllImport("wlanapi.dll", CharSet = CharSet.Unicode)]
    static extern uint WlanConnect(IntPtr handle, ref Guid id, ref Connection connection, IntPtr reserved);
    [DllImport("wlanapi.dll")]
    static extern uint WlanQueryInterface(IntPtr handle, ref Guid id, uint opcode, IntPtr reserved, out uint size,
                                          out IntPtr data, out uint type);
    static void Check(uint code, string action)
    {
        if (code != 0)
            throw new InvalidOperationException(action + " · Win32=" + code);
    }
    static string Text(Ssid s)
    {
        return Encoding.UTF8.GetString(s.Bytes, 0, (int)Math.Min(32, s.Length));
    }
    public static string Profile(HotspotCredentials c)
    {
        HotspotStore.Validate(c);
        XmlDocument doc = new XmlDocument();
        doc.LoadXml(
            "<WLANProfile " +
            "xmlns='http://www.microsoft.com/networking/WLAN/profile/v1'><name>Auditoria-temporal</" +
            "name><SSIDConfig><SSID><hex>00</hex></SSID></SSIDConfig><connectionType>ESS</" +
            "connectionType><connectionMode>manual</" +
            "connectionMode><MSM><security><authEncryption><authentication>open</authentication><encryption>none</" +
            "encryption><useOneX>false</useOneX></authEncryption></security></MSM></WLANProfile>");
        XmlNamespaceManager ns = new XmlNamespaceManager(doc.NameTable);
        ns.AddNamespace("w", doc.DocumentElement.NamespaceURI);
        doc.SelectSingleNode("//w:hex", ns).InnerText =
            BitConverter.ToString(Encoding.UTF8.GetBytes(c.Ssid)).Replace("-", "");
        if (c.Password.Length > 0)
        {
            doc.SelectSingleNode("//w:authentication", ns).InnerText = "WPA2PSK";
            doc.SelectSingleNode("//w:encryption", ns).InnerText = "AES";
            XmlElement key = doc.CreateElement("sharedKey", doc.DocumentElement.NamespaceURI);
            foreach (string[] part in new string[][] { new string[] { "keyType", "passPhrase" },
                                                       new string[] { "protected", "false" },
                                                       new string[] { "keyMaterial", c.Password } })
            {
                XmlElement e = doc.CreateElement(part[0], doc.DocumentElement.NamespaceURI);
                e.InnerText = part[1];
                key.AppendChild(e);
            }
            doc.SelectSingleNode("//w:security", ns).AppendChild(key);
        }
        return doc.OuterXml;
    }
    public static bool Run(Func<bool> cancelled, Action<string> progress)
    {
        uint version;
        IntPtr handle, list = IntPtr.Zero;
        Check(WlanOpenHandle(2, IntPtr.Zero, out version, out handle), "Abrir WLAN");
        try
        {
            Check(WlanEnumInterfaces(handle, IntPtr.Zero, out list), "Enumerar Wi-Fi");
            int count = Marshal.ReadInt32(list);
            HotspotCredentials configured = HotspotStore.Load();
            for (int i = 0; i < Math.Min(count, 16) && !cancelled(); i++)
            {
                Interface adapter = (Interface)Marshal.PtrToStructure(
                    IntPtr.Add(list, 8 + i * Marshal.SizeOf(typeof(Interface))), typeof(Interface));
                Guid id = adapter.Id;
                progress("Buscando redes Wi-Fi…");
                Check(WlanScan(handle, ref id, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero),
                      "Buscar redes (revisa ubicación/permisos)");
                for (int delay = 0; delay < 20 && !cancelled(); delay++)
                    Thread.Sleep(100);
                IntPtr networks = IntPtr.Zero;
                try
                {
                    Check(WlanGetAvailableNetworkList(handle, ref id, 0, IntPtr.Zero, out networks), "Leer redes");
                    List<HotspotCredentials> candidates = new List<HotspotCredentials>();
                    int n = Marshal.ReadInt32(networks);
                    for (int j = 0; j < Math.Min(n, 256); j++)
                    {
                        Network network = (Network)Marshal.PtrToStructure(
                            IntPtr.Add(networks, 8 + j * Marshal.SizeOf(typeof(Network))), typeof(Network));
                        string name = Text(network.Ssid);
                        if (!network.Connectable)
                            continue;
                        if (configured != null && name == configured.Ssid)
                            candidates.Insert(0, configured);
                        else if (!network.Secure && name.Length > 0)
                            candidates.Add(new HotspotCredentials { Ssid = name, Password = "" });
                    }
                    int tried = 0;
                    foreach (HotspotCredentials c in candidates)
                    {
                        if (cancelled() || tried++ >= 3)
                            break;
                        progress("Conectando Wi-Fi (perfil temporal; no se guarda contraseña en Windows)…");
                        Connection connect = new Connection { Mode = 1, Profile = Profile(c), BssType = 1 };
                        uint code = WlanConnect(handle, ref id, ref connect, IntPtr.Zero);
                        if (code != 0)
                        {
                            AuditTestLog.Write("wifi", "Conexión rechazada; Win32=" + code);
                            continue;
                        }
                        for (int tick = 0; tick < 100 && !cancelled(); tick++)
                        {
                            Thread.Sleep(100);
                            IntPtr data = IntPtr.Zero;
                            uint size, type;
                            uint hr = WlanQueryInterface(handle, ref id, 7, IntPtr.Zero, out size, out data, out type);
                            try
                            {
                                if (hr == 0 && size >= Marshal.SizeOf(typeof(Current)))
                                {
                                    Current state = (Current)Marshal.PtrToStructure(data, typeof(Current));
                                    if (state.State == 1 && Text(state.Association.Ssid) == c.Ssid && Communicate(id))
                                    {
                                        progress("PASS · Wi-Fi conectado y comunicación verificada en ese adaptador.");
                                        return true;
                                    }
                                }
                            }
                            finally
                            {
                                if (data != IntPtr.Zero)
                                    WlanFreeMemory(data);
                            }
                        }
                    }
                }
                finally
                {
                    if (networks != IntPtr.Zero)
                        WlanFreeMemory(networks);
                }
            }
            progress("PENDIENTE · no se logró conexión Wi-Fi con comunicación. Revisa hotspot, clave WPA2 y permisos " +
                     "de ubicación.");
            return false;
        }
        finally
        {
            if (list != IntPtr.Zero)
                WlanFreeMemory(list);
            WlanCloseHandle(handle, IntPtr.Zero);
        }
    }
    [DllImport("iphlpapi.dll")]
    static extern uint SendARP(uint destination, uint source, byte[] mac, ref uint length);
    static bool Communicate(Guid adapter)
    {
        foreach (NetworkInterface nic in NetworkInterface.GetAllNetworkInterfaces())
        {
            Guid id;
            if (!Guid.TryParse(nic.Id, out id) || id != adapter || nic.OperationalStatus != OperationalStatus.Up)
                continue;
            IPInterfaceProperties properties = nic.GetIPProperties();
            foreach (GatewayIPAddressInformation gateway in properties.GatewayAddresses)
                if (gateway.Address.AddressFamily == AddressFamily.InterNetwork)
                {
                    foreach (UnicastIPAddressInformation local in properties.UnicastAddresses)
                        if (local.Address.AddressFamily == AddressFamily.InterNetwork)
                        {
                            byte[] mac = new byte[6];
                            uint length = 6;
                            if (SendARP(BitConverter.ToUInt32(gateway.Address.GetAddressBytes(), 0),
                                        BitConverter.ToUInt32(local.Address.GetAddressBytes(), 0), mac,
                                        ref length) == 0 &&
                                length == 6)
                                return true;
                            using (Socket socket =
                                       new Socket(AddressFamily.InterNetwork, SocketType.Stream, ProtocolType.Tcp))
                            {
                                socket.Bind(new IPEndPoint(local.Address, 0));
                                IAsyncResult attempt = socket.BeginConnect(gateway.Address, 80, null, null);
                                try
                                {
                                    if (attempt.AsyncWaitHandle.WaitOne(500))
                                    {
                                        try
                                        {
                                            socket.EndConnect(attempt);
                                            return true;
                                        }
                                        catch (SocketException ex)
                                        {
                                            if (ex.SocketErrorCode == SocketError.ConnectionRefused)
                                                return true;
                                        }
                                    }
                                }
                                finally
                                {
                                    attempt.AsyncWaitHandle.Close();
                                }
                            }
                        }
                }
        }
        return false;
    }
}
