@echo off
cd /d "%~dp0"
if not exist .venv (
    echo Creating virtual environment...
    py -m venv .venv || python -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt
python -m streamlit run app.py
pause
