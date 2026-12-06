#!/usr/bin/env bash
# SCANF - one-click setup and run for macOS / Linux
cd "$(dirname "$0")"
if [ ! -d venv ]; then
  echo "Creating virtual environment..."
  python3 -m venv venv
fi
source venv/bin/activate
echo "Installing requirements..."
pip install -r requirements.txt
echo
echo "Starting SCANF at http://127.0.0.1:5000"
python app.py
