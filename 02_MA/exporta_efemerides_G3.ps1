param([Parameter(Mandatory=$true)][string]$Destination)
$ErrorActionPreference = 'Stop'
$startUtc = '1 Jan 2030 00:00:00.000'
New-Item -ItemType Directory -Force -Path $Destination | Out-Null
$outPath = (Resolve-Path -LiteralPath $Destination).Path
$instance = New-Object -ComObject STK11.Application
$root = $instance.Personality2
$commands = [System.Collections.Generic.List[string]]::new()

function Invoke-Stk([string]$Command) {
    $reply = $root.ExecuteCommand($Command)
    $commands.Add($Command)
    return $reply
}

function Export-Satellite([string]$Name,[string]$Axis,[string]$Inclination,[string]$Node,[string]$Phase,[int]$Step) {
    $object = "*/Satellite/$Name"
    $null = Invoke-Stk "New / */Satellite $Name NoDefault"
    $null = Invoke-Stk ('SetState {0} Classical J2Perturbation UseScenarioInterval {1} MeanOfEpoch "{2}" {3} 0 {4} 0 {5} {6} "{2}"' -f $object,$Step,$startUtc,$Axis,$Inclination,$Node,$Phase)
    $destination = Join-Path $outPath "$Name.e"
    $null = Invoke-Stk ('ExportDataFile {0} Ephemeris "{1}" Type STK CoordSys Fixed' -f $object,$destination)
    if (-not (Test-Path -LiteralPath $destination)) { throw "Falta la efeméride $Name" }
}

function Set-StkScenario([string]$Name,[string]$End) {
    $null = Invoke-Stk "New / Scenario $Name"
    try {
        $null = Invoke-Stk ('SetAnalysisTimePeriod * "{0}" "{1}"' -f $startUtc,$End)
        $null = Invoke-Stk 'SetEpoch * UseAnalysisStartTime'
        $null = Invoke-Stk 'Units_SetConnect / Default'
    } catch {
        $null = Invoke-Stk 'Unload / *'
        throw
    }
}

$status = [string](Invoke-Stk 'CheckScenario /')
if ($status.Trim() -ne '0') { throw 'Hay un escenario abierto en STK. Se conserva.' }
[string](Invoke-Stk 'GetSTKVersion /')
try {
    Set-StkScenario 'ATARI_E7_G3_CAD' '3 Mar 2030 00:00:00.000'
    try {
        Export-Satellite 'A2_61d' '7071137.000' '98.15945820' '10.68994720' '0' 10
        Export-Satellite 'S2C_61d' '7164137.000' '98.62000000' '78.18994720' '0' 10
    } finally { $null = Invoke-Stk 'Unload / *' }

    Set-StkScenario 'ATARI_E7_G3_S1D' '8 Jan 2030 00:00:00.000'
    try {
        Export-Satellite 'A2_7d' '7071137.000' '98.15945820' '10.68994720' '0' 20
        foreach ($phase in 14,15,16) {
            Export-Satellite "S1D_$($phase)_7d" '7071137.000' '98.18000000' '10.68994720' "$phase" 20
        }
    } finally { $null = Invoke-Stk 'Unload / *' }
} finally {
    [System.IO.File]::WriteAllLines((Join-Path $outPath 'STK_E7_G3_Connect.txt'),[string[]]($commands | ForEach-Object {$_.Replace($outPath,'{efemerides_temporales}')}))
}
Get-ChildItem -LiteralPath $outPath -Filter '*.e' | Select-Object Name,Length
