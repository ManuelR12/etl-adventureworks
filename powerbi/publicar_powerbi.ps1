# publicar_powerbi.ps1 : sube AdventureWorks_Ventas.pbix a "Mi area de trabajo" de Power BI
# y lo abre en el navegador. Pide iniciar sesion con la cuenta de Microsoft (ventana oficial).
$ErrorActionPreference = "Stop"
$carpeta = Split-Path -Parent $MyInvocation.MyCommand.Path
$pbix = Join-Path $carpeta "AdventureWorks_Ventas.pbix"
$log = Join-Path $carpeta "publicar_powerbi.log"
try {
    Write-Host "1. Inicie sesion en la ventana de Microsoft (puede quedar detras de esta ventana)..." -ForegroundColor Cyan
    "INICIANDO" | Set-Content $log -Encoding utf8
    $cuenta = Connect-PowerBIServiceAccount
    Write-Host "   Sesion iniciada: $($cuenta.UserName)" -ForegroundColor Green
    "SESION|$($cuenta.UserName)" | Set-Content $log -Encoding utf8
    Write-Host "2. Subiendo $pbix (puede tardar un minuto)..." -ForegroundColor Cyan
    $reporte = New-PowerBIReport -Path $pbix -Name "AdventureWorks_Ventas" -ConflictAction CreateOrOverwrite
    Write-Host "   Reporte publicado: $($reporte.WebUrl)" -ForegroundColor Green
    "OK|$($reporte.Id)|$($reporte.WebUrl)" | Set-Content $log -Encoding utf8
    Start-Process $reporte.WebUrl
} catch {
    Write-Host "ERROR: $($_.Exception.Message)" -ForegroundColor Red
    "ERROR|$($_.Exception.Message)" | Set-Content $log -Encoding utf8
}
Write-Host "Puede cerrar esta ventana."
