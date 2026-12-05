# Uebersetzt eine Datei aus `crescc c` Teil fuer Teil parallel mit cl und bindet sie (M30).
#
#   parts.ps1 SOURCE OUTDIR EXE RUNTIME
#
# Die Datei hat in Zeile 1 die Zahl der Teile, dann den Kopf, dann je Teil k einen Block
# "#if !defined(CRES_PART) || CRES_PART == k" ... "#endif". Jeder Teil wird eine eigene Datei
# mit #include "head.h"; die Teile laufen nebeneinander, hoechstens so viele wie Prozessoren
# (CRES_JOBS begrenzt), die aufwendigsten zuerst. Laeuft mit Windows PowerShell 5.1.
param([string]$Source, [string]$Out, [string]$Exe, [string]$Runtime)
$ErrorActionPreference = 'Stop'

$dir = Join-Path $Out 'parts'
if (Test-Path $dir) { Remove-Item -Recurse -Force $dir }
New-Item -ItemType Directory $dir | Out-Null

$text = [IO.File]::ReadAllText($Source)
$marks = [regex]::Matches($text, '(?m)^#if !defined\(CRES_PART\) \|\| CRES_PART == (\d+)\r?$')
if ($marks.Count -eq 0) { throw "$Source has no CRES_PART markers" }
$first = $text.IndexOf("`n") + 1
$utf8 = New-Object System.Text.UTF8Encoding $false
[IO.File]::WriteAllText((Join-Path $dir 'head.h'), $text.Substring($first, $marks[0].Index - $first), $utf8)
$parts = @()
for ($i = 0; $i -lt $marks.Count; $i++) {
    $start = $marks[$i].Index + $marks[$i].Length + 1
    $end = if ($i + 1 -lt $marks.Count) { $marks[$i + 1].Index } else { $text.Length }
    $body = $text.Substring($start, $end - $start)
    $body = $body.Substring(0, $body.LastIndexOf('#endif'))
    $file = Join-Path $dir ('part_' + $marks[$i].Groups[1].Value + '.c')
    [IO.File]::WriteAllText($file, "#include `"head.h`"`n" + $body, $utf8)
    $parts += [pscustomobject]@{ Src = $file; Obj = [IO.Path]::ChangeExtension($file, '.obj'); Size = $body.Length }
}
$text = $null

# cl erzeugt den Code grosser Funktionen selbst mit mehreren Threads: ein Viertel der Prozessoren
$jobs = [int]$env:NUMBER_OF_PROCESSORS
if ($jobs -gt 2) { $jobs = [Math]::Max(2, [int][Math]::Floor($jobs / 4)) }
if ($env:CRES_JOBS -and [int]$env:CRES_JOBS -ge 1 -and [int]$env:CRES_JOBS -lt $jobs) { $jobs = [int]$env:CRES_JOBS }
if ($jobs -lt 1) { $jobs = 1 }
$queue = @([pscustomobject]@{ Src = (Join-Path $Runtime 'cres_rt.c'); Obj = (Join-Path $dir 'cres_rt.obj'); Size = 0 })
$queue += $parts | Sort-Object Size -Descending

function Start-Cl($job) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo 'cl.exe'
    $psi.Arguments = "/nologo /c /std:c17 /utf-8 /O2 /I `"$Runtime`" `"$($job.Src)`" /Fo`"$($job.Obj)`""
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.WorkingDirectory = $dir
    $p = [System.Diagnostics.Process]::Start($psi)
    return [pscustomobject]@{ Proc = $p; Out = $p.StandardOutput.ReadToEndAsync(); Err = $p.StandardError.ReadToEndAsync(); Job = $job }
}

$running = New-Object System.Collections.ArrayList
$failed = $false
function Reap([bool]$all) {
    while ($running.Count -gt 0) {
        foreach ($r in @($running)) {
            if ($r.Proc.HasExited) {
                $r.Proc.WaitForExit()
                if ($r.Proc.ExitCode -ne 0) {
                    [Console]::Error.WriteLine("cl failed for $($r.Job.Src):")
                    [Console]::Error.WriteLine($r.Out.Result + $r.Err.Result)
                    $script:failed = $true
                }
                $running.Remove($r)
            }
        }
        if (-not $all -and $running.Count -lt $jobs) { return }
        Start-Sleep -Milliseconds 50
    }
}
foreach ($job in $queue) {
    Reap $false
    if ($failed) { break }
    [void]$running.Add((Start-Cl $job))
}
Reap $true
if ($failed) { exit 1 }

$rsp = Join-Path $dir 'objects.rsp'
$objs = @($parts | ForEach-Object { '"' + $_.Obj + '"' }) + @('"' + (Join-Path $dir 'cres_rt.obj') + '"')
[IO.File]::WriteAllLines($rsp, $objs)
& cl.exe /nologo "@$rsp" "/Fe$Exe" /link /STACK:16777216 | Out-File -Encoding ascii (Join-Path $dir 'link.log')
if ($LASTEXITCODE -ne 0) {
    Get-Content (Join-Path $dir 'link.log') | Write-Host
    exit 1
}
exit 0
