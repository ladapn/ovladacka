import json
import logging

logger = logging.getLogger(__name__)


def read_connection_configuration(config_path):
    """
    Read Bluetooth Low Energy (BTLE) connection information from given config file in json format
    :param config_path: configuration file name
    :return: dictionary holding configuration data, None if file cannot be read or parsed
    """
    try:
        with open(config_path, 'r') as config_file:
            return json.load(config_file)
    except FileNotFoundError:
        logger.error(f'Connection configuration file "{config_path}" was not found. Please create it based on the '
                     'template "connection.json.TEMPLATE" in the ovladacka repository')
    except OSError as e:
        logger.error(f'Cannot read connection configuration file "{config_path}": {e}')
    except json.JSONDecodeError as e:
        logger.error(f'Connection configuration file "{config_path}" is not valid JSON: {e}')

    return None
