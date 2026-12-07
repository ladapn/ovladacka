import argparse
import logging
from importlib import resources

from ovladacka.connection import connection_config_reader

# The default packet definition is shipped inside the package (package data)
PACKET_DEF_FILE = resources.files('ovladacka') / 'packet_definition.json'
OUTPUT_DIR = 'robot_outputs'
# Top-level names of ovladacka's own loggers: all modules log under 'ovladacka', and a module run with python -m
# (e.g. python -m ovladacka.app) logs as '__main__'
APP_LOGGERS = ('ovladacka', '__main__')


def parse_args(argv=None):
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description='Control the wallckr robot and record the data it sends back')
    parser.add_argument('-c', '--config',
                        help='path to the connection configuration file (default: connection.json in the current '
                             'folder, or else in the user config folder, '
                             f'{connection_config_reader.user_config_file()})')
    parser.add_argument('-p', '--packet-definition', default=PACKET_DEF_FILE,
                        help='path to the packet definition file '
                             '(default: the packet_definition.json installed with ovladacka)')
    parser.add_argument('-o', '--output-dir', default=OUTPUT_DIR,
                        help=f'folder to write robot data into; each run gets its own subfolder '
                             f'(default: {OUTPUT_DIR} in the current folder)')
    parser.add_argument('-s', '--simulate', action='store_true',
                        help='run without robot, using simulated robot data; no connection configuration is needed')
    parser.add_argument('-v', '--verbose', action='store_true',
                        help='show debug messages, including the raw data received from the robot')
    return parser.parse_args(argv)


def configure_logging(verbose=False):
    """
    Set up logging: INFO and above from everything, plus DEBUG from ovladacka's own loggers if verbose
    :param bool verbose: show ovladacka's debug messages, without the debug messages of libraries such as bleak
    """
    logging.basicConfig(level=logging.INFO)
    if verbose:
        for name in APP_LOGGERS:
            logging.getLogger(name).setLevel(logging.DEBUG)
