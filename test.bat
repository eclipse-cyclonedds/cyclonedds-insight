set "CYCLONEDDS_HOME=%cd%\deps\cyclonedds\build\install" && ^
set "CYCLONEDDS_PYTHON_HOME=%cd%\deps\cyclonedds-python" && ^
.\deps\venv\Scripts\activate.bat && ^
python -m pip install --quiet -r .\requirements-dev.txt && ^
python -m pytest --cov --cov-report=term --cov-report=html %*
