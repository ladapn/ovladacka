import json
import logging
import pathlib
import struct

logger = logging.getLogger(__name__)

REQUIRED_KEYS = ('id', 'name', 'structure', 'length', 'writer', 'header')
KNOWN_WRITERS = ('generic', 'ultrasound')
# Column names used by the ultrasound writer before they could be set by "header" (ids 100-103 were hard-coded)
LEGACY_USND_HEADER = ['front', 'right_front', 'right_center', 'right_back']


class PacketDefinitionError(Exception):
    """
    Exception to be thrown when packet definition is not valid. Method __str__() holds the actual reason
    """


def _validate_definition(index, definition):
    """
    Check a single packet definition (one element of the top-level list of packet_definition.json)
    :param int index: position of the definition in the file, used in error messages
    :param definition: the definition to check
    :raise PacketDefinitionError: if the definition is not valid
    :return: tuple of list of packet ids the definition applies to and the definition itself (with a default "header"
    filled in if the ultrasound writer is used without it)
    """
    if not isinstance(definition, dict):
        raise PacketDefinitionError(f'Packet definition #{index} is not a JSON object')

    if ('header' not in definition and definition.get('writer') == 'ultrasound' and 'id' in definition and
            isinstance(definition['id'], list) and len(definition['id']) == len(LEGACY_USND_HEADER)):
        logger.warning(f'Packet definition "{definition.get("name", f"#{index}")}": no "header", using '
                       f'{LEGACY_USND_HEADER}')
        definition = {**definition, 'header': LEGACY_USND_HEADER}

    missing = [key for key in REQUIRED_KEYS if key not in definition]
    if missing:
        raise PacketDefinitionError(f'Packet definition #{index} is missing required key(s): {", ".join(missing)}')

    name = definition['name']
    ids = definition['id'] if isinstance(definition['id'], list) else [definition['id']]
    if not ids or not all(isinstance(packet_id, int) and not isinstance(packet_id, bool) and 0 <= packet_id <= 255
                          for packet_id in ids):
        raise PacketDefinitionError(f'Packet definition "{name}": "id" must be an integer or a non-empty list of '
                                    f'integers, each in range 0-255')

    writer = definition['writer']
    if writer not in KNOWN_WRITERS:
        raise PacketDefinitionError(f'Packet definition "{name}": unknown writer "{writer}", expected one of: '
                                    f'{", ".join(KNOWN_WRITERS)}')

    structure = definition['structure']
    try:
        size = struct.calcsize(structure)
        field_count = len(struct.unpack(structure, bytes(size)))
    except (struct.error, TypeError) as e:
        raise PacketDefinitionError(f'Packet definition "{name}": invalid structure "{structure}": {e}')

    if size != definition['length']:
        raise PacketDefinitionError(f'Packet definition "{name}": structure "{structure}" is {size} bytes long, '
                                    f'but length is {definition["length"]}')

    header = definition['header']
    if not isinstance(header, list) or not all(isinstance(column, str) for column in header):
        raise PacketDefinitionError(f'Packet definition "{name}": "header" must be a list of strings')

    if writer == 'generic' and len(header) != field_count:
        raise PacketDefinitionError(f'Packet definition "{name}": header has {len(header)} columns, but structure '
                                    f'"{structure}" has {field_count} fields')

    if writer == 'ultrasound':
        if len(ids) < 2:
            raise PacketDefinitionError(f'Packet definition "{name}": writer "ultrasound" needs at least 2 packet ids '
                                        f'(front and at least one side sensor), got {len(ids)}')
        if field_count < 3:
            raise PacketDefinitionError(f'Packet definition "{name}": writer "ultrasound" needs a structure with at '
                                        f'least 3 fields (id, tick_ms, measurement), "{structure}" has {field_count}')
        if len(header) != len(ids):
            raise PacketDefinitionError(f'Packet definition "{name}": header has {len(header)} columns, but there are '
                                        f'{len(ids)} ultrasound packet ids')

    return ids, definition


def read_packet_definition(definition_file_name):
    """
    Read from a json file definition of packets coming from robot and check it is valid
    :param definition_file_name: filename of the configuration file, or an importlib.resources Traversable (such as
    the default cli.PACKET_DEF_FILE, which is not a file on disk when ovladacka is imported from a zip)
    :return: dictionary with packet id as a key - this dictionary holds another dictionary containing packet
    definitions, None if the file cannot be read, parsed or is not a valid packet definition
    """
    try:
        # A Traversable opens itself; a file name given as a string (e.g. with -p) is opened as a path
        path = definition_file_name if hasattr(definition_file_name, 'open') else pathlib.Path(definition_file_name)
        with path.open('r') as definition_file:
            definitions = json.load(definition_file)
    except OSError as e:
        logger.error(f'Cannot read packet definition file "{definition_file_name}": {e}')
        return None
    except json.JSONDecodeError as e:
        logger.error(f'Packet definition file "{definition_file_name}" is not valid JSON: {e}')
        return None

    try:
        if not isinstance(definitions, list):
            raise PacketDefinitionError('Top level element must be a list of packet definitions')

        id_to_packet_info = {}
        ultrasound_definitions = 0
        for index, d in enumerate(definitions):
            ids, d = _validate_definition(index, d)

            if d['writer'] == 'ultrasound':
                ultrasound_definitions += 1
                if ultrasound_definitions > 1:
                    raise PacketDefinitionError('Only one packet definition can use writer "ultrasound"')

            for packet_id in ids:
                if packet_id in id_to_packet_info:
                    raise PacketDefinitionError(f'Packet id {packet_id} is defined more than once')
                id_to_packet_info[packet_id] = {key: d[key] for key in d if key != 'id'}
    except PacketDefinitionError as e:
        logger.error(f'Invalid packet definition file "{definition_file_name}": {e}')
        return None

    return id_to_packet_info
