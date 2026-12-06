# Acceptance is local-build policy. An untrusted root is never public trust.
function Test-LocalSignatureResult([string]$status,[uint32]$nativeCode,[bool]$identityMatches,[bool]$selfSigned,[bool]$onlyUntrustedRoot) {
    if (!$identityMatches -or !$selfSigned) {return $false}
    if ($status -eq 'Valid' -and $nativeCode -eq 0) {return $true}
    return ($status -in @('NotTrusted','UnknownError') -and $nativeCode -eq [uint32]2148204809 -and $onlyUntrustedRoot)
}
