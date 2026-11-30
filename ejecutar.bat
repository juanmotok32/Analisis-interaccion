@echo off
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw analizar_bug.py & exit /b)
where pythonw >nul 2>nul && (start "" pythonw analizar_bug.py & exit /b)
echo No encontre Python. Instalalo desde https://www.python.org/downloads/ tildando "Add Python to PATH".
pause
