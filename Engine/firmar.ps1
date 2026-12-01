param(
    [Parameter(Mandatory=$true)][string]$ExePath,
    [Parameter(Mandatory=$true)][string]$IdentityDir,
    [Parameter(Mandatory=$true)][string]$ReportPath
)
$ErrorActionPreference = 'Stop'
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
    # NotTrusted is expected for a self-signed identity. Never add it to trusted roots.
    if ($signature.Status.ToString() -notin @('Valid','NotTrusted')) {
        throw ('Signature verification failed: ' + $signature.Status + ' - ' + $signature.StatusMessage)
    }
    Export-Certificate -Cert $cert -FilePath (Join-Path $IdentityDir 'public.cer') -Force | Out-Null
    @{
        type='self-signed'; subject=$cert.Subject; thumbprint=$cert.Thumbprint;
        expires=$cert.NotAfter.ToString('o'); verification=$signature.Status.ToString();
        sha256=(Get-FileHash -LiteralPath $ExePath -Algorithm SHA256).Hash
    } | ConvertTo-Json | Set-Content -LiteralPath $ReportPath -Encoding UTF8
    Write-Output 'EXE signed with local self-signed identity. Public trust is not implied.'
    exit 0
} catch {
    Write-Error $_ -ErrorAction Continue
    exit 1
}
