@echo off
cd /d D:\ZM\FDE\steam-sense
echo Starting SteamSense...
start http://localhost:8501
python -m streamlit run app.py --server.port 8501 --server.headless true
pause
