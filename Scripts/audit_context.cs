using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;

[DataContract]
public sealed class AuditContextRow
{
    [DataMember(Name = "label")]
    public string Label;
    [DataMember(Name = "value")]
    public string Value;
    [DataMember(Name = "tone")]
    public string Tone;
}
[DataContract]
public sealed class AuditContextSection
{
    [DataMember(Name = "key")]
    public string Key;
    [DataMember(Name = "title")]
    public string Title;
    [DataMember(Name = "status")]
    public string Status;
    [DataMember(Name = "rows")]
    public AuditContextRow[] Rows;
}
[DataContract]
public sealed class AuditContext
{
    [DataMember(Name = "version")]
    public int Version;
    [DataMember(Name = "serial")]
    public string Serial;
    [DataMember(Name = "device")]
    public string Device;
    [DataMember(Name = "captured")]
    public string Captured;
    [DataMember(Name = "sections")]
    public AuditContextSection[] Sections;
    [DataMember(Name = "optional", EmitDefaultValue = false)]
    public OptionalHardwareData Optional;
    [DataMember(Name = "test_results", EmitDefaultValue = false)]
    public AuditDecision[] TestResults;
    [DataMember(Name = "port_verdict", EmitDefaultValue = false)]
    public string PortVerdict;
    [DataMember(Name = "ports", EmitDefaultValue = false)]
    public AuditPort[] Ports;
    [DataMember(Name = "port_discovery_only")]
    public bool PortDiscoveryOnly;
    public static AuditContext Current;
    public static AuditContext ParseBase64(string encoded)
    {
        if (String.IsNullOrWhiteSpace(encoded) || encoded.Length > 2800000)
            throw new InvalidDataException("Resumen no recibido o demasiado grande.");
        byte[] raw = Convert.FromBase64String(encoded);
        if (raw.Length > 2097152)
            throw new InvalidDataException("Resumen demasiado grande.");
        using (MemoryStream stream = new MemoryStream(raw))
        {
            AuditContext value = (AuditContext) new DataContractJsonSerializer(typeof(AuditContext)).ReadObject(stream);
            if (value == null || value.Version != 1)
                throw new InvalidDataException("Versión de resumen no compatible.");
            if (value.Sections == null)
                value.Sections = new AuditContextSection[0];
            foreach (AuditContextSection section in value.Sections)
                if (section != null && section.Rows == null)
                    section.Rows = new AuditContextRow[0];
            return value;
        }
    }
    public AuditContextSection[] Select(params string[] keys)
    {
        List<AuditContextSection> selected = new List<AuditContextSection>();
        foreach (AuditContextSection section in Sections ?? new AuditContextSection[0])
            if (section != null && Array.IndexOf(keys, section.Key) >= 0)
                selected.Add(section);
        return selected.ToArray();
    }
    public string Find(string sectionKey, string label)
    {
        foreach (AuditContextSection section in Select(sectionKey))
            foreach (AuditContextRow row in section.Rows ?? new AuditContextRow[0])
                if (row != null && String.Equals(row.Label, label, StringComparison.OrdinalIgnoreCase))
                    return row.Value ?? "";
        return "";
    }
    public static string[] RelatedKeys(int index)
    {
        switch (index)
        {
        case 0:
            return new string[] { "discos" };
        case 1:
            return new string[] { "ram" };
        case 2:
            return new string[] { "equipo" };
        case 3:
            return new string[] { "pantalla" };
        case 4:
            return new string[] { "webcam" };
        case 5:
            return new string[] { "equipo" };
        case 6:
            return new string[] { "pantalla" };
        case 7:
            return new string[] { "puertos" };
        case 8:
            return new string[] { "bateria" };
        case 9:
        case 10:
            return new string[] { "puertos" };
        case 11:
            return new string[] { "pantalla", "equipo" };
        case 12:
            return new string[] { "licencia", "equipo" };
        case 13:
            return new string[] { "equipo" };
        case 14:
            return new string[] { "equipo", "licencia" };
        case 15:
            return new string[] { "pantalla" };
        case 16:
            return new string[] { "webcam" };
        case 17:
            return new string[] { "equipo" };
        default:
            return new string[0];
        }
    }
    public static int CheckForSection(string key)
    {
        switch (key)
        {
        case "discos":
            return 0;
        case "ram":
            return 1;
        case "bateria":
            return 8;
        case "puertos":
            return 7;
        case "licencia":
        case "equipo":
            return 14;
        case "pantalla":
            return 15;
        case "webcam":
            return 16;
        default:
            return -1;
        }
    }
}

[DataContract]
public sealed class AuditDecision
{
    [DataMember(Name = "version")]
    public int Version;
    [DataMember(Name = "test")]
    public string Test;
    [DataMember(Name = "verdict")]
    public string Verdict;
    [DataMember(Name = "method")]
    public string Method;
    [DataMember(Name = "evidence")]
    public string Evidence;
    [DataMember(Name = "recorded_utc")]
    public string RecordedUtc;
}
