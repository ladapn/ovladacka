# ovladacka
ovladacka is a simple tool to control [wallckr](https://github.com/ladapn/wallckr) mobile robot and to receive, process and store data the robot sends back. 

## Getting Started
### Clone this repository
`$ git clone https://github.com/ladapn/ovladacka.git`
### Install dependencies
Requires Python 3.11+.

Dependencies are managed with [uv](https://docs.astral.sh/uv/). Install uv (see its 
[installation guide](https://docs.astral.sh/uv/getting-started/installation/)), then run in the cloned repository:

`$ uv sync`

This creates a virtual environment in `.venv` with the exact dependency versions from `uv.lock` (uv also downloads a 
suitable Python if none is installed) and installs ovladacka into it in editable mode, together with the development 
tools.

ovladacka opens a Qt window, so it needs a graphical session. On Linux with X11, Qt also needs the system package 
`libxcb-cursor0` (e.g. `$ sudo apt install libxcb-cursor0`).

Without uv, `$ pip install -e .` also works, but it doesn't use the locked versions: pip installs any dependency 
versions that meet the minimums in `pyproject.toml`. To get the development tools (pytest, ruff) as well, use 
`$ pip install -e . --group dev` (needs pip 25.1 or newer).

Only editable installs (`uv sync` or `pip install -e .`) are supported: the default `connection.json` and 
`packet_definition.json` are still read from the cloned repository, so keep it in place. With a plain 
`pip install .`, ovladacka stops with an error unless you pass the files with `-p` (and `-c`, except in simulation 
mode).
### Configure robot connection
NOTE: if you wish to work only in simulation mode, you can skip this part

Create a copy of `connection.json.TEMPLATE` file and delete the `.TEMPLATE` suffix from the name of your copy. 
Open your copy and fill in the information about the required connection type. 

The robot is found by its advertised `name` (`wallckr` if left out). If `address` is filled in, ovladacka connects to 
that address directly instead of scanning.

The template is set up for [wallckr-z2](https://github.com/ladapn/wallckr-z2), which uses the Nordic UART Service: 
commands are written to `rx_char_uuid`, data from the robot arrives as notifications on `tx_char_uuid`. The original 
wallckr uses an HM-10 module with one characteristic for both directions; for it, replace the two with:

`"char_uuid": "0000FFE1-0000-1000-8000-00805F9B34FB"`
### Run it
#### Normal mode
`$ uv run ovladacka`

(`$ uv run python ovladacka.py` works too.) To run it from another folder, point uv at the repository with 
`--project`, e.g. `$ uv run --project ~/ovladacka ovladacka`. If you activate the virtual environment 
(`$ source .venv/bin/activate`, or `.venv\Scripts\activate` on Windows), the `ovladacka` command can be used 
directly, from any folder.

By default, `connection.json` and `packet_definition.json` are read from the ovladacka folder, wherever you run it 
from. To use different files, pass them on the command line:

| Option                                | File                     |
|---------------------------------------|--------------------------|
| `-c FILE`, `--config FILE`            | connection configuration |
| `-p FILE`, `--packet-definition FILE` | packet definition        |

`$ uv run ovladacka -c my_robot.json -p my_packets.json`

Robot data is written to `robot_outputs/` in the current folder, one subfolder per run. Use `-o DIR`/`--output-dir DIR`
to write it somewhere else:

`$ uv run ovladacka -o ~/wallckr_data`

Use `-v`/`--verbose` to also show ovladacka's debug messages, such as every burst of raw data received from the robot.

#### Simulation mode
`$ uv run ovladacka --simulate`

ovladacka runs without a robot and without `connection.json`. A simulated robot sends a status packet and a 
measurement from each ultrasound sensor ten times per second, which are processed and written to `robot_outputs/` just 
like real robot data. Commands from the keyboard are accepted but ignored. The other options work the same as in 
normal mode.

#### Exit status
ovladacka exits with a status that tells scripts how the run ended:

| Status | Meaning                                                                                                 |
|--------|---------------------------------------------------------------------------------------------------------|
| 0      | Normal quit (Escape or closing the window)                                                              |
| 1      | Error: ovladacka could not start (e.g. missing or invalid file, robot cannot be connected to), or an unexpected error (traceback) |
| 2      | Invalid command line options                                                                            |
| 3      | Connection to the robot was lost while running; data received until then were saved                     |

Interrupting ovladacka with Ctrl+C ends it with the shell's usual status for SIGINT (130).

## Data exchange with robot
### Data sent from ovladacka to robot
ovladacka opens a small window titled "Ovladacka Keyboard Control" and turns certain keystrokes to commands for the 
robot. Keys are only captured while this window has keyboard focus, so click it if it does not get focus on its own.

| Key         | Robot Command                            |
|-------------|------------------------------------------|
| Up arrow    | Increase speed by one step               |
| Down arrow  | Decrease speed by one step               |
| Left arrow  | Turn front wheels one step left*         |
| Right arrow | Turn front wheels one step right*        |
| Space       | Center front wheels*                     |
| Shift       | Disable/Enable automatic operation       |
| Escape      | Disconnect from robot and quit ovladacka |

\* will be overwritten when automatic operation enabled.

Other keys are ignored. Closing the window has the same effect as Escape.

### Data sent from robot to ovladacka
Robot sends asynchronously various data such as sensor measurements, information about its status etc. The data is 
divided into simple packets. These packets are received, decoded and written to files. Only packets defined in 
[packet_definition.json](packet_definition.json) are considered. More information about this file can be found 
[here](doc/packet_definition.md). 

## Known issues
### Keyboard window may not get focus on Wayland
Depending on the compositor, the keyboard window may open without focus, and then key presses are not captured. 
Workaround: click the window before pressing any keys.

## Contributing
In case you would like to fix or improve anything, feel free to create a pull request. 

### Development
`uv sync` also installs the development tools (pytest, ruff), from the `dev` dependency group in `pyproject.toml`. 
Run the tests with:

`$ QT_QPA_PLATFORM=offscreen uv run pytest`

Check the code with ruff (the rules are set in `[tool.ruff]` in `pyproject.toml`):

`$ uv run ruff check .`

`$ uv run ruff check --fix .` fixes the findings that can be fixed automatically. Formatting (`ruff format`) is not 
applied or checked yet.

Runtime dependencies are listed in `[project] dependencies` in `pyproject.toml`, development tools in 
`[dependency-groups] dev`. After changing them, update the lock file with `$ uv lock` (or add a dependency with 
`$ uv add PACKAGE`, which does both) and commit `uv.lock` together with `pyproject.toml`. `uv.lock` covers all 
platforms (Linux, macOS, Windows) and all supported Python versions.

The tests and the ruff check are run on every push and pull request by GitHub Actions.

## License
This project is licensed under the MIT license.