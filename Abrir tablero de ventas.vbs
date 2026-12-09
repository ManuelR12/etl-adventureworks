' Abre el tablero de ventas (Streamlit) en su propia ventana, como una aplicacion.
' Doble clic para abrir. Necesita PostgreSQL prendido (la bodega bodega_adventure).
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
carpeta = fso.GetParentFolderName(WScript.ScriptFullName)
url = "http://localhost:8501"

' 1. Si el tablero no esta corriendo, se arranca oculto (sin ventana negra)
If Not Responde(url) Then
    sh.Run "cmd /c cd /d """ & carpeta & """ && python -m streamlit run visualizacion\app.py --server.headless true --server.port 8501", 0, False
    For i = 1 To 40
        WScript.Sleep 500
        If Responde(url) Then Exit For
    Next
End If

' 2. Se abre en una ventana propia de Edge, sin barra de direcciones ni pestanas
sh.Run """C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"" --app=" & url & " --window-size=1440,900", 1, False

Function Responde(direccion)
    On Error Resume Next
    Set http = CreateObject("MSXML2.ServerXMLHTTP")
    http.setTimeouts 1000, 1000, 1000, 1000
    http.Open "GET", direccion & "/_stcore/health", False
    http.Send
    Responde = (Err.Number = 0 And http.Status = 200)
    On Error GoTo 0
End Function
