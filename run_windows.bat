@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [SilverDrive Korea] 실행 준비 중...
if exist ".venv\Scripts\python.exe" goto install
echo 가상환경 .venv 를 만듭니다. Python 3.11 이상이 필요합니다.
python -m venv .venv
if errorlevel 1 goto nopython
:install
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip -q
python -m pip install -r requirements.txt -q
if errorlevel 1 goto pipfail
echo 브라우저에서 http://localhost:8501 이 열립니다. 종료하려면 이 창에서 Ctrl+C
python -m streamlit run app.py --server.headless false
pause
exit /b 0
:nopython
echo Python을 찾을 수 없습니다. python.org 에서 설치한 뒤 다시 실행하세요.
pause
exit /b 1
:pipfail
echo 패키지 설치에 실패했습니다. 인터넷 연결을 확인하세요.
pause
exit /b 1
