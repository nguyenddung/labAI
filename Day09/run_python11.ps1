param(
    [switch]$Offline,
    [switch]$Package
)

$PythonExe = 'C:\Users\PC\anaconda3\envs\python11\python.exe'
if (-not (Test-Path -LiteralPath $PythonExe)) {
    throw "python11 was not found at $PythonExe"
}

if ($Package) {
    & $PythonExe package_submission.py
    exit $LASTEXITCODE
}

$RunArgs = @('-m', 'src.main')
if ($Offline) {
    $RunArgs += '--offline'
}
& $PythonExe @RunArgs
exit $LASTEXITCODE

