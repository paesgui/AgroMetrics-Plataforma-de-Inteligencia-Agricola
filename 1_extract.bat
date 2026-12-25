@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
py -3.13 -m pip install -r requirements.txt || goto fim
py -3.13 extract\extract_ibge_pam.py || goto fim
py -3.13 extract\extract_inmet.py || goto fim
py -3.13 extract\extract_conab.py || goto fim
py -3.13 extract\extract_ibge_geo.py || goto fim
:fim
pause
