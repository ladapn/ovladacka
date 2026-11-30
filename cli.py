import argparse

CONFIG_FILE = 'connection.json'


def parse_args(argv=None):
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description='Control the wallckr robot and record the data it sends back')
    parser.add_argument('-c', '--config', default=CONFIG_FILE,
                        help=f'path to the connection configuration file (default: {CONFIG_FILE})')
    return parser.parse_args(argv)
