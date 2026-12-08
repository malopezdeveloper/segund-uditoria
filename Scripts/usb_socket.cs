// Read-only socket metadata: distinguish user connectors, internal USB functions and companion buses.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.Win32.SafeHandles;
public sealed class UsbSocketNode {
 public uint Instance,Parent;public string Id,Name,Service,Location,LocationInfo;public bool Started,Removable;public UsbConnector Connector;
 public bool Root {get{return (Id??"").IndexOf("ROOT_HUB",StringComparison.OrdinalIgnoreCase)>=0;}}
}
public sealed class UsbConnector {
 public bool Known,External,TypeC;public string Key;
}
public static class UsbSocketRules {
 public static bool Eligible(UsbSocketNode node){if(node.Root||!node.Started)return false;if(node.Connector!=null && node.Connector.Known)return node.Connector.External;
  // Firmware may omit connector metadata. Removability is fallback evidence, not a count of functions.
  string name=(node.Name??"").ToUpperInvariant();return node.Removable && !name.Contains("BLUETOOTH") && !name.Contains("WEBCAM") && !name.Contains("INTEGRATED CAMERA") && !name.Contains("FINGERPRINT");
 }
 public static List<PortConnection> Group(List<UsbSocketNode> nodes){
  Dictionary<uint,UsbSocketNode> map=new Dictionary<uint,UsbSocketNode>();foreach(UsbSocketNode node in nodes)map[node.Instance]=node;
  Dictionary<string,PortConnection> grouped=new Dictionary<string,PortConnection>(StringComparer.OrdinalIgnoreCase);
  foreach(UsbSocketNode node in nodes){if(!node.Started||node.Root)continue;UsbSocketNode root=null,current=node;HashSet<uint> visited=new HashSet<uint>();
   while(current!=null && visited.Add(current.Instance)){if(Eligible(current))root=current;UsbSocketNode parent;if(!map.TryGetValue(current.Parent,out parent))break;current=parent;}
   if(root==null)continue;string location=root.Connector!=null && root.Connector.Known?root.Connector.Key:root.Location;
   if(String.IsNullOrWhiteSpace(location))continue;string key="USB:"+location.ToUpperInvariant();
   if(!grouped.ContainsKey(key))grouped[key]=new PortConnection(key,"USB",root.Name,"USB externo en comunicación · "+root.Name,true){StableSocket=root.Connector!=null && root.Connector.Known && !String.IsNullOrWhiteSpace(root.Connector.Key),LocationKey=String.IsNullOrWhiteSpace(root.Location)?null:"USB:"+root.Location.ToUpperInvariant(),SocketKind=root.Connector!=null && root.Connector.Known?(root.Connector.TypeC?"USB-C":"USB-A"):null};
  }
  return new List<PortConnection>(grouped.Values);
 }
 public static string Canonical(IEnumerable<string> aliases){string best=null;foreach(string value in aliases){string key=(value??"").ToUpperInvariant().Replace("\\\\?\\","").Replace("\\??\\","");if(best==null||String.CompareOrdinal(key,best)<0)best=key;}return best;}
}
public static class UsbConnectorNative {
 private static Guid HubGuid=new Guid("f18a0e88-c30c-11d0-8815-00a0c906bed8");
 private static readonly Dictionary<string,UsbConnector> cache=new Dictionary<string,UsbConnector>(StringComparer.OrdinalIgnoreCase);
 [DllImport("cfgmgr32.dll",CharSet=CharSet.Unicode)]private static extern uint CM_Get_Device_Interface_List_Size(out uint size,ref Guid cls,string id,uint flags);
 [DllImport("cfgmgr32.dll",CharSet=CharSet.Unicode)]private static extern uint CM_Get_Device_Interface_List(ref Guid cls,string id,[Out]char[] output,uint size,uint flags);
 [DllImport("kernel32.dll",CharSet=CharSet.Unicode,SetLastError=true)]private static extern SafeFileHandle CreateFile(string path,uint access,uint sharing,IntPtr security,uint disposition,uint flags,IntPtr template);
 [DllImport("kernel32.dll",SetLastError=true)]private static extern bool DeviceIoControl(SafeFileHandle file,uint code,byte[] input,int inputSize,[Out]byte[] output,int outputSize,out uint returned,IntPtr overlapped);
 public const uint ConnectorIoctl=(0x22u<<16)|(278u<<2); // USB_GET_PORT_CONNECTOR_PROPERTIES, FILE_ANY_ACCESS; never cycle/reset a port.
 private static readonly object gate=new object();
 public static UsbConnector Read(string parentId,string location,string locationInfo){lock(gate){return ReadCore(parentId,location,locationInfo);}}
 private static UsbConnector ReadCore(string parentId,string location,string locationInfo){
  string cacheKey=parentId+"|"+location;UsbConnector found;if(cache.TryGetValue(cacheKey,out found))return found;
  UsbConnector unknown=new UsbConnector();uint port=0;Match number=Regex.Match(locationInfo??"",@"Port_#(\d+)",RegexOptions.IgnoreCase);
  if(number.Success)UInt32.TryParse(number.Groups[1].Value,out port);else {number=Regex.Match(location??"",@"#USB\(([0-9a-f]+)\)$",RegexOptions.IgnoreCase);if(number.Success)UInt32.TryParse(number.Groups[1].Value,NumberStyles.HexNumber,CultureInfo.InvariantCulture,out port);}
  if(port==0||port>255||String.IsNullOrWhiteSpace(parentId))return unknown;
  uint length;if(CM_Get_Device_Interface_List_Size(out length,ref HubGuid,parentId,0)!=0||length<2||length>32768)return unknown;
  char[] names=new char[length];if(CM_Get_Device_Interface_List(ref HubGuid,parentId,names,length,0)!=0)return unknown;string path=new string(names).Split('\0')[0];if(path.Length==0)return unknown;
  using(SafeFileHandle hub=CreateFile(path,0,3,IntPtr.Zero,3,0,IntPtr.Zero)){
   if(hub.IsInvalid)return unknown;List<string> aliases=new List<string>{path+"|"+port};uint flags=0;
   for(ushort companion=0;companion<16;companion++){byte[] input=new byte[16384],output=new byte[16384];Array.Copy(BitConverter.GetBytes(port),input,4);Array.Copy(BitConverter.GetBytes(companion),0,input,12,2);uint returned;
    if(!DeviceIoControl(hub,ConnectorIoctl,input,input.Length,output,output.Length,out returned,IntPtr.Zero)||returned<18){if(companion==0)return unknown;break;}
    flags=BitConverter.ToUInt32(output,8);ushort otherPort=BitConverter.ToUInt16(output,14);if(otherPort==0)break;
    string otherHub=Encoding.Unicode.GetString(output,16,(int)Math.Min(returned-16,(uint)output.Length-16)).Split('\0')[0];if(otherHub.Length==0)break;aliases.Add(otherHub+"|"+otherPort);
   }
   found=new UsbConnector{Known=true,External=(flags&1)!=0,TypeC=(flags&8)!=0,Key=UsbSocketRules.Canonical(aliases)};cache[cacheKey]=found;return found;
  }
 }
}
