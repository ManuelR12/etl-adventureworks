' Apaga el servidor del tablero de ventas (Streamlit) que quedo corriendo en segundo plano.
Set sh = CreateObject("WScript.Shell")
sh.Run "powershell -NoProfile -Command ""Get-CimInstance Win32_Process -Filter \""Name='python.exe'\"" | Where-Object { $_.CommandLine -like '*streamlit*app.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }""", 0, True
MsgBox "Tablero de ventas cerrado.", 64, "Ventas Adventure Works"
