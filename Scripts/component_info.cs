using System;
using System.IO;
using System.Management;
using System.Text;

public sealed class ComponentSpec
{
    public string Name, Key;
    public int Test;
    public ComponentSpec(string name, string key, int test)
    {
        Name = name;
        Key = key;
        Test = test;
    }
}
public static class ComponentInfo
{
    public static readonly ComponentSpec[] All = { new ComponentSpec("Arranque y comprobaciones iniciales", "boot", 18),
                                                   new ComponentSpec("Almacenamiento / SMART", "disk", 0),
                                                   new ComponentSpec("Memoria RAM", "ram", 1),
                                                   new ComponentSpec("Procesador", "cpu", 2),
                                                   new ComponentSpec("Tarjeta gráfica", "gpu", 3),
                                                   new ComponentSpec("Teclado", "keyboard", 17),
                                                   new ComponentSpec("Ratón", "mouse", 5),
                                                   new ComponentSpec("Touchpad", "touchpad", 5),
                                                   new ComponentSpec("Pantalla", "screen", 15),
                                                   new ComponentSpec("Pantalla táctil / lápiz", "touch", 6),
                                                   new ComponentSpec("Webcam", "camera", 16),
                                                   new ComponentSpec("Micrófono", "microphone", 4),
                                                   new ComponentSpec("Audio / altavoces", "audio", 17),
                                                   new ComponentSpec("Batería y cargador", "battery", 8),
                                                   new ComponentSpec("Wi-Fi", "wifi", 9),
                                                   new ComponentSpec("Bluetooth", "bluetooth", 10),
                                                   new ComponentSpec("Puertos / conectores", "ports", 7),
                                                   new ComponentSpec("Placa base / BIOS", "board", 14),
                                                   new ComponentSpec("Windows / licencia", "windows", 14),
                                                   new ComponentSpec("Seguridad / gestión", "security", 12),
                                                   new ComponentSpec("Carcasa / bisagras", "chassis", 13) };
    public static bool BatteryInContext(AuditContext context)
    {
        foreach (AuditContextSection section in context.Select("bateria"))
        {
            if (section.Status != "ready")
                continue;
            foreach (AuditContextRow row in section.Rows ?? new AuditContextRow[0])
                if (row != null && (row.Label ?? "").ToUpperInvariant().StartsWith("BAT"))
                    return true;
        }
        return false;
    }
    public static ComponentSpec[] Available(AuditContext context)
    {
        OptionalHardwareData optional =
            OptionalHardwareRules.Resolve(context.Optional, context.Device, BatteryInContext(context));
        System.Collections.Generic.List<ComponentSpec> visible = new System.Collections.Generic.List<ComponentSpec>();
        foreach (ComponentSpec component in All)
        {
            if (component.Key == "touchpad" && optional.Touchpad != true)
                continue;
            if (component.Key == "battery")
            {
                if (optional.Battery != true && optional.ExternalPower != true)
                    continue;
                if (optional.Battery != true)
                {
                    visible.Add(new ComponentSpec("Cargador / alimentación externa", "battery", 8));
                    continue;
                }
            }
            visible.Add(component);
        }
        return visible.ToArray();
    }
    public static int IndexForTest(int test)
    {
        for (int i = 0; i < All.Length; i++)
            if (All[i].Test == test)
                return i;
        return -1;
    }
    public static int SectionIndex(string key)
    {
        string component = key == "equipo"     ? "board"
                           : key == "licencia" ? "windows"
                           : key == "discos"   ? "disk"
                           : key == "pantalla" ? "screen"
                           : key == "webcam"   ? "camera"
                           : key == "bateria"  ? "battery"
                           : key == "puertos"  ? "ports"
                                               : key;
        for (int i = 0; i < All.Length; i++)
            if (All[i].Key == component)
                return i;
        return -1;
    }
    public static string[] ContextKeys(string key)
    {
        switch (key)
        {
        case "disk":
            return new string[] { "discos" };
        case "ram":
            return new string[] { "ram" };
        case "screen":
        case "touch":
            return new string[] { "pantalla" };
        case "camera":
            return new string[] { "webcam" };
        case "battery":
            return new string[] { "bateria" };
        case "ports":
            return new string[] { "puertos" };
        case "windows":
            return new string[] { "licencia" };
        case "board":
        case "chassis":
            return new string[] { "equipo" };
        default:
            return new string[0];
        }
    }
    private static string Text(object value)
    {
        if (value == null)
            return "N/D";
        if (value is Array)
        {
            StringBuilder parts = new StringBuilder();
            foreach (object item in (Array)value)
            {
                if (parts.Length > 0)
                    parts.Append(" | ");
                parts.Append(Convert.ToString(item));
            }
            return parts.Length > 0 ? parts.ToString() : "N/D";
        }
        return Convert.ToString(value);
    }
    private static string Edid(object value)
    {
        StringBuilder text = new StringBuilder();
        Array array = value as Array;
        if (array != null)
            foreach (object item in array)
            {
                int n = Convert.ToInt32(item);
                if (n > 0 && n <= 65535)
                    text.Append((char)n);
            }
        return text.Length > 0 ? text.ToString() : "N/D";
    }
    public static void Query(StringBuilder output, string ns, string query, Func<bool> cancel)
    {
        if (cancel())
            return;
        output.AppendLine("FUENTE: " + ns + " · " + query);
        int count = 0;
        try
        {
            using (ManagementObjectSearcher search = new ManagementObjectSearcher(
                       new ManagementScope(ns), new ObjectQuery(query),
                       new EnumerationOptions {
                           Timeout = TimeSpan.FromSeconds(8), ReturnImmediately = false
                       })) using (ManagementObjectCollection rows =
                                      search.Get()) foreach (ManagementObject row in rows) using (row)
            {
                if (cancel())
                    return;
                output.AppendLine("— Registro " + (++count) + " —");
                bool serial = false;
                foreach (PropertyData property in row.Properties)
                {
                    if (property.Name.StartsWith("__"))
                        continue;
                    if (property.Name.IndexOf("Serial", StringComparison.OrdinalIgnoreCase) >= 0 &&
                        property.Value != null)
                        serial = true;
                    string text = property.Name == "SerialNumberID" || property.Name == "UserFriendlyName" ||
                                          property.Name == "ManufacturerName"
                                      ? Edid(property.Value)
                                      : Text(property.Value);
                    output.AppendLine(property.Name + ": " + text);
                }
                if (!serial)
                    output.AppendLine(
                        "SN: N/D · no publicado por esta fuente. DeviceID/PNP no se consideran números de serie.");
            }
            if (count == 0)
                output.AppendLine("Sin registros publicados; no demuestra ausencia física.");
        }
        catch (Exception ex)
        {
            output.AppendLine("ERROR / N/D: " + ex.Message);
            AuditTestLog.Write("informacion-componente", ns + " | " + query, ex);
        }
        output.AppendLine();
    }
    public static string Read(string key, Func<bool> cancel)
    {
        if (key == "boot")
            return ComponentSummary.InitialChecks();
        StringBuilder text = new StringBuilder("IDENTIFICACIÓN PUBLICADA POR WINDOWS\r\nSN, modelo y fabricante se " +
                                               "muestran sólo si la fuente los publica.\r\n\r\n");
        string ns = "root\\cimv2";
        string[] queries;
        switch (key)
        {
        case "disk":
            queries = new string[] { "SELECT * FROM Win32_DiskDrive" };
            break;
        case "ram":
            queries = new string[] { "SELECT * FROM Win32_PhysicalMemory" };
            break;
        case "cpu":
            queries = new string[] { "SELECT * FROM Win32_Processor" };
            break;
        case "gpu":
            queries = new string[] { "SELECT * FROM Win32_VideoController" };
            break;
        case "keyboard":
            queries = new string[] { "SELECT * FROM Win32_Keyboard",
                                     "SELECT * FROM Win32_PnPEntity WHERE PNPClass='Keyboard'" };
            break;
        case "mouse":
        case "touchpad":
            queries = new string[] { "SELECT * FROM Win32_PointingDevice" };
            text.AppendLine("Windows puede publicar ratón y touchpad como apuntadores genéricos. Revisa " +
                            "Name/Description; no se atribuye un dispositivo a uno de ellos automáticamente.\r\n");
            break;
        case "screen":
            queries = new string[] { "SELECT * FROM Win32_DesktopMonitor" };
            break;
        case "touch":
            queries = new string[] { "SELECT * FROM Win32_PnPEntity WHERE PNPClass='HIDClass'" };
            text.AppendLine("Candidatos HID: pueden incluir otros dispositivos de entrada. Confirma la pantalla " +
                            "táctil con la prueba.\r\n");
            break;
        case "camera":
            queries = new string[] { "SELECT * FROM Win32_PnPEntity WHERE PNPClass='Camera' OR PNPClass='Image'" };
            text.AppendLine("La clase Image puede incluir escáneres; comprueba el nombre y la vista en directo.\r\n");
            break;
        case "microphone":
        case "audio":
            queries = new string[] { "SELECT * FROM Win32_SoundDevice" };
            text.AppendLine(
                "Información del controlador de audio. La asociación con cada micrófono/altavoz y su SN puede no " +
                "estar publicada; selecciona la entrada/salida en Windows y realiza su prueba.\r\n");
            break;
        case "battery":
            queries = new string[] { "SELECT * FROM Win32_Battery" };
            break;
        case "charger":
            ns = "root\\wmi";
            queries = new string[] { "SELECT * FROM BatteryStatus" };
            text.AppendLine("Estos datos indican alimentación/carga de la batería. Modelo, SN y potencia del " +
                            "cargador: N/D si el firmware no los publica. No se deducen a partir de la batería.\r\n");
            break;
        case "wifi":
            ns = "root\\StandardCimv2";
            queries =
                new string[] { "SELECT * FROM MSFT_NetAdapter WHERE NdisPhysicalMedium=9 OR NdisPhysicalMedium=1" };
            break;
        case "bluetooth":
            queries = new string[] { "SELECT * FROM Win32_PnPEntity WHERE PNPClass='Bluetooth'" };
            break;
        case "ports":
            queries = new string[] { "SELECT * FROM Win32_PortConnector", "SELECT * FROM Win32_SerialPort" };
            break;
        case "board":
            queries = new string[] { "SELECT * FROM Win32_BaseBoard", "SELECT * FROM Win32_BIOS" };
            break;
        case "windows":
            queries = new string[] { "SELECT * FROM Win32_OperatingSystem" };
            break;
        case "security":
            queries = new string[] { "SELECT Name,Domain,PartOfDomain FROM Win32_ComputerSystem" };
            break;
        case "chassis":
            queries = new string[] { "SELECT * FROM Win32_SystemEnclosure" };
            break;
        default:
            queries = new string[0];
            break;
        }
        foreach (string query in queries)
        {
            if (cancel())
                return text + "\r\nLectura cancelada / parcial.";
            Query(text, ns, query, cancel);
        }
        if (key == "wifi")
        {
            text.AppendLine("ADAPTADORES WI-FI · MAC actual (puede estar aleatorizada); permanente sólo si el " +
                            "controlador la publica.");
            Query(text, "root\\StandardCimv2",
                  "SELECT Name,InterfaceDescription,InterfaceGuid,MacAddress,PermanentAddress FROM MSFT_NetAdapter " +
                  "WHERE NdisPhysicalMedium=9 OR NdisPhysicalMedium=1",
                  cancel);
        }
        if (key == "ports")
        {
            text.AppendLine("ETHERNET / LAN · MAC por adaptador físico. La presencia del adaptador no confirma la " +
                            "forma RJ45 del conector; revisar conectores detectados y unidad.");
            Query(text, "root\\StandardCimv2",
                  "SELECT Name,InterfaceDescription,InterfaceGuid,MacAddress,PermanentAddress,PnPDeviceID FROM " +
                  "MSFT_NetAdapter WHERE HardwareInterface=True AND Virtual=False AND InterfaceType=6 AND " +
                  "NdisPhysicalMedium<>9 AND NdisPhysicalMedium<>1",
                  cancel);
        }
        if (key == "screen")
        {
            Query(text, "root\\wmi", "SELECT * FROM WmiMonitorID", cancel);
            Query(text, "root\\wmi", "SELECT * FROM WmiMonitorBasicDisplayParams", cancel);
        }
        if (key == "battery")
        {
            Query(text, "root\\wmi", "SELECT * FROM BatteryStatus", cancel);
            Query(text, "root\\wmi", "SELECT * FROM BatteryStaticData", cancel);
            Query(text, "root\\wmi", "SELECT * FROM BatteryFullChargedCapacity", cancel);
        }
        if (key == "disk")
        {
            Query(text, "root\\Microsoft\\Windows\\Storage", "SELECT * FROM MSFT_PhysicalDisk", cancel);
            Query(text, "root\\Microsoft\\Windows\\Storage", "SELECT * FROM MSFT_StorageReliabilityCounter", cancel);
        }
        string driverClass = key == "keyboard"                       ? "Keyboard"
                             : key == "mouse" || key == "touchpad"   ? "Mouse"
                             : key == "screen"                       ? "Monitor"
                             : key == "gpu"                          ? "Display"
                             : key == "audio" || key == "microphone" ? "Media"
                             : key == "camera"                       ? "Camera"
                             : key == "bluetooth"                    ? "Bluetooth"
                             : key == "wifi"                         ? "Net"
                                                                     : null;
        if (driverClass != null)
            Query(text, "root\\cimv2",
                  "SELECT DeviceID,DeviceName,Manufacturer,DriverVersion,DriverDate,InfName,IsSigned FROM " +
                  "Win32_PnPSignedDriver WHERE DeviceClass='" +
                      driverClass + "'",
                  cancel);
        return text.ToString();
    }
}
public static class FullAuditReport
{
    public static string SafeSerial(string serial)
    {
        if (String.IsNullOrWhiteSpace(serial) || serial == "N/D" || serial == "NO DISPONIBLE" ||
            serial.StartsWith("CONSULTANDO"))
            serial = "SN_NO_DISPONIBLE";
        serial = System.Text.RegularExpressions.Regex.Replace(serial, @"[<>:""/\\|?*\x00-\x1f]", "_").Trim(' ', '.');
        return serial.Length > 100 ? serial.Substring(0, 100) : serial.Length == 0 ? "SN_NO_DISPONIBLE" : serial;
    }
    public static string FileName(string serial, DateTime created)
    {
        return SafeSerial(serial) + "_" + created.ToString("yyyy-MM-dd_HH-mm-ss_fff") + ".log";
    }
    public static string Write(AuditContext context, string directory)
    {
        if (context == null)
            throw new InvalidDataException("Falta el resumen de la pantalla principal.");
        if (SafeSerial(context.Serial) == "SN_NO_DISPONIBLE")
            try
            {
                using (ManagementObjectSearcher search = new ManagementObjectSearcher(
                           new ManagementScope("root\\cimv2"), new ObjectQuery("SELECT SerialNumber FROM Win32_BIOS"),
                           new EnumerationOptions {
                               Timeout = TimeSpan.FromSeconds(8), ReturnImmediately = false
                           })) using (ManagementObjectCollection rows =
                                          search.Get()) foreach (ManagementObject row in rows) using (row)
                {
                    string candidate = Convert.ToString(row["SerialNumber"]);
                    if (!String.IsNullOrWhiteSpace(candidate))
                    {
                        context.Serial = candidate;
                        break;
                    }
                }
            }
            catch (Exception ex)
            {
                AuditTestLog.Write("informe-SN", "No se pudo recuperar SN alternativo de BIOS", ex);
            }
        Directory.CreateDirectory(directory);
        DateTime created = DateTime.Now;
        string name = Path.GetFileNameWithoutExtension(FileName(context.Serial, created));
        string path = null;
        FileStream file = null;
        for (int i = 0; i < 10000; i++)
        {
            path = Path.Combine(directory, name + (i == 0 ? "" : "_" + i) + ".log");
            try
            {
                file = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read);
                break;
            }
            catch (IOException)
            {
                if (!File.Exists(path))
                    throw;
            }
        }
        if (file == null)
            throw new IOException("No se pudo reservar el nombre del informe.");
        using (file) using (StreamWriter writer = new StreamWriter(file, new UTF8Encoding(false)))
        {
            writer.AutoFlush = true;
            writer.WriteLine("INFORME COMPLETO DEL EQUIPO · SN: " + context.Serial +
                             " · CREADO: " + created.ToString("s"));
            writer.WriteLine("ESTADO: EN CURSO. Completo sólo si aparece FIN DEL INFORME al final.");
            writer.WriteLine("Lectura de hardware; no certifica funcionamiento. Las fuentes fallidas figuran como " +
                             "ERROR/N/D. Contiene datos de inventario y las licencias mostradas en la aplicación.");
            writer.WriteLine("=== PANTALLA PRINCIPAL ===");
            foreach (AuditContextSection section in context.Sections ?? new AuditContextSection[0])
            {
                if (section == null)
                    continue;
                writer.WriteLine("[" + section.Title + "] · " + section.Status);
                foreach (AuditContextRow row in section.Rows ?? new AuditContextRow[0])
                    if (row != null)
                        writer.WriteLine(row.Label + ": " + row.Value);
            }
            writer.WriteLine("=== RESULTADOS DE PRUEBAS ===");
            foreach (AuditDecision decision in context.TestResults ?? new AuditDecision[0])
                writer.WriteLine(decision.Test + " | " + decision.Verdict + " | origen=" + decision.Method + " | " +
                                 decision.RecordedUtc + " | " + decision.Evidence);
            writer.WriteLine("=== PUERTOS VERIFICADOS EN ESTA SESIÓN ===");
            foreach (AuditPort port in context.Ports ?? new AuditPort[0])
                writer.WriteLine(port.Label + " | " + (port.Verified ? "CONEXIÓN COMPROBADA" : "PENDIENTE") + " | " +
                                 port.Evidence);
            writer.WriteLine("=== DETECCIÓN DE COMPONENTES OPCIONALES ===");
            if (context.Optional != null)
            {
                writer.WriteLine("Touchpad=" + context.Optional.Touchpad + " | Batería=" + context.Optional.Battery +
                                 " | Alimentación externa=" + context.Optional.ExternalPower);
                foreach (string evidence in context.Optional.Evidence ?? new string[0])
                    writer.WriteLine(evidence);
                foreach (string error in context.Optional.Errors ?? new string[0])
                    writer.WriteLine("INCIDENCIA DE DETECCIÓN: " + error);
            }
            foreach (ComponentSpec component in ComponentInfo.Available(context))
            {
                writer.WriteLine("\r\n=== " + component.Name + " ===");
                writer.WriteLine(ComponentInfo.Read(component.Key, delegate { return false; }));
            }
            StringBuilder additional = new StringBuilder();
            ComponentInfo.Query(additional, "root\\cimv2", "SELECT * FROM Win32_PnPEntity", delegate { return false; });
            ComponentInfo.Query(additional, "root\\cimv2",
                                "SELECT DeviceID,DeviceName,Manufacturer,DriverVersion,DriverDate,InfName,IsSigned " +
                                "FROM Win32_PnPSignedDriver",
                                delegate { return false; });
            writer.WriteLine("=== DISPOSITIVOS Y CONTROLADORES PUBLICADOS (PUEDEN INCLUIR HISTÓRICOS) ===");
            writer.WriteLine(additional.ToString());
            writer.WriteLine("\r\n=== INVENTARIO PNP PRESENTE ===");
            int failures;
            foreach (InventoryDevice device in DeviceInventory.Collect(
                         delegate { return false; }, delegate(string stage) { writer.WriteLine(stage); }, out failures))
                writer.WriteLine(device.Category + " | " + device.Name + " | " + device.Vendor + " | " + device.State +
                                 " | " + device.Id);
            writer.WriteLine("Fuentes de inventario fallidas: " + failures);
            writer.WriteLine("FIN DEL INFORME · " + DateTime.Now.ToString("s"));
        }
        AuditTestLog.Write("informe-completo", "Informe creado: " + path);
        return path;
    }
}
