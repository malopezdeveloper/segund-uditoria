// Use Windows' Authenticode provider, not a local reimplementation of PE hashing.
using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;

public sealed class LocalSignatureEvidence {public uint Result;public string Sha256;}
public static class LocalAuthenticode {
    [StructLayout(LayoutKind.Sequential)] private struct FileInfo {
        public uint Size;public IntPtr Path;public IntPtr Handle;public IntPtr Subject;
    }
    [StructLayout(LayoutKind.Sequential)] private struct TrustData {
        public uint Size;public IntPtr Policy;public IntPtr Client;public uint UI,Revocation,Choice;public IntPtr File;
        public uint StateAction;public IntPtr State;public IntPtr Url;public uint Flags,Context;public IntPtr Settings;
    }
    [DllImport("wintrust.dll",ExactSpelling=true,PreserveSig=true)]
    private static extern uint WinVerifyTrust(IntPtr window,[In]ref Guid action,[In,Out]ref TrustData data);
    public static LocalSignatureEvidence Verify(string path) {
        Guid action=new Guid("00AAC56B-CD44-11D0-8CC2-00C04FC295EE");
        using(FileStream file=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read)) {
            IntPtr name=Marshal.StringToCoTaskMemUni(System.IO.Path.GetFullPath(path)),info=IntPtr.Zero;
            TrustData data=new TrustData();
            try {
                FileInfo input=new FileInfo{Size=(uint)Marshal.SizeOf(typeof(FileInfo)),Path=name,Handle=file.SafeFileHandle.DangerousGetHandle(),Subject=IntPtr.Zero};
                info=Marshal.AllocHGlobal(Marshal.SizeOf(typeof(FileInfo)));Marshal.StructureToPtr(input,info,false);
                data.Size=(uint)Marshal.SizeOf(typeof(TrustData));data.UI=2;data.Choice=1;data.File=info;data.StateAction=1;
                data.Flags=0x1000; // WTD_CACHE_ONLY_URL_RETRIEVAL: no network retrieval.
                uint result=WinVerifyTrust(new IntPtr(-1),ref action,ref data);
                file.Position=0;string digest;using(SHA256 sha=SHA256.Create())digest=BitConverter.ToString(sha.ComputeHash(file)).Replace("-","").ToLowerInvariant();
                return new LocalSignatureEvidence{Result=result,Sha256=digest};
            } finally {
                if(data.State!=IntPtr.Zero){data.StateAction=2;WinVerifyTrust(new IntPtr(-1),ref action,ref data);}
                if(info!=IntPtr.Zero)Marshal.FreeHGlobal(info);Marshal.FreeCoTaskMem(name);
            }
        }
    }
}
