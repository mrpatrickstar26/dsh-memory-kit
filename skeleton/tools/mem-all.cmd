@echo off
rem mem-all.cmd - workspace index (all *.md) over tools\mem_index.py
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
py -3 "%~dp0mem_index.py" %*
