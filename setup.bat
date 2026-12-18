@echo off
chcp 65001 >nul
cd /d "%~dp0"
call :findpy || goto nopy
echo [1/3] Установка библиотек Python...
%PY% -m pip install --disable-pip-version-check -q -r requirements.txt || goto nopip
echo.
echo [2/3] Подключение к PostgreSQL...
%PY% app\configure_db.py || goto err
echo.
echo [3/3] Создание базы данных travelplan...
%PY% app\setup_db.py || goto err
echo.
echo Готово. Запуск программы...
start "" %PYW% app\main.py
exit /b 0

:findpy
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && (set "PY=py -3" & set "PYW=pyw -3" & exit /b 0)
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && (set "PY=python" & set "PYW=pythonw" & exit /b 0)
exit /b 1

:nopy
echo Не найден Python 3.10 или новее.
echo Установите его с https://www.python.org/downloads/ (отметьте «Add python.exe to PATH») и запустите setup.bat снова.
pause
exit /b 1

:nopip
echo.
echo Не удалось установить библиотеки. Проверьте подключение к интернету и запустите setup.bat снова.
pause
exit /b 1

:err
echo.
echo Установка не завершена, сообщение об ошибке выше.
echo Убедитесь, что PostgreSQL установлен и запущен, и запустите setup.bat снова.
pause
exit /b 1
