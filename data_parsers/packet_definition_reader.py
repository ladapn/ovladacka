import json
import logging

logger = logging.getLogger(__name__)


def read_packet_definition(definition_file_name):
    """
    Read from a json file definition of packets coming from robot
    :param definition_file_name: filename of the configuration file
    :return: dictionary with packet id as a key - this dictionary holds another dictionary containing packet
    definitions, None if the file cannot be read or parsed
    """
    try:
        with open(definition_file_name, 'r') as definition_file:
            definitions = json.load(definition_file)
    except OSError as e:
        logger.error(f'Cannot read packet definition file "{definition_file_name}": {e}')
        return None
    except json.JSONDecodeError as e:
        logger.error(f'Packet definition file "{definition_file_name}" is not valid JSON: {e}')
        return None

    # TODO: perform input validity checks
    id_to_packet_info = {}
    for d in definitions:
        if not isinstance(d['id'], list):
            ids = [d['id']]
        else:
            ids = d['id']

        for packet_id in ids:
            id_to_packet_info[packet_id] = {key: d[key] for key in d if key != 'id'}

    return id_to_packet_info
