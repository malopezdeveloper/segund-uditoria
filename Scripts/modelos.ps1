# Shared portable model catalog. Expected ports only; never marks a unit PASS.
function Normalize-ModelText($value) {
 $text=([string]$value).Normalize([Text.NormalizationForm]::FormKD).ToUpperInvariant()
 return ((($text -replace '\p{Mn}','') -replace '[^A-Z0-9]+',' ') -replace '\s+',' ').Trim()
}
function Normalize-ModelBrand($value) {
 $name=Normalize-ModelText $value
 $aliases=@{'DELL INC'='DELL';'HP INC'='HP';'HEWLETT PACKARD'='HP';'HEWLETT PACKARD COMPANY'='HP';'LENOVO GROUP LIMITED'='LENOVO';'ASUSTEK COMPUTER INC'='ASUS';'ASUSTEK COMPUTER'='ASUS';'APPLE INC'='APPLE';'MICROSOFT CORPORATION'='MICROSOFT';'ACER INCORPORATED'='ACER';'DYNABOOK INC'='DYNABOOK';'TOSHIBA'='DYNABOOK';'TOSHIBA CORPORATION'='DYNABOOK'}
 if ($aliases.ContainsKey($name)) {return $aliases[$name]};return $name
}
function Get-ModelIdentity($brand,$model,$sku,$category,$productVersion='') {
 $bad=@('','N D','NO DISPONIBLE','UNKNOWN','SYSTEM MANUFACTURER','SYSTEM PRODUCT NAME','DEFAULT STRING','TO BE FILLED BY O E M')
 if ((Normalize-ModelText $brand) -in $bad -or (Normalize-ModelText $model) -in $bad) {return $null}
 $category=@{'Portátil'='portatil';'Sobremesa'='sobremesa';'Mini PC'='minipc';'Tablet'='tablet';'Móvil'='movil'}[[string]$category]
 if (!$category) {throw 'Formato de equipo no válido'}
 $normalizedSku=Normalize-ModelText $sku;if ($normalizedSku -in $bad) {$normalizedSku=''}
 return @{manufacturer=(Normalize-ModelBrand $brand);model=(Normalize-ModelText $model);sku=$normalizedSku;category=$category;product_version=(Normalize-ModelText $productVersion)}
}
function Read-ModelDocument($path) {
 if (!(Test-Path -LiteralPath $path)) {return @{version=1;models=@()}}
 if ((Get-Item -LiteralPath $path).Length -gt 33554432) {throw 'Catálogo demasiado grande'}
 $doc=Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
 if ($doc.version -ne 1 -or $doc.models -isnot [Array] -or $doc.models.Count -gt 10000) {throw 'Formato de catálogo no válido'}
 $seen=@{}
 foreach ($entry in $doc.models) {
  if (!$entry.id -or $seen.ContainsKey([string]$entry.id)) {throw 'ID vacío/duplicado en catálogo'};$seen[[string]$entry.id]=$true
  if ($entry.category -notin 'portatil','sobremesa','minipc','tablet','movil' -or !$entry.manufacturer -or !@($entry.models).Count) {throw 'Modelo sin identificación/formato'}
  if ($entry.confidence -notin 'manufacturer','auditor') {throw 'Procedencia del modelo no válida'}
  if ($entry.confidence -eq 'manufacturer' -and !@($entry.sources).Count) {throw 'Modelo de fabricante sin fuente'}
  foreach ($url in $entry.sources) {if ([string]$url -notmatch '^https://') {throw 'Fuente no válida'}}
  $custom=@($entry.custom_types);$keys=@();if ($entry.counts -is [Collections.IDictionary]) {$keys=@($entry.counts.Keys)} else {$keys=@($entry.counts.PSObject.Properties | ForEach-Object {$_.Name})}
  foreach ($key in $keys) {
   $n=$entry.counts.$key
   if ($key -notin $script:catalog.ports -and $key -notin $custom) {throw 'Tipo de puerto no admitido'}
   if (($n -isnot [int] -and $n -isnot [long]) -or $n -lt 0 -or $n -gt 32) {throw 'Cantidad no válida'}
  }
 }
 return $doc
}
function Get-ModelEntries($builtin,$userPath) {
 $merged=@{};foreach ($doc in @((Read-ModelDocument $builtin),(Read-ModelDocument $userPath))) {foreach ($entry in $doc.models) {$merged[[string]$entry.id]=$entry}}
 return ,@($merged.Values | Sort-Object manufacturer,@{Expression={$_.models[0]}},variant)
}
function Find-ModelEntries($identity,$builtin,$userPath) {
 if (!$identity) {return ,@()};$found=@()
 foreach ($entry in (Get-ModelEntries $builtin $userPath)) {
  if ((Normalize-ModelBrand $entry.manufacturer) -ne $identity.manufacturer) {continue}
  $names=@($entry.models | ForEach-Object {Normalize-ModelText $_})
  if ($identity.model -notin $names -and (!$identity.product_version -or $identity.product_version -notin $names)) {continue}
  if ($entry.sku -and (Normalize-ModelText $entry.sku) -ne $identity.sku) {continue}
  $found+=$entry
 }
 return ,$found
}
function Model-ExpectedText {
 if (!$script:modelEntry) {return ''}
 $origin='fabricante';if ($script:modelEntry.confidence -eq 'auditor') {$origin='auditor'}
 $items=@();$counts=$script:modelEntry.counts
 $keys=@();if ($counts -is [Collections.IDictionary]) {$keys=@($counts.Keys)} else {$keys=@($counts.PSObject.Properties | ForEach-Object {$_.Name})}
 foreach ($kind in $keys) {if ([int]$counts.$kind -gt 0) {$items+=([string]$counts.$kind)+' '+$kind}}
 return "BASE ($origin): "+$(if ($items.Count) {$items -join ' · '} else {'Sin puertos declarados'})
}
function Save-ModelEntry($path,$identity,$counts,$custom,$variant,$template=$null,$edit=$null) {
 if (!$identity) {throw 'Identificación no disponible'}
 # Reuse the port catalog validator and atomic replacement used by legacy profiles.
 $checked=Convert-PortProfile @{manufacturer=$identity.manufacturer;model=$identity.model;sku=$identity.sku;counts=$counts;custom_types=@($custom)}
 $key=@($identity.manufacturer,$identity.model,$identity.sku,$identity.category) -join '|';if ($variant) {$key+='|'+(Normalize-ModelText $variant)};$sha=[Security.Cryptography.SHA256]::Create()
 try {$id='auditor-'+([BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($key))).Replace('-','').ToLowerInvariant()).Substring(0,24)} finally {$sha.Dispose()}
 $entry=@{id=$id;manufacturer=$identity.manufacturer;models=@($identity.model);sku=$identity.sku;category=$identity.category;variant=([string]$variant).Trim();counts=$checked.counts;custom_types=@($checked.custom_types);confidence='auditor';sources=@();optional_ports=@();updated=(Get-Date -Format 's')}
 if ($template) {$entry.confidence=$template.confidence;$entry.sources=@($template.sources);$entry.optional_ports=@($template.optional_ports);$entry.notes='Variante elegida por el auditor; identidad/SKU local.'}
 if ($edit) {$entry.id=$edit.id;$entry.models=@($edit.models);$entry.manufacturer=$edit.manufacturer;$entry.sku=$edit.sku;$entry.category=$edit.category}
 [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path));$lockPath=$path+'.lock';$lock=$null;$temp=$path+'.'+[guid]::NewGuid().ToString('N')+'.tmp'
 try {
  for ($i=0;$i -lt 20;$i++) {try {$lock=[IO.File]::Open($lockPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None);break} catch [IO.IOException] {if (!(Test-Path $lockPath)) {throw};Start-Sleep -Milliseconds 50}}
  if (!$lock) {throw 'Catálogo en uso o bloqueo anterior (.lock)'}
  $doc=Read-ModelDocument $path;$models=@($doc.models | Where-Object {$_.id -ne $entry.id})+@($entry)
  $json=@{version=1;models=@($models)}|ConvertTo-Json -Depth 15
  [IO.File]::WriteAllText($temp,$json,(New-Object Text.UTF8Encoding($false)))
  if (Test-Path $path) {[IO.File]::Copy($path,$path+'.bak',$true)}
  Move-ProfileFile $temp $path
  return $entry
 } finally {if (Test-Path $temp) {Remove-Item -LiteralPath $temp};if ($lock) {$lock.Dispose();Remove-Item -LiteralPath $lockPath}}
}
