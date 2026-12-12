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

public sealed class HotspotCredentials
{
    public string Ssid, Password;
}
public static class HotspotStore
{
    public static string DirectoryPath
    {
        get {
            string log = AuditTestLog.PathName;
            if (String.IsNullOrEmpty(log))
                throw new InvalidOperationException("Se necesita log para localizar la configuración portátil.");
            return Directory.GetParent(Path.GetDirectoryName(Path.GetFullPath(log))).FullName;
        }
    }
    static string FilePath
    {
        get {
            return Path.Combine(DirectoryPath, "wifi_auditoria.enc");
        }
    }
    static string KeyPath
    {
        get {
            return Path.Combine(DirectoryPath, "wifi_auditoria.key");
        }
    }
    public static void Validate(HotspotCredentials c)
    {
        int bytes = Encoding.UTF8.GetByteCount(c.Ssid ?? "");
        if (bytes < 1 || bytes > 32)
            throw new ArgumentException("El SSID debe ocupar entre 1 y 32 bytes UTF-8.");
        if (c.Password.Length != 0 && (c.Password.Length < 8 || c.Password.Length > 63))
            throw new ArgumentException("La contraseña WPA2 debe tener de 8 a 63 caracteres; vacía para red abierta.");
        foreach (char ch in c.Password)
            if (ch < 32 || ch > 126)
                throw new ArgumentException("Usa una contraseña WPA2 de caracteres ASCII imprimibles.");
    }
    public static void Save(HotspotCredentials c)
    {
        Validate(c);
        byte[] key;
        key = File.Exists(KeyPath) ? File.ReadAllBytes(KeyPath) : null;
        if (key == null || key.Length != 32)
        {
            key = new byte[32];
            using (RandomNumberGenerator rng = RandomNumberGenerator.Create()) rng.GetBytes(key);
            File.WriteAllBytes(KeyPath, key);
        }
        XmlDocument doc = new XmlDocument();
        XmlElement root = doc.CreateElement("hotspot");
        doc.AppendChild(root);
        root.SetAttribute("ssid", c.Ssid);
        root.SetAttribute("password", c.Password);
        using (Aes aes = Aes.Create())
        {
            aes.Key = key;
            aes.GenerateIV();
            using (MemoryStream data = new MemoryStream())
            {
                data.Write(aes.IV, 0, 16);
                using (CryptoStream crypto = new CryptoStream(data, aes.CreateEncryptor(), CryptoStreamMode.Write))
                {
                    byte[] bytes = Encoding.UTF8.GetBytes(doc.OuterXml);
                    crypto.Write(bytes, 0, bytes.Length);
                    crypto.FlushFinalBlock();
                    File.WriteAllBytes(FilePath, data.ToArray());
                }
            }
        }
    }
    public static HotspotCredentials Load()
    {
        if (!File.Exists(FilePath))
            return null;
        byte[] data = File.ReadAllBytes(FilePath);
        if (data.Length < 32)
            throw new InvalidDataException("Configuración Wi-Fi dañada");
        using (Aes aes = Aes.Create())
        {
            aes.Key = File.ReadAllBytes(KeyPath);
            byte[] iv = new byte[16];
            Array.Copy(data, iv, 16);
            aes.IV = iv;
            using (MemoryStream input = new MemoryStream(data, 16, data.Length - 16)) using (
                CryptoStream crypto = new CryptoStream(
                    input, aes.CreateDecryptor(),
                    CryptoStreamMode.Read)) using (StreamReader reader = new StreamReader(crypto, Encoding.UTF8))
            {
                XmlDocument doc = new XmlDocument { XmlResolver = null };
                doc.LoadXml(reader.ReadToEnd());
                HotspotCredentials c =
                    new HotspotCredentials { Ssid = doc.DocumentElement.GetAttribute("ssid"),
                                             Password = doc.DocumentElement.GetAttribute("password") };
                Validate(c);
                return c;
            }
        }
    }
    public static void Delete()
    {
        if (File.Exists(FilePath))
            File.Delete(FilePath);
        if (File.Exists(KeyPath))
            File.Delete(KeyPath);
    }
}
public static class HotspotEditor
{
    public static void Edit(Form owner)
    {
        using (Form dialog = new Form { Text = "Configurar punto de acceso", Size = new Size(650, 300),
                                        StartPosition = FormStartPosition.CenterParent })
        {
            TableLayoutPanel table = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 2, RowCount = 4,
                                                            Padding = new Padding(12) };
            TextBox ssid = new TextBox { Dock = DockStyle.Fill },
                    password = new TextBox { Dock = DockStyle.Fill, UseSystemPasswordChar = true };
            HotspotCredentials old = null;
            try
            {
                old = HotspotStore.Load();
            }
            catch
            {
                AuditTestLog.Write("wifi", "Configuración dañada; permite renovarla sin exponer credenciales.");
            }
            if (old != null)
            {
                ssid.Text = old.Ssid;
                password.Text = old.Password;
            }
            table.Controls.Add(new Label { Text = "Nombre de red (SSID)", AutoSize = true }, 0, 0);
            table.Controls.Add(ssid, 1, 0);
            table.Controls.Add(new Label { Text = "Contraseña WPA2", AutoSize = true }, 0, 1);
            table.Controls.Add(password, 1, 1);
            table.Controls.Add(
                new Label { Text = "Se recuerda en el USB. Conserva juntos los archivos wifi_auditoria.enc y .key. " +
                                   "Contraseña vacía = red abierta. No se guarda en el PC auditado.",
                            AutoSize = true, MaximumSize = new Size(400, 0) },
                1, 2);
            FlowLayoutPanel buttons = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoSize = true };
            Button save = new Button { Text = "Guardar", AutoSize = true },
                   delete = new Button { Text = "Borrar", AutoSize = true };
            save.Click += delegate
            {
                try
                {
                    HotspotStore.Save(new HotspotCredentials { Ssid = ssid.Text, Password = password.Text });
                    dialog.Close();
                }
                catch (Exception ex)
                {
                    MessageBox.Show(dialog, ex.Message, "Configuración Wi-Fi");
                }
            };
            delete.Click += delegate
            {
                HotspotStore.Delete();
                dialog.Close();
            };
            buttons.Controls.Add(save);
            buttons.Controls.Add(delete);
            table.Controls.Add(buttons, 1, 3);
            dialog.Controls.Add(table);
            dialog.ShowDialog(owner);
        }
    }
}
