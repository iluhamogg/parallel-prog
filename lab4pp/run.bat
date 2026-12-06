@echo off
cd /d "%~dp0"
where nvcc >nul 2>&1 || goto fail
where cl >nul 2>&1 || goto fail
nvcc -O2 -std=c++17 -arch=sm_89 main.cu -o matrix_cuda.exe || goto fail
py -m pip install -r requirements.txt || goto fail
py experiment.py %* || goto fail
pause
exit /b 0
:fail
echo Failed. Use x64 Native Tools Command Prompt with CUDA Toolkit and Python installed.
pause
exit /b 1
