@echo off
rem mem.cmd - wrapper over tools\mem_index.py (UTF-8 output, run from any folder)
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
py -3 "%~dp0mem_index.py" %*
