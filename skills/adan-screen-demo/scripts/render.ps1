$ErrorActionPreference = 'Stop'
if (!$args.Count) { throw '请提供一个或多个镜头计划 JSON 路径' }

$pythonExe = $env:ADAN_SCREEN_DEMO_PYTHON
if (!$pythonExe) {
    $codexPython = Join-Path $HOME '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
    $pythonExe = if (Test-Path -LiteralPath $codexPython) { $codexPython } else { 'python' }
}

$assetWorkspace = $env:ADAN_SCREEN_DEMO_WORKSPACE
if (!$assetWorkspace) { $assetWorkspace = (Get-Location).Path }
$previousPythonPath = $env:PYTHONPATH
try {
    $localDependencies = foreach ($relativePath in @('tools/python_pkgs', '.video-edit-deps')) {
        $candidate = Join-Path $assetWorkspace $relativePath
        if (Test-Path -LiteralPath $candidate -PathType Container) { $candidate }
    }
    if ($localDependencies) {
        $env:PYTHONPATH = (@($localDependencies) + @($previousPythonPath) | Where-Object { $_ }) -join [IO.Path]::PathSeparator
    }
    & $pythonExe -X utf8 (Join-Path $PSScriptRoot 'demo.py') @args
    if ($LASTEXITCODE) { throw "交互动效渲染失败，退出码 $LASTEXITCODE" }
} finally {
    $env:PYTHONPATH = $previousPythonPath
}
