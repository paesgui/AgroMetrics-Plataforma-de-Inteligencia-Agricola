@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
py -3.13 -m pip install -r requirements.txt || goto fim
py -3.13 transform\transform_inmet.py || goto fim
py -3.13 validate\validate_inmet.py || goto fim
py -3.13 validate\validate_inmet_coverage.py || goto fim
py -3.13 transform\build_gold_clima.py || goto fim
:fim
pause
