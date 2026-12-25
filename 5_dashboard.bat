@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
py -3.13 -m pip install -r requirements.txt reportlab openpyxl || goto fim
py -3.13 -m streamlit run app\inicio.py
:fim
pause
