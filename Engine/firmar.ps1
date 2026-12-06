param(
    [Parameter(Mandatory=$true)][string]$ExePath,
    [Parameter(Mandatory=$true)][string]$IdentityDir,
    [Parameter(Mandatory=$true)][string]$ReportPath
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding=New-Object Text.UTF8Encoding($false)
$OutputEncoding=[Console]::OutputEncoding
$errorWriter=New-Object IO.StreamWriter([Console]::OpenStandardError(),(New-Object Text.UTF8Encoding($false)))
$errorWriter.AutoFlush=$true
[Console]::SetError($errorWriter)
try {
    if (-not (Test-Path -LiteralPath $ExePath -PathType Leaf)) { throw 'EXE not found.' }
    New-Item -ItemType Directory -Path $IdentityDir -Force | Out-Null
    $identityPath = Join-Path $IdentityDir 'identity.json'
    if (Test-Path -LiteralPath $identityPath) {
        $identity = Get-Content -LiteralPath $identityPath -Raw | ConvertFrom-Json
        if ($identity.thumbprint -notmatch '^[A-Fa-f0-9]{40}$') { throw 'Invalid signing identity.' }
        $cert = Get-Item -LiteralPath ("Cert:\CurrentUser\My\" + $identity.thumbprint)
    } else {
        $cert = New-SelfSignedCertificate -Type CodeSigningCert `
            -Subject 'CN=Caracteristicas del equipo - Firma local' `
            -FriendlyName 'Caracteristicas del equipo - Firma local autofirmada' `
            -CertStoreLocation 'Cert:\CurrentUser\My' `
            -KeyAlgorithm RSA -KeyLength 3072 -HashAlgorithm SHA256 `
            -KeyExportPolicy NonExportable -NotAfter (Get-Date).AddYears(3)
        @{thumbprint=$cert.Thumbprint; subject=$cert.Subject} | ConvertTo-Json |
            Set-Content -LiteralPath $identityPath -Encoding UTF8
    }
    if (-not $cert.HasPrivateKey) { throw 'Signing certificate has no private key in this Windows profile.' }
    if ($cert.NotAfter -le (Get-Date) -or $cert.NotBefore -gt (Get-Date)) { throw 'Signing certificate is expired or not yet valid.' }
    if (-not ($cert.EnhancedKeyUsageList | Where-Object { [string]$_.ObjectId -eq '1.3.6.1.5.5.7.3.3' -or $_.ObjectId.Value -eq '1.3.6.1.5.5.7.3.3' })) {
        throw 'Certificate does not allow code signing.'
    }
    $null = Set-AuthenticodeSignature -LiteralPath $ExePath -Certificate $cert -HashAlgorithm SHA256 -IncludeChain Signer
    $signature = Get-AuthenticodeSignature -LiteralPath $ExePath
    if (-not $signature.SignerCertificate -or $signature.SignerCertificate.Thumbprint -ne $cert.Thumbprint) {
        throw 'EXE signature does not match the selected identity.'
    }
    . (Join-Path $PSScriptRoot 'signature_policy.ps1')
    Add-Type -Path (Join-Path $PSScriptRoot 'authenticode_verify.cs') -ReferencedAssemblies System,System.Core
    $native=[LocalAuthenticode]::Verify($ExePath)
    $nativeHex='0x{0:X8}' -f $native.Result
    $identityMatches=$signature.SignerCertificate.Thumbprint -eq $cert.Thumbprint
    $selfSigned=$cert.Subject -eq $cert.Issuer
    $chain=New-Object Security.Cryptography.X509Certificates.X509Chain
    try {
        $chain.ChainPolicy.RevocationMode=[Security.Cryptography.X509Certificates.X509RevocationMode]::NoCheck
        [void]$chain.Build($signature.SignerCertificate)
        $chainFlags=[int]0
        foreach ($entry in $chain.ChainStatus) {$chainFlags=$chainFlags -bor [int]$entry.Status}
        $onlyUntrustedRoot=$chainFlags -eq [int][Security.Cryptography.X509Certificates.X509ChainStatusFlags]::UntrustedRoot -and $chain.ChainElements.Count -eq 1
        $chainStatus=@($chain.ChainStatus | ForEach-Object {$_.Status.ToString()})
    } finally {$chain.Dispose()}
    # Windows sometimes classifies CERT_E_UNTRUSTEDROOT as UnknownError. Accept
    # only that exact native code, expected signer and sole self-signed-root issue.
    if (!(Test-LocalSignatureResult $signature.Status.ToString() $native.Result $identityMatches $selfSigned $onlyUntrustedRoot)) {
        throw ('Signature verification failed: '+$signature.Status+' | WinVerifyTrust='+$nativeHex+' | chain='+($chainStatus -join ',')+' | '+$signature.StatusMessage)
    }
    Export-Certificate -Cert $cert -FilePath (Join-Path $IdentityDir 'public.cer') -Force | Out-Null
    @{
        type='self-signed'; subject=$cert.Subject; thumbprint=$cert.Thumbprint;
        expires=$cert.NotAfter.ToString('o'); verification=$signature.Status.ToString();
        sha256=$native.Sha256; native_verification=$nativeHex;
        identity_verified=$identityMatches; self_signed=$selfSigned; only_untrusted_root=$onlyUntrustedRoot;
        chain_status=@($chainStatus); acceptance='local-self-signed-policy'
    } | ConvertTo-Json | Set-Content -LiteralPath $ReportPath -Encoding UTF8
    Write-Output 'EXE signed with local self-signed identity. Public trust is not implied.'
    exit 0
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
