@echo off
chcp 65001 >nul
echo 检查依赖...
"D:\software\python\python.exe" -c "import customtkinter" 2>nul
if errorlevel 1 (
    echo 正在安装 customtkinter，请稍候...
    "D:\software\python\python.exe" -m pip install customtkinter -q
)
echo 启动番茄钟...
start "" "D:\software\python\python.exe" "%~dp0pomodoro.py"
