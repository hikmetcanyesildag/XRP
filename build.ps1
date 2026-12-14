$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$py='.\.venv\Scripts\python.exe'
& $py -m PyInstaller --noconfirm TranskriptStudio.spec
if ($LASTEXITCODE) {throw 'PyInstaller failed'}

& $py pack.py
if ($LASTEXITCODE) {throw 'paket'}
& C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:x64 /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll /win32icon:resources\icon.ico /resource:studio.zip,studio /out:TranskriptStudio-Kurulum.exe Setup.cs
if ($LASTEXITCODE) {throw 'derleme'}
