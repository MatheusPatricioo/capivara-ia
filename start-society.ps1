<#
.SYNOPSIS
    Starts the garden society: its brain (in its own window) and the Godot world on the
    garden scene, talking to each other on port 8798.

.DESCRIPTION
    1. Opens the society's brain (python -m src.run_society_world) in a new PowerShell
       window, so its audit log stays visible, unless one already answers on the port.
    2. Waits for its WebSocket server, then runs the garden scene in Godot with
       CAPYBARA_BRAIN_URL pointing at it (skipped with -SkipWorld, which is how the garden
       scene starts the society when it is played from the Godot editor).

    This script starts no model: the society's minds are rules (python -m src.run_society_world
    --modelo adds a local Ollama model). PostgreSQL is optional: with it the world is saved and
    journaled, without it the society runs unsaved. The mother's recall uses Ollama's embedder
    when the older brain's memory holds discoveries. The audit log is also a file.
    The Godot executable comes from -GodotPath, the GODOT_PATH environment variable or a
    "godot" command on the PATH. Python comes from -Python, the CAPYBARA_PYTHON environment
    variable or the project's .venv.

.EXAMPLE
    .\start-society.ps1
    .\start-society.ps1 -Editor
    .\start-society.ps1 -SkipWorld -Seed 8
#>
param(
    [string]$GodotPath = $env:GODOT_PATH,
    [string]$Python = $env:CAPYBARA_PYTHON,
    # Opens the Godot editor on the society's project instead of running the garden scene.
    [switch]$Editor,
    # Starts only the society's brain.
    [switch]$SkipWorld,
    [int]$Seed = 7,
    [int]$Port = 8798,
    [int]$WaitSeconds = 20
)

$ErrorActionPreference = "Stop"
$projectRoot = $PSScriptRoot
$brainDirectory = Join-Path $projectRoot "brain"
$worldDirectory = Join-Path $projectRoot "world"
$gardenScene = "res://scenes/society/garden_society.tscn"

function Test-SocietyListening {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $client.Connect("127.0.0.1", $Port)
        return $true
    } catch {
        return $false
    } finally {
        $client.Dispose()
    }
}

if (-not $Python) {
    $Python = Join-Path $projectRoot ".venv\Scripts\python.exe"
}
if (-not (Test-Path $Python)) {
    throw "Python not found at $Python. Pass -Python or set CAPYBARA_PYTHON."
}

if (Test-SocietyListening) {
    Write-Host "The garden society already answers on port $Port."
} else {
    $command = "& '$Python' -m src.run_society_world --seed $Seed --port $Port"
    Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", $command -WorkingDirectory $brainDirectory
    $deadline = (Get-Date).AddSeconds($WaitSeconds)
    while (-not (Test-SocietyListening)) {
        if ((Get-Date) -gt $deadline) {
            throw "The garden society did not answer on port $Port within $WaitSeconds s; see its window."
        }
        Start-Sleep -Milliseconds 300
    }
    Write-Host "Garden society listening on ws://127.0.0.1:$Port"
}

if ($SkipWorld) {
    return
}

if (-not $GodotPath) {
    $GodotPath = (Get-Command godot -ErrorAction SilentlyContinue).Source
}
if (-not $GodotPath -or -not (Test-Path $GodotPath)) {
    throw "Godot not found. Pass -GodotPath or set GODOT_PATH."
}

# The world talks to the society, never to the capybara's brain, and so never starts it.
$env:CAPYBARA_BRAIN_URL = "ws://127.0.0.1:$Port"
$env:CAPYBARA_SOCIETY_URL = "ws://127.0.0.1:$Port"
$godotArguments = if ($Editor) { @("--path", $worldDirectory, "--editor") } else { @("--path", $worldDirectory, $gardenScene) }
Start-Process -FilePath $GodotPath -ArgumentList $godotArguments
