@echo off
cd /d "%~dp0"
cl /nologo /EHsc /O2 /std:c++17 main.cpp mandelbrotSerial.cpp mandelbrotThread.cpp ppm.cpp /Fe:mandelbrot.exe
if errorlevel 1 exit /b 1
py -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
py experiment.py
if errorlevel 1 exit /b 1
echo Completed. See README.md and results.
