// Shared presence rules for the PowerShell collector and native audit windows.
using System;
using System.Collections.Generic;
using System.Management;
using System.Runtime.Serialization;
using System.Text.RegularExpressions;
[DataContract] public sealed class OptionalHardwareData {
 [DataMember(Name="touchpad")] public bool? Touchpad;
 [DataMember(Name="battery")] public bool? Battery;
 [DataMember(Name="external_power")] public bool? ExternalPower;
 [DataMember(Name="pending")] public bool Pending;
 [DataMember(Name="power_override",EmitDefaultValue=false)] public bool? PowerOverride;
 [DataMember(Name="evidence")] public string[] Evidence;
 [DataMember(Name="errors")] public string[] Errors;
 [DataMember(Name="keyboards")] public string[] Keyboards;
 [DataMember(Name="microphones")] public string[] Microphones;
 [DataMember(Name="speakers")] public string[] Speakers;
 [DataMember(Name="touchpads")] public string[] Touchpads;
}
public static class OptionalHardwareRules {
 public static bool Touchpad(string name,object pointingType,string[] ids,bool present,int problem){
  if(!present||problem==24||problem==45)return false;
  if(pointingType!=null && (Convert.ToInt32(pointingType)==6||Convert.ToInt32(pointingType)==7))return true;
  if(Regex.IsMatch(name??"",@"touch\s*pad|track\s*pad|glide\s*point|panel\s+t[aá]ctil|pav[eé]\s+tactile",RegexOptions.IgnoreCase))return true;
  foreach(string id in ids??new string[0])if(Regex.IsMatch(id??"",@"HID_DEVICE_UP:000D_U:0005(?:\b|$)",RegexOptions.IgnoreCase))return true;return false;
 }
 public static OptionalHardwareData Resolve(OptionalHardwareData raw,string device,bool battery){
  OptionalHardwareData value=new OptionalHardwareData{Touchpad=raw==null?null:raw.Touchpad,Battery=raw==null?null:raw.Battery,ExternalPower=raw==null?null:raw.ExternalPower,Pending=raw!=null&&raw.Pending,PowerOverride=raw==null?null:raw.PowerOverride,Evidence=raw==null?new string[0]:raw.Evidence,Errors=raw==null?new string[0]:raw.Errors,Keyboards=raw==null?new string[0]:raw.Keyboards,Microphones=raw==null?new string[0]:raw.Microphones,Speakers=raw==null?new string[0]:raw.Speakers,Touchpads=raw==null?new string[0]:raw.Touchpads};
  if(value.Battery==null && battery)value.Battery=true;
  string systemType=(device??"").ToLowerInvariant();if((systemType=="sobremesa"||systemType=="desktop")&&value.Battery!=true)value.ExternalPower=false;
  if(value.ExternalPower==null){string type=(device??"").ToLowerInvariant();if(value.Battery==true||type.Contains("mini")||type.Contains("portátil")||type=="portatil"||type.Contains("tablet")||type.Contains("móvil")||type=="movil")value.ExternalPower=true;else if((type=="sobremesa"||type=="desktop")&&value.Battery!=true)value.ExternalPower=false;}
  if(value.PowerOverride.HasValue)value.ExternalPower=value.PowerOverride.Value;
  return value;
 }
}
public static class OptionalHardwareProbe {
 private static object Property(ManagementObject row,string name){try{return row[name];}catch(ManagementException){return null;}}
 private static IEnumerable<ManagementObject> Query(string query){using(ManagementObjectSearcher search=new ManagementObjectSearcher(new ManagementScope("root\\cimv2"),new ObjectQuery(query),new EnumerationOptions{Timeout=TimeSpan.FromSeconds(5),ReturnImmediately=false}))using(ManagementObjectCollection rows=search.Get())foreach(ManagementObject row in rows)yield return row;}
 public static OptionalHardwareData Read(){
  List<string> evidence=new List<string>(),errors=new List<string>(),keyboards=new List<string>(),microphones=new List<string>(),speakers=new List<string>(),touchpads=new List<string>();OptionalHardwareData value=new OptionalHardwareData();int good=0;bool found=false;
  foreach(string query in new string[]{"SELECT Name,Description,PointingType,PNPDeviceID,ConfigManagerErrorCode FROM Win32_PointingDevice","SELECT Name,PNPClass,PNPDeviceID,HardwareID,CompatibleID,Present,ConfigManagerErrorCode FROM Win32_PnPEntity WHERE Present=True"})try{
   foreach(ManagementObject row in Query(query))using(row){bool isPointing=query.Contains("Win32_PointingDevice");List<string> ids=new List<string>{Convert.ToString(Property(row,"PNPDeviceID"))};foreach(string field in new string[]{"HardwareID","CompatibleID"}){Array array=Property(row,field) as Array;if(array!=null)foreach(object item in array)ids.Add(Convert.ToString(item));}
    string name=Convert.ToString(Property(row,"Name"));if(name.Length==0)name=Convert.ToString(Property(row,"Description"));object present=Property(row,"Present"),code=Property(row,"ConfigManagerErrorCode");int problem=code==null?0:Convert.ToInt32(code);
    bool connected=(present==null||Convert.ToBoolean(present))&&problem!=24&&problem!=45;string category=isPointing?"":Convert.ToString(Property(row,"PNPClass"));
    if(connected&&category.Equals("Keyboard",StringComparison.OrdinalIgnoreCase)&&name.Length>0&&!keyboards.Contains(name))keyboards.Add(name);
    if(connected&&category.Equals("AudioEndpoint",StringComparison.OrdinalIgnoreCase)&&Regex.IsMatch(name,@"microphone|micr[oó]fono|microfon|mikrofon",RegexOptions.IgnoreCase)&&!microphones.Contains(name))microphones.Add(name);
    if(connected&&category.Equals("AudioEndpoint",StringComparison.OrdinalIgnoreCase)&&Regex.IsMatch(name,@"altavoces|altavoz|speakers?|haut.parleurs?|lautsprecher|alto.falantes?",RegexOptions.IgnoreCase)&&!speakers.Contains(name))speakers.Add(name);
    if(OptionalHardwareRules.Touchpad(name,isPointing?Property(row,"PointingType"):null,ids.ToArray(),present==null||Convert.ToBoolean(present),problem)){found=true;evidence.Add("Touchpad: "+name);if(name.Length>0&&!touchpads.Contains(name))touchpads.Add(name);}
    if(Regex.IsMatch(Convert.ToString(Property(row,"PNPDeviceID")),@"ACPI\\ACPI0003(?:\\|$)",RegexOptions.IgnoreCase)&&problem!=24&&problem!=45){value.ExternalPower=true;evidence.Add("Adaptador CA publicado por ACPI");}
   }good++;
  }catch(Exception ex){errors.Add(query+" | "+ex.GetType().Name+": "+ex.Message);}
  value.Touchpad=found?(bool?)true:good==2?(bool?)false:null;
  try{bool any=false;foreach(ManagementObject row in Query("SELECT DeviceID FROM Win32_Battery"))using(row){any=true;}value.Battery=any;}catch(Exception ex){errors.Add("Batería: "+ex.GetType().Name+": "+ex.Message);}
  value.Keyboards=keyboards.ToArray();value.Microphones=microphones.ToArray();value.Speakers=speakers.ToArray();value.Touchpads=touchpads.ToArray();value.Evidence=evidence.ToArray();value.Errors=errors.ToArray();return value;
 }
}
