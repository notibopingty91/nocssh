@echo off
setlocal
py -m pip install -r requirements.txt
py -m PyInstaller --noconfirm --clean --onefile --windowed --name NocSSH --collect-all PySide6 src\main.py
if errorlevel 1 exit /b 1
echo Built dist\NocSSH.exe
