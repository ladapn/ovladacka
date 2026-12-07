import json
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

CONFIG_FILE_NAME = 'connection.json'
TEMPLATE_URL = 'https://github.com/ladapn/ovladacka/blob/master/connection.json.TEMPLATE'


def user_config_file():
    """
    :return Path: connection.json in the user config folder, $XDG_CONFIG_HOME/ovladacka (~/.config/ovladacka if
    XDG_CONFIG_HOME is not set to an absolute path)
    """
    config_home = os.environ.get('XDG_CONFIG_HOME', '')
    if not os.path.isabs(config_home):
        # Unset, empty or relative: the XDG Base Directory spec says to ignore a relative path
        config_home = Path.home() / '.config'
    return Path(config_home) / 'ovladacka' / CONFIG_FILE_NAME


def default_config_files():
    """
    :return list: places where connection.json is looked for if no file is given, in order: the current folder, then
    the user config folder
    """
    return [Path(CONFIG_FILE_NAME), user_config_file()]


def find_connection_configuration():
    """
    Find the default connection configuration file
    :return Path: the first of default_config_files() that exists, None if there is none (an error is logged)
    """
    candidates = default_config_files()
    for path in candidates:
        if path.is_file():
            return path
    looked_in = ', '.join(f'"{path.absolute()}"' for path in candidates)
    logger.error(f'Connection configuration file "{CONFIG_FILE_NAME}" was not found. Looked in: {looked_in}. Please '
                 f'create it in one of these places based on the template "connection.json.TEMPLATE" in the '
                 f'ovladacka repository ({TEMPLATE_URL}), or pass its path with -c')
    return None


def read_connection_configuration(config_path=None):
    """
    Read Bluetooth Low Energy (BTLE) connection information from given config file in json format
    :param config_path: configuration file name; if None, the file is looked for with find_connection_configuration()
    :return: dictionary holding configuration data, None if file cannot be found, read or parsed
    """
    if config_path is None:
        config_path = find_connection_configuration()
        if config_path is None:
            return None
        logger.info(f'Using connection configuration file "{config_path.absolute()}"')

    try:
        with open(config_path, 'r') as config_file:
            return json.load(config_file)
    except FileNotFoundError:
        logger.error(f'Connection configuration file "{config_path}" was not found. Please create it based on the '
                     f'template "connection.json.TEMPLATE" in the ovladacka repository ({TEMPLATE_URL})')
    except OSError as e:
        logger.error(f'Cannot read connection configuration file "{config_path}": {e}')
    except json.JSONDecodeError as e:
        logger.error(f'Connection configuration file "{config_path}" is not valid JSON: {e}')

    return None
