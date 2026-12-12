<#
.SYNOPSIS
    Prove that a consumer binary linked against the SDK is really static.

.DESCRIPTION
    Checks two things:
      1. the executable imports no CRT and no third-party DLLs, only Windows
         system DLLs;
      2. the SDK itself ships no .dll files at all.

    Exits non-zero (throwing) when anything looks dynamically linked.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Exe,
    [Parameter(Mandatory = $true)][string]$Sdk
)

$ErrorActionPreference = 'Stop'

function Get-DumpbinPath {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path $vswhere)) {
        throw "vswhere.exe not found at $vswhere"
    }

    $instances = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    if (-not $instances) {
        throw 'no Visual Studio installation with the C++ toolchain was found'
    }

    $instance = @($instances)[0]
    $toolsetRoot = Join-Path $instance 'VC\Tools\MSVC'
    if (-not (Test-Path $toolsetRoot)) {
        throw "MSVC toolset directory not found: $toolsetRoot"
    }

    foreach ($toolset in (Get-ChildItem -Path $toolsetRoot -Directory | Sort-Object Name -Descending)) {
        foreach ($hostDir in @('Hostx64\x64', 'Hostx86\x64', 'Hostx64\x86')) {
            $candidate = Join-Path $toolset.FullName "bin\$hostDir\dumpbin.exe"
            if (Test-Path $candidate) {
                return $candidate
            }
        }
    }

    throw 'dumpbin.exe not found'
}

if (-not (Test-Path $Exe)) {
    throw "executable not found: $Exe"
}
if (-not (Test-Path $Sdk)) {
    throw "SDK directory not found: $Sdk"
}

$dumpbin = Get-DumpbinPath
Write-Host "dumpbin: $dumpbin"

$output = & $dumpbin /nologo /dependents $Exe 2>&1 | Out-String
Write-Host $output

$dlls = [regex]::Matches($output, '(?im)^\s*([A-Za-z0-9_.\-]+\.dll)\s*$') |
    ForEach-Object { $_.Groups[1].Value.ToLowerInvariant() } |
    Sort-Object -Unique

if (-not $dlls) {
    throw "could not parse any DLL dependency from 'dumpbin /dependents $Exe'"
}

# Anything from the CRT, from a third-party library, or shipped by this SDK is
# a violation.  Only Windows system DLLs may remain.
$forbidden = @(
    '^(vcruntime|msvcp|msvcr|concrt|ucrtbase|api-ms-win-crt)',
    'libvips',
    'glib',
    'gobject',
    '^gio',
    'gmodule',
    '^zlib',
    'jpeg',
    '^png',
    'tiff',
    'webp',
    'lcms',
    'expat',
    'iconv',
    '^intl',
    'pcre2',
    '^ffi',
    'cairo',
    'pango',
    'harfbuzz',
    'freetype',
    'graphene',
    'pixman',
    'fontconfig',
    '^orc'
) -join '|'

$violations = $dlls | Where-Object { $_ -match $forbidden }
if ($violations) {
    throw ("NOT STATIC: $Exe imports forbidden DLLs: " + ($violations -join ', '))
}

Write-Host ("OK: only Windows system DLLs are imported ({0})" -f ($dlls -join ', '))

$shippedDlls = Get-ChildItem -Path $Sdk -Recurse -Filter *.dll -ErrorAction SilentlyContinue
if ($shippedDlls) {
    throw ("SDK contains DLLs: " + (($shippedDlls | ForEach-Object { $_.FullName }) -join ', '))
}
Write-Host 'OK: the SDK ships no .dll files'

$importLibs = Get-ChildItem -Path (Join-Path $Sdk 'lib') -Filter *.lib -Recurse -ErrorAction SilentlyContinue
Write-Host ("OK: SDK provides {0} import/static libraries" -f @($importLibs).Count)
