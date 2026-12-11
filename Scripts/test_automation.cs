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

[ComImport,Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]class AudioEnumerator {}
[ComImport,Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]interface IAudioEnumerator {
 [PreserveSig]int EnumAudioEndpoints(int flow,uint state,out IntPtr collection);
 [PreserveSig]int GetDefaultAudioEndpoint(int flow,int role,out IAudioDevice device);
}
[ComImport,Guid("D666063F-1587-4E43-81F1-B948E807363F"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]interface IAudioDevice {
 [PreserveSig]int Activate(ref Guid iid,uint context,IntPtr activation,[MarshalAs(UnmanagedType.Interface)]out IAudioVolume volume);
 [PreserveSig]int OpenPropertyStore(uint mode,out IntPtr store);
 [PreserveSig]int GetId([MarshalAs(UnmanagedType.LPWStr)]out string id);
 [PreserveSig]int GetState(out uint state);
}
[ComImport,Guid("5CDF2C82-841E-4546-9722-0CF74078229A"),InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]interface IAudioVolume {
 [PreserveSig]int RegisterControlChangeNotify(IntPtr notify);[PreserveSig]int UnregisterControlChangeNotify(IntPtr notify);
 [PreserveSig]int GetChannelCount(out uint count);[PreserveSig]int SetMasterVolumeLevel(float db,ref Guid context);
 [PreserveSig]int SetMasterVolumeLevelScalar(float value,ref Guid context);[PreserveSig]int GetMasterVolumeLevel(out float db);
 [PreserveSig]int GetMasterVolumeLevelScalar(out float value);[PreserveSig]int SetChannelVolumeLevel(uint channel,float value,ref Guid context);
 [PreserveSig]int SetChannelVolumeLevelScalar(uint channel,float value,ref Guid context);[PreserveSig]int GetChannelVolumeLevel(uint channel,out float value);
 [PreserveSig]int GetChannelVolumeLevelScalar(uint channel,out float value);[PreserveSig]int SetMute([MarshalAs(UnmanagedType.Bool)]bool mute,ref Guid context);
 [PreserveSig]int GetMute([MarshalAs(UnmanagedType.Bool)]out bool mute);
}
public sealed class AudioTestLevels:IDisposable {
 sealed class Saved {public IAudioVolume Volume;public float Level;public bool Mute;}
 readonly Dictionary<string,Saved> saved=new Dictionary<string,Saved>();readonly bool capture;
 public AudioTestLevels(bool input){capture=input;}
 static void Check(int hr){Marshal.ThrowExceptionForHR(hr);}
 public void Maximize(){IAudioEnumerator enumerator=null;bool foundCapture=false;try{enumerator=(IAudioEnumerator)new AudioEnumerator();for(int flow=0;flow<=(capture?1:0);flow++)for(int role=0;role<3;role++){
  IAudioDevice device=null;IAudioVolume volume=null;try{int hr=enumerator.GetDefaultAudioEndpoint(flow,role,out device);if(hr<0)continue;if(flow==1)foundCapture=true;string id;Check(device.GetId(out id));Saved state;
   if(!saved.TryGetValue(id,out state)){Guid iid=typeof(IAudioVolume).GUID;Check(device.Activate(ref iid,23,IntPtr.Zero,out volume));float level;bool mute;Check(volume.GetMasterVolumeLevelScalar(out level));Check(volume.GetMute(out mute));state=new Saved{Volume=volume,Level=level,Mute=mute};saved.Add(id,state);volume=null;}
   Guid context=Guid.Empty;Check(state.Volume.SetMute(false,ref context));Check(state.Volume.SetMasterVolumeLevelScalar(1,ref context));float actual;bool muted;Check(state.Volume.GetMasterVolumeLevelScalar(out actual));Check(state.Volume.GetMute(out muted));if(actual<.999f || muted)throw new InvalidOperationException("El controlador no confirma volumen máximo sin silencio.");
  }finally{if(volume!=null)Marshal.ReleaseComObject(volume);if(device!=null)Marshal.ReleaseComObject(device);}}
  if(saved.Count==0 || (capture && !foundCapture))throw new InvalidOperationException("No hay dispositivo de audio predeterminado para esta prueba.");
  AuditTestLog.Write(capture?"microfono":"audio","Niveles predeterminados preparados al 100 %, sin silencio; restauración al cerrar. Dispositivos="+saved.Count);
 }catch(Exception ex){AuditTestLog.Write("audio-niveles","No se pudo preparar todo el audio",ex);throw;}finally{if(enumerator!=null)Marshal.ReleaseComObject(enumerator);}}
 public void Dispose(){foreach(Saved s in saved.Values){try{Guid context=Guid.Empty;Check(s.Volume.SetMasterVolumeLevelScalar(s.Level,ref context));Check(s.Volume.SetMute(s.Mute,ref context));}catch(Exception ex){AuditTestLog.Write("audio-niveles","No se pudo restaurar nivel/silencio",ex);}finally{Marshal.ReleaseComObject(s.Volume);}}saved.Clear();}
}
public sealed class HotspotCredentials {public string Ssid,Password;}
public static class HotspotStore {
 public static string DirectoryPath {get{string log=AuditTestLog.PathName;if(String.IsNullOrEmpty(log))throw new InvalidOperationException("Se necesita log para localizar la configuración portátil.");return Directory.GetParent(Path.GetDirectoryName(Path.GetFullPath(log))).FullName;}}
 static string FilePath {get{return Path.Combine(DirectoryPath,"wifi_auditoria.enc");}}
 static string KeyPath {get{return Path.Combine(DirectoryPath,"wifi_auditoria.key");}}
 public static void Validate(HotspotCredentials c){int bytes=Encoding.UTF8.GetByteCount(c.Ssid??"");if(bytes<1||bytes>32)throw new ArgumentException("El SSID debe ocupar entre 1 y 32 bytes UTF-8.");if(c.Password.Length!=0 && (c.Password.Length<8||c.Password.Length>63))throw new ArgumentException("La contraseña WPA2 debe tener de 8 a 63 caracteres; vacía para red abierta.");foreach(char ch in c.Password)if(ch<32||ch>126)throw new ArgumentException("Usa una contraseña WPA2 de caracteres ASCII imprimibles.");}
 public static void Save(HotspotCredentials c){Validate(c);byte[] key;key=File.Exists(KeyPath)?File.ReadAllBytes(KeyPath):null;if(key==null||key.Length!=32){key=new byte[32];using(RandomNumberGenerator rng=RandomNumberGenerator.Create())rng.GetBytes(key);File.WriteAllBytes(KeyPath,key);}XmlDocument doc=new XmlDocument();XmlElement root=doc.CreateElement("hotspot");doc.AppendChild(root);root.SetAttribute("ssid",c.Ssid);root.SetAttribute("password",c.Password);using(Aes aes=Aes.Create()){aes.Key=key;aes.GenerateIV();using(MemoryStream data=new MemoryStream()){data.Write(aes.IV,0,16);using(CryptoStream crypto=new CryptoStream(data,aes.CreateEncryptor(),CryptoStreamMode.Write)){byte[] bytes=Encoding.UTF8.GetBytes(doc.OuterXml);crypto.Write(bytes,0,bytes.Length);crypto.FlushFinalBlock();File.WriteAllBytes(FilePath,data.ToArray());}}}}
 public static HotspotCredentials Load(){if(!File.Exists(FilePath))return null;byte[] data=File.ReadAllBytes(FilePath);if(data.Length<32)throw new InvalidDataException("Configuración Wi-Fi dañada");using(Aes aes=Aes.Create()){aes.Key=File.ReadAllBytes(KeyPath);byte[] iv=new byte[16];Array.Copy(data,iv,16);aes.IV=iv;using(MemoryStream input=new MemoryStream(data,16,data.Length-16))using(CryptoStream crypto=new CryptoStream(input,aes.CreateDecryptor(),CryptoStreamMode.Read))using(StreamReader reader=new StreamReader(crypto,Encoding.UTF8)){XmlDocument doc=new XmlDocument{XmlResolver=null};doc.LoadXml(reader.ReadToEnd());HotspotCredentials c=new HotspotCredentials{Ssid=doc.DocumentElement.GetAttribute("ssid"),Password=doc.DocumentElement.GetAttribute("password")};Validate(c);return c;}}}
 public static void Delete(){if(File.Exists(FilePath))File.Delete(FilePath);if(File.Exists(KeyPath))File.Delete(KeyPath);}
}
public static class HotspotEditor {
 public static void Edit(Form owner){using(Form dialog=new Form{Text="Configurar punto de acceso",Size=new Size(650,300),StartPosition=FormStartPosition.CenterParent}){
  TableLayoutPanel table=new TableLayoutPanel{Dock=DockStyle.Fill,ColumnCount=2,RowCount=4,Padding=new Padding(12)};TextBox ssid=new TextBox{Dock=DockStyle.Fill},password=new TextBox{Dock=DockStyle.Fill,UseSystemPasswordChar=true};HotspotCredentials old=null;try{old=HotspotStore.Load();}catch{AuditTestLog.Write("wifi","Configuración dañada; permite renovarla sin exponer credenciales.");}if(old!=null){ssid.Text=old.Ssid;password.Text=old.Password;}
  table.Controls.Add(new Label{Text="Nombre de red (SSID)",AutoSize=true},0,0);table.Controls.Add(ssid,1,0);table.Controls.Add(new Label{Text="Contraseña WPA2",AutoSize=true},0,1);table.Controls.Add(password,1,1);
  table.Controls.Add(new Label{Text="Se recuerda en el USB. Conserva juntos los archivos wifi_auditoria.enc y .key. Contraseña vacía = red abierta. No se guarda en el PC auditado.",AutoSize=true,MaximumSize=new Size(400,0)},1,2);
  FlowLayoutPanel buttons=new FlowLayoutPanel{Dock=DockStyle.Fill,AutoSize=true};Button save=new Button{Text="Guardar",AutoSize=true},delete=new Button{Text="Borrar",AutoSize=true};save.Click+=delegate{try{HotspotStore.Save(new HotspotCredentials{Ssid=ssid.Text,Password=password.Text});dialog.Close();}catch(Exception ex){MessageBox.Show(dialog,ex.Message,"Configuración Wi-Fi");}};delete.Click+=delegate{HotspotStore.Delete();dialog.Close();};buttons.Controls.Add(save);buttons.Controls.Add(delete);table.Controls.Add(buttons,1,3);dialog.Controls.Add(table);dialog.ShowDialog(owner);
 }}
}
public static class WifiAutoTest {
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]struct Interface {public Guid Id;[MarshalAs(UnmanagedType.ByValTStr,SizeConst=256)]public string Description;public uint State;}
 [StructLayout(LayoutKind.Sequential)]struct Ssid {public uint Length;[MarshalAs(UnmanagedType.ByValArray,SizeConst=32)]public byte[] Bytes;}
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]struct Network { [MarshalAs(UnmanagedType.ByValTStr,SizeConst=256)]public string Profile;public Ssid Ssid;public uint BssType,Bssids;[MarshalAs(UnmanagedType.Bool)]public bool Connectable;public uint Reason,PhyCount;[MarshalAs(UnmanagedType.ByValArray,SizeConst=8)]public uint[] Phys;[MarshalAs(UnmanagedType.Bool)]public bool More;public uint Signal;[MarshalAs(UnmanagedType.Bool)]public bool Secure;public uint Auth,Cipher,Flags,Reserved;}
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]struct Connection {public uint Mode;[MarshalAs(UnmanagedType.LPWStr)]public string Profile;public IntPtr Ssid,BssidList;public uint BssType,Flags;}
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]struct Association {public Ssid Ssid;public uint BssType;[MarshalAs(UnmanagedType.ByValArray,SizeConst=6)]public byte[] Bssid;public uint Phy,PhyIndex,Signal,Rx,Tx;}
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]struct Current {public uint State,Mode;[MarshalAs(UnmanagedType.ByValTStr,SizeConst=256)]public string Profile;public Association Association;}
 [DllImport("wlanapi.dll")]static extern uint WlanOpenHandle(uint version,IntPtr reserved,out uint negotiated,out IntPtr handle);
 [DllImport("wlanapi.dll")]static extern uint WlanCloseHandle(IntPtr handle,IntPtr reserved);
 [DllImport("wlanapi.dll")]static extern uint WlanEnumInterfaces(IntPtr handle,IntPtr reserved,out IntPtr list);
 [DllImport("wlanapi.dll")]static extern void WlanFreeMemory(IntPtr memory);
 [DllImport("wlanapi.dll")]static extern uint WlanScan(IntPtr handle,ref Guid id,IntPtr ssid,IntPtr ies,IntPtr reserved);
 [DllImport("wlanapi.dll")]static extern uint WlanGetAvailableNetworkList(IntPtr handle,ref Guid id,uint flags,IntPtr reserved,out IntPtr list);
 [DllImport("wlanapi.dll",CharSet=CharSet.Unicode)]static extern uint WlanConnect(IntPtr handle,ref Guid id,ref Connection connection,IntPtr reserved);
 [DllImport("wlanapi.dll")]static extern uint WlanQueryInterface(IntPtr handle,ref Guid id,uint opcode,IntPtr reserved,out uint size,out IntPtr data,out uint type);
 static void Check(uint code,string action){if(code!=0)throw new InvalidOperationException(action+" · Win32="+code);}
 static string Text(Ssid s){return Encoding.UTF8.GetString(s.Bytes,0,(int)Math.Min(32,s.Length));}
 public static string Profile(HotspotCredentials c){HotspotStore.Validate(c);XmlDocument doc=new XmlDocument();doc.LoadXml("<WLANProfile xmlns='http://www.microsoft.com/networking/WLAN/profile/v1'><name>Auditoria-temporal</name><SSIDConfig><SSID><hex>00</hex></SSID></SSIDConfig><connectionType>ESS</connectionType><connectionMode>manual</connectionMode><MSM><security><authEncryption><authentication>open</authentication><encryption>none</encryption><useOneX>false</useOneX></authEncryption></security></MSM></WLANProfile>");XmlNamespaceManager ns=new XmlNamespaceManager(doc.NameTable);ns.AddNamespace("w",doc.DocumentElement.NamespaceURI);doc.SelectSingleNode("//w:hex",ns).InnerText=BitConverter.ToString(Encoding.UTF8.GetBytes(c.Ssid)).Replace("-","");if(c.Password.Length>0){doc.SelectSingleNode("//w:authentication",ns).InnerText="WPA2PSK";doc.SelectSingleNode("//w:encryption",ns).InnerText="AES";XmlElement key=doc.CreateElement("sharedKey",doc.DocumentElement.NamespaceURI);foreach(string[] part in new string[][]{new string[]{"keyType","passPhrase"},new string[]{"protected","false"},new string[]{"keyMaterial",c.Password}}){XmlElement e=doc.CreateElement(part[0],doc.DocumentElement.NamespaceURI);e.InnerText=part[1];key.AppendChild(e);}doc.SelectSingleNode("//w:security",ns).AppendChild(key);}return doc.OuterXml;}
 public static bool Run(Func<bool> cancelled,Action<string> progress){uint version;IntPtr handle,list=IntPtr.Zero;Check(WlanOpenHandle(2,IntPtr.Zero,out version,out handle),"Abrir WLAN");try{Check(WlanEnumInterfaces(handle,IntPtr.Zero,out list),"Enumerar Wi-Fi");int count=Marshal.ReadInt32(list);HotspotCredentials configured=HotspotStore.Load();for(int i=0;i<Math.Min(count,16) && !cancelled();i++){
  Interface adapter=(Interface)Marshal.PtrToStructure(IntPtr.Add(list,8+i*Marshal.SizeOf(typeof(Interface))),typeof(Interface));Guid id=adapter.Id;progress("Buscando redes Wi-Fi…");Check(WlanScan(handle,ref id,IntPtr.Zero,IntPtr.Zero,IntPtr.Zero),"Buscar redes (revisa ubicación/permisos)");for(int delay=0;delay<20&&!cancelled();delay++)Thread.Sleep(100);IntPtr networks=IntPtr.Zero;
  try{Check(WlanGetAvailableNetworkList(handle,ref id,0,IntPtr.Zero,out networks),"Leer redes");List<HotspotCredentials> candidates=new List<HotspotCredentials>();int n=Marshal.ReadInt32(networks);for(int j=0;j<Math.Min(n,256);j++){Network network=(Network)Marshal.PtrToStructure(IntPtr.Add(networks,8+j*Marshal.SizeOf(typeof(Network))),typeof(Network));string name=Text(network.Ssid);if(!network.Connectable)continue;if(configured!=null && name==configured.Ssid)candidates.Insert(0,configured);else if(!network.Secure&&name.Length>0)candidates.Add(new HotspotCredentials{Ssid=name,Password=""});}
   int tried=0;foreach(HotspotCredentials c in candidates){if(cancelled()||tried++>=3)break;progress("Conectando Wi-Fi (perfil temporal; no se guarda contraseña en Windows)…");Connection connect=new Connection{Mode=1,Profile=Profile(c),BssType=1};uint code=WlanConnect(handle,ref id,ref connect,IntPtr.Zero);if(code!=0){AuditTestLog.Write("wifi","Conexión rechazada; Win32="+code);continue;}for(int tick=0;tick<100&&!cancelled();tick++){Thread.Sleep(100);IntPtr data=IntPtr.Zero;uint size,type;uint hr=WlanQueryInterface(handle,ref id,7,IntPtr.Zero,out size,out data,out type);try{if(hr==0 && size>=Marshal.SizeOf(typeof(Current))){Current state=(Current)Marshal.PtrToStructure(data,typeof(Current));if(state.State==1 && Text(state.Association.Ssid)==c.Ssid && Communicate(id)){progress("PASS · Wi-Fi conectado y comunicación verificada en ese adaptador.");return true;}}}finally{if(data!=IntPtr.Zero)WlanFreeMemory(data);}}
   }
  }finally{if(networks!=IntPtr.Zero)WlanFreeMemory(networks);}
 }progress("PENDIENTE · no se logró conexión Wi-Fi con comunicación. Revisa hotspot, clave WPA2 y permisos de ubicación.");return false;}finally{if(list!=IntPtr.Zero)WlanFreeMemory(list);WlanCloseHandle(handle,IntPtr.Zero);}}
 [DllImport("iphlpapi.dll")]static extern uint SendARP(uint destination,uint source,byte[] mac,ref uint length);
 static bool Communicate(Guid adapter){foreach(NetworkInterface nic in NetworkInterface.GetAllNetworkInterfaces()){Guid id;if(!Guid.TryParse(nic.Id,out id)||id!=adapter||nic.OperationalStatus!=OperationalStatus.Up)continue;IPInterfaceProperties properties=nic.GetIPProperties();foreach(GatewayIPAddressInformation gateway in properties.GatewayAddresses)if(gateway.Address.AddressFamily==AddressFamily.InterNetwork){foreach(UnicastIPAddressInformation local in properties.UnicastAddresses)if(local.Address.AddressFamily==AddressFamily.InterNetwork){byte[] mac=new byte[6];uint length=6;if(SendARP(BitConverter.ToUInt32(gateway.Address.GetAddressBytes(),0),BitConverter.ToUInt32(local.Address.GetAddressBytes(),0),mac,ref length)==0 && length==6)return true;using(Socket socket=new Socket(AddressFamily.InterNetwork,SocketType.Stream,ProtocolType.Tcp)){socket.Bind(new IPEndPoint(local.Address,0));IAsyncResult attempt=socket.BeginConnect(gateway.Address,80,null,null);try{if(attempt.AsyncWaitHandle.WaitOne(500)){try{socket.EndConnect(attempt);return true;}catch(SocketException ex){if(ex.SocketErrorCode==SocketError.ConnectionRefused)return true;}}}finally{attempt.AsyncWaitHandle.Close();}}}}}return false;}
}
public static class BluetoothAutoTest {
 [StructLayout(LayoutKind.Sequential)]struct Find {public uint Size;[MarshalAs(UnmanagedType.Bool)]public bool Authenticated,Remembered,Unknown,Connected,Inquiry;public byte Timeout;public IntPtr Radio;}
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]struct Device {public uint Size;public ulong Address;public uint Class;[MarshalAs(UnmanagedType.Bool)]public bool Connected,Remembered,Authenticated;[MarshalAs(UnmanagedType.ByValArray,SizeConst=16)]public byte[] Seen;[MarshalAs(UnmanagedType.ByValArray,SizeConst=16)]public byte[] Used;[MarshalAs(UnmanagedType.ByValTStr,SizeConst=248)]public string Name;}
 [DllImport("bthprops.cpl",SetLastError=true)]static extern IntPtr BluetoothFindFirstDevice(ref Find find,ref Device device);
 [DllImport("bthprops.cpl",SetLastError=true)] [return:MarshalAs(UnmanagedType.Bool)]static extern bool BluetoothFindNextDevice(IntPtr find,ref Device device);
 [DllImport("bthprops.cpl")]static extern bool BluetoothFindDeviceClose(IntPtr find);
 sealed class Endpoint:EndPoint {
  readonly ulong address;public Endpoint(ulong a){address=a;}
  public override AddressFamily AddressFamily{get{return (AddressFamily)32;}}
  public override SocketAddress Serialize(){SocketAddress result=new SocketAddress(AddressFamily,30);byte[] addr=BitConverter.GetBytes(address),service=new Guid("00001101-0000-1000-8000-00805f9b34fb").ToByteArray();for(int i=0;i<8;i++)result[2+i]=addr[i];for(int i=0;i<16;i++)result[10+i]=service[i];return result;}
  public override EndPoint Create(SocketAddress a){return new Endpoint(address);}
 }
 public static bool Run(Func<bool> cancelled,Action<string> progress){Find options=new Find{Size=(uint)Marshal.SizeOf(typeof(Find)),Authenticated=true,Remembered=true,Unknown=true,Connected=true,Inquiry=true,Timeout=2};Device device=new Device{Size=(uint)Marshal.SizeOf(typeof(Device))};IntPtr find=BluetoothFindFirstDevice(ref options,ref device);if(find==IntPtr.Zero){progress("PENDIENTE · sin dispositivos Bluetooth accesibles; revisa radio y visibilidad.");return false;}try{int count=0;do{if(cancelled())return false;progress("Bluetooth: dispositivo detectado. Comprobando enlace/servicio…");if(device.Connected){progress("PASS · Windows confirma una conexión Bluetooth activa.");return true;}
  if(count++<5)try{using(Socket socket=new Socket((AddressFamily)32,SocketType.Stream,(ProtocolType)3)){IAsyncResult attempt=socket.BeginConnect(new Endpoint(device.Address),null,null);try{for(int tick=0;tick<30&&!cancelled();tick++)if(attempt.AsyncWaitHandle.WaitOne(100)){socket.EndConnect(attempt);progress("PASS · conexión Bluetooth RFCOMM/SPP establecida.");return true;}}finally{attempt.AsyncWaitHandle.Close();}}}catch(SocketException ex){AuditTestLog.Write("bluetooth","Servicio RFCOMM no accesible; código="+ex.SocketErrorCode);}
  device.Size=(uint)Marshal.SizeOf(typeof(Device));}while(count<16 && BluetoothFindNextDevice(find,ref device));
 }finally{BluetoothFindDeviceClose(find);}progress("PENDIENTE · detección sin conexión. No todos los dispositivos ofrecen RFCOMM/SPP. Usa Buscar / emparejar si requieren PIN/confirmación; vuelve a probar tras conectar.");return false;}
}
