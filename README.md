# ovladacka
ovladacka is a simple tool to control [wallckr](https://github.com/ladapn/wallckr) mobile robot and to receive, process and store data the robot sends back. 

## Getting Started
### Clone this repository
`$ git clone https://github.com/ladapn/ovladacka.git`
### Install dependencies
`$ pip install -r requirements.txt`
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
`$ python ovladacka.py`

By default, `connection.json` and `packet_definition.json` are read from the ovladacka folder, wherever you run it 
from. To use different files, pass them on the command line:

| Option                                | File                     |
|---------------------------------------|--------------------------|
| `-c FILE`, `--config FILE`            | connection configuration |
| `-p FILE`, `--packet-definition FILE` | packet definition        |

`$ python ovladacka.py -c my_robot.json -p my_packets.json`

Robot data is written to `robot_outputs/` in the current folder, one subfolder per run. Use `-o DIR`/`--output-dir DIR`
to write it somewhere else:

`$ python ovladacka.py -o ~/wallckr_data`

Use `-v`/`--verbose` to also show ovladacka's debug messages, such as every burst of raw data received from the robot.

#### Simulation mode
`$ python ovladacka.py --simulate`

ovladacka runs without a robot and without `connection.json`. A simulated robot sends a status packet and a 
measurement from each ultrasound sensor ten times per second, which are processed and written to `robot_outputs/` just 
like real robot data. Commands from the keyboard are accepted but ignored. The other options work the same as in 
normal mode.

## Deta exchange with robot
### Data sent from ovladacka to robot
ovladacka captures keyboard and turns certain keystrokes to commands for the robot. 

| Key         | Robot Command                            |
|-------------|------------------------------------------|
| Up arrow    | Increase speed by one step               |
| Down arrow  | Decrease speed by one step               |
| Left arrow  | Turn front wheels one step left*         |
| Right arrow | Turn front wheels one step right*        |
| Space | Center front wheels*                     |
| Left Shift | Disable/Enable automatic operation       |
| Escape | Disconnect from robot and quit ovladacka |

\* will be overwritten when automatic operation enabled.

Other keys are ignored. 

### Data sent from robot to ovladacka
Robot sends asynchronously various data such as sensor measurements, information about its status etc. The data is 
divided into simple packets. These packets are received, decoded and writen to files. Only packets defined in 
[packet_definition.json](packet_definition.json) are considered. More information about this file can be found 
[here](doc/packet_definition.md). 

## Known issues
### Wayland issues
ovladacka uses pynput package to capture keyboard and pynput does not seem to work on Wayland

Workaround: use Xorg instead 

## Contributing
In case you would like to fix or improve anything, feel free to create a pull request. 

## License
This project is licensed under the MIT license.