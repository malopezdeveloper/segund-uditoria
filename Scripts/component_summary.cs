// Concise exit-audit facts. Full WMI properties remain available through ComponentInfo.Read.
using System;
using System.Collections.Generic;
using System.IO;
using System.Management;
using System.Text;
public static class ComponentSummary {
    private static readonly Dictionary<string,string> Labels=new Dictionary<string,string>{{"Name","Nombre"},{"Manufacturer","Fabricante"},{"Model","Modelo"},{"Product","Modelo"},{"SerialNumber","SN"},{"SerialNumberID","SN"},{"UserFriendlyName","Modelo"},{"ManufacturerName","Fabricante"},{"Capacity","Capacidad"},{"Speed","Velocidad"},{"ConfiguredClockSpeed","Velocidad configurada"},{"PartNumber","Modelo"},{"NumberOfCores","Núcleos"},{"NumberOfLogicalProcessors","Hilos"},{"MaxClockSpeed","Frecuencia máx."},{"AdapterRAM","Memoria publicada"},{"DriverVersion","Controlador"},{"CurrentHorizontalResolution","Ancho"},{"CurrentVerticalResolution","Alto"},{"SMBIOSBIOSVersion","BIOS"},{"ReleaseDate","Fecha BIOS"},{"MacAddress","MAC actual"},{"PermanentAddress","MAC permanente"},{"InterfaceDescription","Adaptador"},{"Version","Versión"},{"Status","Estado publicado"}};
    public static string RemainingLife(double wear){if(Double.IsNaN(wear)||Double.IsInfinity(wear)||wear<0)return "Sin comprobar";return Math.Max(0,Math.Min(100,100-wear)).ToString("0.#")+" %";}
    private static string Value(string key,object value){if(value==null)return "No publicado";if(value is Array){StringBuilder b=new StringBuilder();foreach(object item in (Array)value){int n=Convert.ToInt32(item);if(n>0)b.Append((char)n);}return b.Length>0?b.ToString():"No publicado";}double number;if((key=="Capacity"||key=="AdapterRAM")&&Double.TryParse(Convert.ToString(value),out number))return (number/1073741824).ToString("0.##")+" GB";string text=Convert.ToString(value).Trim();return text.Length>0?text:"No publicado";}
    private static void Query(StringBuilder output,string ns,string cls,string fields,string filter,Func<bool> cancel){
        string query="SELECT "+fields+" FROM "+cls+(filter.Length>0?" WHERE "+filter:"");int count=0;
        try{using(ManagementObjectSearcher search=new ManagementObjectSearcher(new ManagementScope(ns),new ObjectQuery(query),new EnumerationOptions{Timeout=TimeSpan.FromSeconds(6),ReturnImmediately=false}))using(ManagementObjectCollection rows=search.Get())foreach(ManagementObject row in rows)using(row){if(cancel())return;StringBuilder line=new StringBuilder();foreach(string field in fields.Split(',')){object value=row[field];if(value==null)continue;string label;Labels.TryGetValue(field,out label);if(line.Length>0)line.Append(" | ");line.Append(label??field).Append(": ").Append(Value(field,value));}if(line.Length>0){output.AppendLine(line.ToString());count++;}}if(count==0)output.AppendLine("No se publican datos específicos de este componente.");}
        catch(Exception ex){output.AppendLine("Lectura adicional no disponible · consulta detalles y log.");AuditTestLog.Write("resumen-"+cls,"No se pudo completar lectura resumida",ex);}
    }
    public static string SystemDisk(){
        try{string drive=Path.GetPathRoot(Environment.SystemDirectory).TrimEnd('\\');string id=drive.Replace("'","''");
            using(ManagementObjectSearcher search=new ManagementObjectSearcher(new ManagementScope("root\\cimv2"),new ObjectQuery("ASSOCIATORS OF {Win32_LogicalDisk.DeviceID='"+id+"'} WHERE AssocClass=Win32_LogicalDiskToPartition"),new EnumerationOptions{Timeout=TimeSpan.FromSeconds(5),ReturnImmediately=false}))using(ManagementObjectCollection partitions=search.Get())foreach(ManagementObject partition in partitions)using(partition){uint index=Convert.ToUInt32(partition["DiskIndex"]);using(ManagementObjectSearcher disks=new ManagementObjectSearcher("SELECT Model,SerialNumber FROM Win32_DiskDrive WHERE Index="+index))using(ManagementObjectCollection items=disks.Get())foreach(ManagementObject disk in items)using(disk)return "✓ Funcionamiento básico confirmado · unidad de Windows "+drive+" · "+Convert.ToString(disk["Model"])+" | SN: "+Value("SerialNumber",disk["SerialNumber"])+". No certifica salud ni superficie completa.";}
        }catch(Exception ex){AuditTestLog.Write("disco-sistema","No se pudo asociar unidad Windows a disco físico",ex);}return "Unidad física de Windows sin identificar · no se asigna comprobación básica a otros discos ni al pendrive de la app.";
    }
    public static string InitialChecks(){return "✓ Windows y la aplicación están en ejecución.\r\nPOST: resultado detallado no disponible; no se da por superado.\r\nChecksum: pendiente de concretar BIOS/firmware, Windows o disco. No se calcula una integridad ficticia.\r\n"+AuditCommands.PowerShell("Get-CimInstance Win32_OperatingSystem | Select-Object Caption,LastBootUpTime | Format-List | Out-String",10000);}
    public static string Read(string key,AuditContext snapshot,Func<bool> cancel){
        StringBuilder text=new StringBuilder();
        if(snapshot.Captured!=null)text.AppendLine("Datos de pantalla principal: "+snapshot.Captured+"\r\n");
        if(key=="cpu"||key=="ram"||key=="board")text.AppendLine("✓ Funcionamiento básico confirmado al ejecutar la app. No sustituye una prueba completa.\r\n");
        foreach(AuditContextSection section in snapshot.Select(ComponentInfo.ContextKeys(key)))foreach(AuditContextRow row in section.Rows??new AuditContextRow[0])if(row!=null && key!="ports")text.AppendLine((String.IsNullOrEmpty(row.Label)?"":row.Label+": ")+row.Value);
        string ns="root\\cimv2";
        switch(key){
            case "boot":text.AppendLine(InitialChecks());break;
            case "disk":text.AppendLine();text.AppendLine(SystemDisk());if(snapshot.Select("discos").Length==0)text.AppendLine("Salud: Sin comprobar · actualiza la lectura de discos de la pantalla principal.");break;
            case "ram":if(snapshot.Select("ram").Length==0)Query(text,ns,"Win32_PhysicalMemory","Manufacturer,PartNumber,SerialNumber,Capacity,ConfiguredClockSpeed","",cancel);else Query(text,ns,"Win32_PhysicalMemory","PartNumber,SerialNumber","",cancel);break;
            case "cpu":Query(text,ns,"Win32_Processor","Name,Manufacturer,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed","",cancel);break;
            case "gpu":Query(text,ns,"Win32_VideoController","Name,AdapterRAM,DriverVersion","",cancel);text.AppendLine("Memoria publicada por el controlador; en gráficas integradas no representa toda la RAM compartida.");break;
            case "keyboard":Query(text,ns,"Win32_Keyboard","Name,Description,Status","",cancel);text.AppendLine("SN: no publicado por la interfaz estándar; consulta detalles si el fabricante lo expone.");break;
            case "mouse":case "touchpad":Query(text,ns,"Win32_PointingDevice","Name,Manufacturer,Status","",cancel);text.AppendLine("Windows puede agrupar ratón y touchpad; identifica el dispositivo durante la prueba. SN: no publicado.");break;
            case "screen":Query(text,"root\\wmi","WmiMonitorID","ManufacturerName,UserFriendlyName,SerialNumberID","Active=True",cancel);break;
            case "touch":text.AppendLine("Comprueba respuesta táctil, zonas y lápiz con la prueba. Identificación del panel en Pantalla.");break;
            case "camera":if(snapshot.Select("webcam").Length==0)Query(text,ns,"Win32_PnPEntity","Name,Manufacturer,Status","PNPClass='Camera'",cancel);text.AppendLine("Confirma imagen en directo. SN: sólo si lo publica el fabricante (ver detalles).");break;
            case "audio":case "microphone":Query(text,ns,"Win32_SoundDevice","Name,Manufacturer,Status","",cancel);text.AppendLine("Selecciona la entrada/salida que estás probando. SN: no publicado.");break;
            case "battery":if(snapshot.Optional==null || snapshot.Optional.Battery==true)Query(text,"root\\wmi","BatteryStaticData","DeviceName,SerialNumber","",cancel);text.AppendLine(snapshot.Optional!=null && snapshot.Optional.Battery!=true?"Comprueba fuente externa, cable y estabilidad. Sin batería, desconecta sólo con el equipo apagado. Modelo/SN/potencia sólo si publicados.":"Comprueba funcionamiento con y sin cargador. Modelo/SN/potencia del cargador: no publicados si sólo se detecta alimentación.");break;
            case "wifi":Query(text,"root\\StandardCimv2","MSFT_NetAdapter","Name,InterfaceDescription,MacAddress,PermanentAddress","NdisPhysicalMedium=9 OR NdisPhysicalMedium=1",cancel);text.AppendLine("La MAC actual puede estar aleatorizada. No se inventa una MAC permanente.");break;
            case "bluetooth":Query(text,ns,"Win32_PnPEntity","Name,Manufacturer,Status","PNPClass='Bluetooth'",cancel);break;
            case "ports":if(PortAuditState.Current!=null)foreach(AuditPort p in PortAuditState.Current.Ports)text.AppendLine((p.Verified?"✓ ":"○ ")+(p.Verified?(p.Display??p.Kind):p.Kind)+" | "+(p.Verified?"Conexión comprobada":"Esperando inserción/prueba"));Query(text,"root\\StandardCimv2","MSFT_NetAdapter","Name,InterfaceDescription,MacAddress,PermanentAddress","HardwareInterface=True AND Virtual=False AND InterfaceType=6",cancel);break;
            case "board":Query(text,ns,"Win32_BaseBoard","Manufacturer,Product,SerialNumber","",cancel);Query(text,ns,"Win32_BIOS","SMBIOSBIOSVersion,ReleaseDate","",cancel);break;
            case "windows":break;
            case "security":Query(text,ns,"Win32_ComputerSystem","Name,Domain,PartOfDomain","",cancel);text.AppendLine("Consulta seguridad local. Estas señales no certifican ausencia de Autopilot/MDM en la nube.");break;
            case "chassis":Query(text,ns,"Win32_SystemEnclosure","Manufacturer,SerialNumber","",cancel);text.AppendLine("Revisión visual: carcasa, bisagras, tornillos y daños.");break;
        }
        return text.ToString();
    }
}
