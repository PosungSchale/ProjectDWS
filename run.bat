@echo off
chcp 65001 > nul
echo ========================================================
echo       Project DWS - 수능 시험지 검색 솔루션 실행
echo ========================================================
echo.

echo [1/2] 필수 라이브러리 설치 및 업데이트 확인 중...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo [오류] 라이브러리 설치 중 문제가 발생했습니다.
    echo Python이 설치되어 있는지, 인터넷이 연결되어 있는지 확인해주세요.
    pause
    exit /b
)

echo.
echo [2/2] 프로그램 실행 중...
echo 브라우저가 자동으로 열립니다. 잠시만 기다려주세요.
echo.
python -m streamlit run app.py

pause
