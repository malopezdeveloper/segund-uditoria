// CCD de Windows. No cuenta todas las rutas como conectores independientes.
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class AuditVideoNative {
 [StructLayout(LayoutKind.Sequential)] public struct Luid {public uint Low;public int High;}
 [StructLayout(LayoutKind.Sequential)] public struct Rational {public uint Numerator,Denominator;}
 [StructLayout(LayoutKind.Sequential)] public struct Source {public Luid Adapter;public uint Id,Mode,Status;}
 [StructLayout(LayoutKind.Sequential)] public struct Target {
  public Luid Adapter;public uint Id,Mode,Technology,Rotation,Scaling;public Rational Refresh;
  public uint Scan;public int Available;public uint Status;
 }
 [StructLayout(LayoutKind.Sequential)] public struct PathInfo {public Source Source;public Target Target;public uint Flags;}
 [StructLayout(LayoutKind.Explicit,Size=64)] public struct ModeInfo {
  [FieldOffset(0)] public uint Type;[FieldOffset(4)] public uint Id;[FieldOffset(8)] public Luid Adapter;
 }
 [StructLayout(LayoutKind.Sequential)] public struct Header {public uint Type,Size;public Luid Adapter;public uint Id;}
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)] public struct TargetName {
  public Header Header;public uint Flags,Technology;public ushort Manufacturer,Product;public uint Connector;
  [MarshalAs(UnmanagedType.ByValTStr,SizeConst=64)] public string Friendly;
  [MarshalAs(UnmanagedType.ByValTStr,SizeConst=128)] public string Path;
 }
 [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)] public struct AdapterName {public Header Header;[MarshalAs(UnmanagedType.ByValTStr,SizeConst=128)] public string Path;}
 [DllImport("user32.dll",EntryPoint="DisplayConfigGetDeviceInfo")] static extern int GetAdapterName(ref AdapterName name);
 public class VideoTarget {
  public string adapter;public uint target,technology;public bool connected,name_valid,active,adapter_native;public int connector,name_error;
 }
 [DllImport("user32.dll")] static extern int GetDisplayConfigBufferSizes(uint flags,out uint paths,out uint modes);
 [DllImport("user32.dll")] static extern int QueryDisplayConfig(uint flags,ref uint np,[Out] PathInfo[] paths,ref uint nm,[Out] ModeInfo[] modes,IntPtr topology);
 [DllImport("user32.dll")] static extern int DisplayConfigGetDeviceInfo(ref TargetName name);
 public static VideoTarget[] Read() {
  for(int attempt=0;attempt<4;attempt++) {
   uint np,nm;int code=GetDisplayConfigBufferSizes(1,out np,out nm);
   if(code!=0) throw new System.ComponentModel.Win32Exception(code,"GetDisplayConfigBufferSizes");
   if(np>4096||nm>8192) throw new InvalidOperationException("CCD: tamaños fuera de rango");
   PathInfo[] paths=new PathInfo[Math.Max(1,(int)np)];ModeInfo[] modes=new ModeInfo[Math.Max(1,(int)nm)];
   code=QueryDisplayConfig(1,ref np,paths,ref nm,modes,IntPtr.Zero);
   if(code==122) continue;
   if(code!=0) throw new System.ComponentModel.Win32Exception(code,"QueryDisplayConfig");
   List<VideoTarget> result=new List<VideoTarget>();
   for(int i=0;i<np;i++) {
    Target t=paths[i].Target;TargetName name=new TargetName();
    name.Header.Type=2;name.Header.Size=(uint)Marshal.SizeOf(typeof(TargetName));name.Header.Adapter=t.Adapter;name.Header.Id=t.Id;
    int nameCode=DisplayConfigGetDeviceInfo(ref name);bool valid=nameCode==0;
    AdapterName adapterName=new AdapterName();adapterName.Header.Type=4;adapterName.Header.Size=(uint)Marshal.SizeOf(typeof(AdapterName));adapterName.Header.Adapter=t.Adapter;
    int adapterCode=GetAdapterName(ref adapterName);string adapterPath=adapterName.Path??"";bool nativeAdapter=adapterCode==0&&(adapterPath.IndexOf("PCI#",StringComparison.OrdinalIgnoreCase)>=0||adapterPath.IndexOf("ACPI#",StringComparison.OrdinalIgnoreCase)>=0);
    result.Add(new VideoTarget {adapter=((uint)t.Adapter.High).ToString("X8")+":"+t.Adapter.Low.ToString("X8"),
      target=t.Id,technology=valid?name.Technology:t.Technology,connected=t.Available!=0||(paths[i].Flags&1)!=0,
      adapter_native=nativeAdapter,active=(paths[i].Flags&1)!=0,name_valid=valid,name_error=nameCode,connector=valid?(int)name.Connector:-1});
   }
   return result.ToArray();
  }
  throw new System.ComponentModel.Win32Exception(122,"CCD cambió durante lectura");
 }
}
