export CYCLONEDDS_HOME=$PWD/deps/cyclonedds/build/install
export CYCLONEDDS_PYTHON_HOME=$PWD/deps/cyclonedds-python

source deps/venv/bin/activate && \
python -m pip install --quiet -r ./requirements-dev.txt && \
python -m pytest --cov --cov-report=term --cov-report=html "$@"
