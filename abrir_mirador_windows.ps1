$ErrorActionPreference = 'Stop'

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$port = 8001
$url = "http://127.0.0.1:$port/"
$database = Join-Path $projectRoot 'data\db.sqlite3'
$shell = New-Object -ComObject WScript.Shell

function Show-Message($message, $title, $style) {
    [void]$shell.Popup($message, 0, $title, $style)
}

function Test-Mirador {
    try {
        $response = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3
        return $response.Content.Contains('Restaurante El Mirador de Kilimanjaro')
    } catch {
        return $false
    }
}

function Test-Port {
    $client = New-Object System.Net.Sockets.TcpClient
    $pending = $null
    try {
        $pending = $client.BeginConnect('127.0.0.1', $port, $null, $null)
        if (-not $pending.AsyncWaitHandle.WaitOne(500)) {
            return $false
        }
        $client.EndConnect($pending)
        return $true
    } catch {
        return $false
    } finally {
        if ($pending) {
            $pending.AsyncWaitHandle.Close()
        }
        $client.Close()
    }
}

if (Test-Mirador) {
    Start-Process $url
    exit 0
}

if (Test-Port) {
    Show-Message "El puerto $port ya lo usa otra aplicación. Mirador no se ha iniciado." `
        'Restaurante El Mirador' 16
    exit 1
}

$batchFile = Join-Path $projectRoot 'iniciar_windows.bat'
if (-not (Test-Path $database)) {
    Start-Process -FilePath $env:ComSpec `
        -ArgumentList "/k call `"$batchFile`"" `
        -WorkingDirectory $projectRoot
    Show-Message 'Primera inicialización: deja abierta la ventana de comandos para ver la contraseña inicial y sigue las instrucciones.' `
        'Restaurante El Mirador' 64
    exit 0
}

$logDirectory = Join-Path $projectRoot 'data\logs'
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$outputLog = Join-Path $logDirectory 'inicio-salida.log'
$errorLog = Join-Path $logDirectory 'inicio-error.log'
$arguments = '/c call "{0}"' -f $batchFile
$env:MIRADOR_PORT = [string]$port
$env:MIRADOR_BACKGROUND = '1'
$server = Start-Process -FilePath $env:ComSpec `
    -ArgumentList $arguments `
    -WorkingDirectory $projectRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $outputLog `
    -RedirectStandardError $errorLog `
    -PassThru

for ($attempt = 0; $attempt -lt 60; $attempt++) {
    Start-Sleep -Seconds 2
    $server.Refresh()
    if ($server.HasExited) {
        break
    }
    if (Test-Mirador) {
        Start-Process $url
        exit 0
    }
}

$logFiles = "$outputLog`n$errorLog"
Show-Message "No se pudo iniciar Mirador. Revisa estos registros:`n$logFiles" `
    'Error al iniciar Restaurante El Mirador' 16
exit 1
