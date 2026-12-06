import argparse
import logging
import os

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(APP_DIR, 'connection.json')
PACKET_DEF_FILE = os.path.join(APP_DIR, 'packet_definition.json')
OUTPUT_DIR = 'robot_outputs'
# Top-level names of ovladacka's own loggers; ovladacka.py logs as '__main__' when run as a script
APP_LOGGERS = ('__main__', 'ovladacka', 'keyboard_manager', 'connection', 'data_parsers', 'data_writers')


def parse_args(argv=None):
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description='Control the wallckr robot and record the data it sends back')
    parser.add_argument('-c', '--config', default=CONFIG_FILE,
                        help='path to the connection configuration file '
                             '(default: connection.json in the ovladacka folder)')
    parser.add_argument('-p', '--packet-definition', default=PACKET_DEF_FILE,
                        help='path to the packet definition file '
                             '(default: packet_definition.json in the ovladacka folder)')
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
