@echo off
rem Sube AdventureWorks_Ventas.pbix a Power BI en linea y lo abre en el navegador
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0publicar_powerbi.ps1"
pause
