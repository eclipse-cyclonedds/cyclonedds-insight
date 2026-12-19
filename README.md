[![Website](https://img.shields.io/badge/web-cyclonedds.io-blue)](https://cyclonedds.io)
[![License](https://img.shields.io/badge/License-EPL%202.0-blue)](https://choosealicense.com/licenses/epl-2.0/)
[![License](https://img.shields.io/badge/License-EDL%201.0-blue)](https://choosealicense.com/licenses/edl-1.0/)
[![Community](https://img.shields.io/badge/discord-join%20community-5865f2)](https://discord.gg/BkRYQPpZVV)
[![Code Coverage](https://codecov.io/gh/eclipse-cyclonedds/cyclonedds-insight/graph/badge.svg)](https://codecov.io/github/eclipse-cyclonedds/cyclonedds-insight)


# CycloneDDS Insight

***Looking for binaries?***
- The latest master build can be downloaded [here](https://dev.azure.com/eclipse-cyclonedds/cyclonedds-insight/_build?definitionId=19&repositoryFilter=8&branchFilter=1200%2C1200%2C1200%2C1200&statusFilter=succeeded) click on latest build / "4 published".
- Released versions are available on the [GitHub Releases](https://github.com/eclipse-cyclonedds/cyclonedds-insight/releases) page (see attached assets).

## Overview

A graphical tool to visualize the current DDS system.

Access the documentation [here](https://cyclonedds.io/docs/cyclonedds-insight/latest) for more information, user manuals and more.

![`cyclonedds insight`](docs/manual/_static/images/cyclonedds-insight.png)

Features:

- Show topics
- Show reader/writer on a topic
- Show qos of each reader/writer
- Show qos mismatches
- Dark and light mode support
- Runs on MacOS, Windows, Linux
- Import idl files
- Create Reader to Listen to a topic

## Development Setup

1. Execute `build.sh` once to set up the project and dependencies.
2. After the initial build or each code change you only need to run: `run.sh`.
3. Run the unit tests with `test.sh`. It prints a coverage summary and writes
   an HTML report to `htmlcov/`. Arguments are passed on to pytest, for example
   `./test.sh tests/test_replay_model.py`.

For windows use the `.bat` alternatives.

The CI pipeline runs the unit tests on Linux, macOS and Windows before
packaging and publishes the test results and the coverage report.

## How to build

### MacOS / Linux

```bash
./build.sh
```

### Windows

```bash
.\build.bat
```
