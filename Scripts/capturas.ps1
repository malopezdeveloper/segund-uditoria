# Guardado local de capturas; el nombre usa la hora de la foto, no la de lectura.
function Get-SnapshotName($serial,$date=(Get-Date)) {
    $name=([string]$serial -replace '[<>:"/\\|?*\x00-\x1f]','_').Trim([char[]]' .')
    if ($name.Length -gt 100) {$name=$name.Substring(0,100).TrimEnd([char[]]' .')}
    if (!$name -or $name -in 'N/D','N_D','CONSULTANDO…','NO DISPONIBLE') {$name='SN_NO_DISPONIBLE'}
    return ($name+'_'+$date.ToString('yyyy-MM-dd_HH-mm-ss_fff')+'.png')
}
function Save-AuditSnapshot($source,$serial,$directory) {
    if (!$directory) {$directory=Join-Path $PSScriptRoot 'snapshoot'}
    $bitmap=New-Object Drawing.Bitmap($source.ClientSize.Width,$source.ClientSize.Height)
    $stream=$null;$path=$null
    try {
        $source.Refresh()
        $source.DrawToBitmap($bitmap,(New-Object Drawing.Rectangle(0,0,$bitmap.Width,$bitmap.Height)))
        [void][IO.Directory]::CreateDirectory($directory)
        $name=Get-SnapshotName $serial
        for ($number=0;$number -lt 10000;$number++) {
            $candidate=$name
            if ($number) {$candidate=[IO.Path]::GetFileNameWithoutExtension($name)+"_$number.png"}
            $path=Join-Path $directory $candidate
            try {$stream=[IO.File]::Open($path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None);break}
            catch [IO.IOException] {if (!(Test-Path -LiteralPath $path -PathType Leaf)) {throw}}
        }
        if (!$stream) {throw 'No se ha encontrado un nombre libre para la captura.'}
        try {$bitmap.Save($stream,[Drawing.Imaging.ImageFormat]::Png)}
        catch {$stream.Dispose();$stream=$null;Remove-Item -LiteralPath $path -ErrorAction SilentlyContinue;throw}
        return $path
    } finally {if ($stream) {$stream.Dispose()};$bitmap.Dispose()}
}
