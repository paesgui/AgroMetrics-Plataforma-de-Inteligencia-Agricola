@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
py -3.13 -m pip install -r requirements.txt || goto fim
py -3.13 transform\transform_ibge_pam.py || goto fim
py -3.13 validate\validate_ibge_pam.py || goto fim
py -3.13 validate\validate_ibge_duplicates.py || goto fim
py -3.13 transform\build_gold_producao.py || goto fim
:fim
pause
