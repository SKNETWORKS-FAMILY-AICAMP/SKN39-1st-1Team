#!/usr/bin/env bash
# SilverDrive Korea 실행 스크립트 (macOS / Linux)
set -e
cd "$(dirname "$0")"
if [ ! -x ".venv/bin/python" ]; then
  echo "가상환경(.venv)을 만듭니다. Python 3.11 이상이 필요합니다."
  python3 -m venv .venv
fi
. .venv/bin/activate
python -m pip install --upgrade pip -q
python -m pip install -r requirements.txt -q
echo "브라우저에서 http://localhost:8501 을 여세요. 종료: Ctrl+C"
python -m streamlit run app.py --server.headless false
