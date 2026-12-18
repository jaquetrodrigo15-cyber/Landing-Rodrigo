"""CRM de escritorio para Windows. Un usuario local por perfil."""
import os
import secrets
import subprocess
import sys
import webbrowser
from pathlib import Path

from werkzeug.serving import make_server

root = Path(os.environ["LOCALAPPDATA"]) / "MontanaLab"
root.mkdir(parents=True, exist_ok=True)
url = "http://127.0.0.1:5087/crm/monti"


def credential(show=False):
    # Windows DPAPI. La contraseña no viaja como argumento ni se imprime en consola.
    script = r"""
$ErrorActionPreference = 'Stop'
$file = Join-Path $env:LOCALAPPDATA 'MontanaLab\admin.dpapi'
if (-not (Test-Path -LiteralPath $file)) {
    $bytes = New-Object byte[] 18
    $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    $generator.GetBytes($bytes)
    $generator.Dispose()
    $value = [Convert]::ToBase64String($bytes).Replace('+','-').Replace('/','_')
    $encrypted = ConvertFrom-SecureString (ConvertTo-SecureString $value -AsPlainText -Force)
    $stream = [IO.File]::Open($file, 'CreateNew', 'Write', 'None')
    try {
        $raw = [Text.Encoding]::ASCII.GetBytes($encrypted)
        $stream.Write($raw, 0, $raw.Length)
    } finally { $stream.Dispose() }
}
$secure = ConvertTo-SecureString ([IO.File]::ReadAllText($file))
$value = [Net.NetworkCredential]::new('admin',$secure).Password
"""
    if show:
        script += r"""
Add-Type -AssemblyName System.Windows.Forms
[Windows.Forms.Application]::EnableVisualStyles()
$window = New-Object Windows.Forms.Form
$window.Text = 'MONTI | Acceso al CRM en esta PC'
$window.ClientSize = New-Object Drawing.Size(450,200)
$window.StartPosition = 'CenterScreen'
$window.TopMost = $true
$window.Font = New-Object Drawing.Font('Segoe UI',11)
$label = New-Object Windows.Forms.Label
$label.SetBounds(22,14,400,60)
$label.Text = "Usuario     admin`nClave del CRM local"
$box = New-Object Windows.Forms.TextBox
$box.SetBounds(22,77,405,36)
$box.ReadOnly = $true
$box.UseSystemPasswordChar = $true
$box.Text = $value
$toggle = New-Object Windows.Forms.CheckBox
$toggle.SetBounds(22,122,185,45)
$toggle.Text = 'Mostrar clave'
$toggle.Add_CheckedChanged({$box.UseSystemPasswordChar = -not $toggle.Checked})
$button = New-Object Windows.Forms.Button
$button.SetBounds(232,123,195,43)
$button.Text = 'Copiar clave'
$button.Add_Click({[Windows.Forms.Clipboard]::SetText($box.Text);$button.Text='Clave copiada'})
$window.Controls.AddRange(@($label,$box,$toggle,$button))
[void]$window.ShowDialog()
"""
    else:
        script += "[Console]::Write($value)"
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([str(shell), "-NoProfile", "-STA", "-Command", script],
                            env={k:v for k,v in os.environ.items() if k.upper() != "PSMODULEPATH"},
                            capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError("No se pudo acceder a la credencial local de Windows.")
    if not show:
        value = result.stdout.decode("ascii").strip()
        if len(value) != 24:
            raise RuntimeError("La credencial local no es válida.")
        return value


def start():
    os.environ["SECRET_KEY"] = secrets.token_hex(32)
    os.environ["GMAIL_APP_PASSWORD"] = ""
    os.environ["CRM_DB"] = str(root / "pruebas.sqlite")
    from server import app
    app.config.update(LOCAL_DESKTOP=True, SESSION_COOKIE_SECURE=False, TRUSTED_HOSTS=["127.0.0.1"],
                      SESSION_COOKIE_NAME="monti_local", LOCAL_PASSWORD=credential())
    http = make_server("127.0.0.1", 5087, app, threaded=True)
    print("MONTI | Usuario admin | Deja esta ventana abierta.", flush=True)
    print(url, flush=True)
    webbrowser.open(url)
    http.serve_forever()


if __name__ == "__main__":
    if "--mostrar" in sys.argv:
        credential(show=True)
    else:
        start()
