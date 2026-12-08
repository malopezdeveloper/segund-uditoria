// Read-only RSMB/Type 8. Raw connector codes must not be interpreted as CIM codes.
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
public sealed class SmbiosConnector {
 public int Handle,ExternalType,PortType;public string Internal,External,Kind;
 public override string ToString(){return "handle="+Handle.ToString("X4")+"; internal="+Internal+"; external="+External+"; connector="+ExternalType+"; portType="+PortType+"; kind="+(Kind??"sin identificar/interno");}
}
public sealed class SmbiosPortResult {public SmbiosConnector[] Records;public string[] Errors;public string Version;}
public static class SmbiosPorts {
 const int MaxBytes=4*1024*1024;
 [DllImport("kernel32.dll",SetLastError=true)]static extern uint GetSystemFirmwareTable(uint provider,uint id,IntPtr buffer,uint size);
 public static byte[] ReadRaw(){for(int attempt=0;attempt<3;attempt++){uint size=GetSystemFirmwareTable(0x52534D42,0,IntPtr.Zero,0);if(size==0)throw new Win32Exception(Marshal.GetLastWin32Error());if(size>MaxBytes+8)throw new ArgumentException("RSMB demasiado grande");IntPtr buffer=Marshal.AllocHGlobal((int)size);try{uint count=GetSystemFirmwareTable(0x52534D42,0,buffer,size);if(count>size)continue;if(count==0)throw new Win32Exception(Marshal.GetLastWin32Error());byte[] raw=new byte[count];Marshal.Copy(buffer,raw,0,(int)count);return raw;}finally{Marshal.FreeHGlobal(buffer);}}throw new ArgumentException("RSMB cambia de tamaño");}
 public static string Kind(string name,int connector,int port){
  name=name??"";if(connector==0||Regex.IsMatch(name,"INTERNAL|HEADER|ONBOARD",RegexOptions.IgnoreCase))return null;if(connector==0x23)return "USB-C";
  string[] patterns={@"MICRO.?HDMI",@"MINI.?HDMI",@"HDMI",@"USB.?C|TYPE.?C",@"MICRO.?USB",@"MINI.?USB",@"USB.?B|TYPE.?B",@"MINI.?DISPLAYPORT|MINI.?DP",@"DISPLAYPORT|\bDP\b|^J?DP[ _-]*\d+$",@"VGA",@"DVI",@"RJ.?45|ETHERNET|\bLAN\b",@"HEADPHONE|MICROPHONE|AUDIO|JACK"};
  string[] kinds={"microHDMI","miniHDMI","HDMI","USB-C","microUSB","miniUSB","USB-B","miniDP","DisplayPort","VGA","DVI","RJ45","Audio"};for(int i=0;i<patterns.Length;i++)if(Regex.IsMatch(name,patterns[i],RegexOptions.IgnoreCase))return kinds[i];
  if(port==0x10||connector==0x12)return "USB-A";if(connector==0x1F)return "Audio";if(connector==0x0F)return "PS/2";if(connector==0x0B)return "RJ45";if(connector==0x0A)return "RJ11";if(port==0x1C||port==0x22)return "Vídeo (tipo N/D)";if(port==0x1D)return "Audio";if(port==0x11)return "FireWire";if(port>=6&&port<=9)return "Serie RS232";return null;
 }
 static string Text(List<string> strings,int index,int handle,List<string> errors){if(index==0)return "";if(index>strings.Count){errors.Add("Índice de cadena inválido handle="+handle.ToString("X4"));return "";}return strings[index-1];}
 public static SmbiosPortResult Parse(byte[] table){if(table==null||table.Length>MaxBytes)throw new ArgumentException("Tamaño SMBIOS inválido");List<SmbiosConnector> records=new List<SmbiosConnector>();List<string> errors=new List<string>();HashSet<int> seen=new HashSet<int>();int offset=0;
  while(offset<table.Length){if(table.Length-offset<4){errors.Add("Cabecera truncada offset="+offset);break;}int type=table[offset],length=table[offset+1],handle=BitConverter.ToUInt16(table,offset+2);if(length<4||offset+length>table.Length){errors.Add("Longitud inválida offset="+offset);break;}int end=offset+length;while(end+1<table.Length&&(table[end]!=0||table[end+1]!=0))end++;if(end+1>=table.Length){errors.Add("Cadenas sin terminar offset="+offset);break;}if(type==127)break;
   if(type==8){if(length<9)errors.Add("Tipo 8 corto handle="+handle.ToString("X4"));else if(!seen.Add(handle))errors.Add("Tipo 8 duplicado handle="+handle.ToString("X4"));else {List<string> strings=new List<string>();if(end>offset+length)foreach(string value in Encoding.UTF8.GetString(table,offset+length,end-offset-length).Split('\0')){string clean=Regex.Replace(value,@"\s+"," ").Trim();strings.Add(clean.Length>256?clean.Substring(0,256):clean);}SmbiosConnector r=new SmbiosConnector{Handle=handle,Internal=Text(strings,table[offset+4],handle,errors),External=Text(strings,table[offset+6],handle,errors),ExternalType=table[offset+7],PortType=table[offset+8]};r.Kind=Kind(r.External,r.ExternalType,r.PortType);records.Add(r);}}
   offset=end+2;
  }return new SmbiosPortResult{Records=records.ToArray(),Errors=errors.ToArray()};
 }
 public static SmbiosPortResult ParseRaw(byte[] raw){if(raw==null||raw.Length<8)throw new ArgumentException("Cabecera RSMB truncada");uint length=BitConverter.ToUInt32(raw,4);if(length>MaxBytes||length>raw.Length-8)throw new ArgumentException("Longitud RSMB inválida");byte[] table=new byte[length];Array.Copy(raw,8,table,0,(int)length);SmbiosPortResult result=Parse(table);result.Version=raw[1]+"."+raw[2];return result;}
}
