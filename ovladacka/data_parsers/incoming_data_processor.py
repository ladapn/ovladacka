import logging

from ovladacka.data_parsers import packet_parser

logger = logging.getLogger(__name__)


class InputDataProcessor:
    """
    Class to process data coming from robot
    """
    def __init__(self, packet_definition):
        """
        Constructor method
        :param packet_definition: dictionary with packet ID (int) as a key - the value is another dictionary, with
        packet field name in string form as a key and its value. At least 'length' and 'structure' fields
        must be provided, where 'length' represents overall packet length in bytes and 'structure' is a format string
        used by struct package (see https://docs.python.org/3/library/struct.html) to decode packet field from binary
        data
        """
        self.leftovers = None
        self.packet_definition = packet_definition

    def process_incoming_data(self, data):
        """
        Process data coming from robot
        :param bytes data: raw data sent by robot
        :return: list of tuples, where each item in the list corresponds to one parsed packet, first element of the
        tuple is packet ID, the other element is a list of parsed packet fields
        """
        logger.debug('Data received: %r', data)

        processed_data = []

        # get byte, check ID, if known id, get its length
        # knowing length, check CRC -> if ok, packet ok -> extract;
        # if not, go back to ID crawling

        # This is to handle data split into multiple data bursts
        if self.leftovers:
            # put the leftover of previous data burst in front of the current one
            data = self.leftovers + data
            self.leftovers = None

        idx = 0
        while idx < len(data):
            packet_id = data[idx]
            if packet_id in self.packet_definition:
                packet_len = self.packet_definition[packet_id]['length']
                packet = data[idx: idx + packet_len]

                # Is the packet contained in this data, or does it continue in the next burst?
                if idx + packet_len > len(data):
                    self.leftovers = data[idx:]
                    break

                try:
                    packet_data = packet_parser.parse_raw_data(self.packet_definition[packet_id]['structure'],
                                                               packet)
                except packet_parser.ParserBadChecksum:
                    logger.warning(f'Broken checksum found, Packet ID: {packet_id}')
                except packet_parser.ParserException as ex:
                    logger.warning(f'something bad has happened while processing data of packet ID {packet_id}: {ex}')
                else:
                    processed_data.append((packet_id, packet_data))
                    # Valid packet, continue right after it
                    idx = idx + packet_len
                    continue

            # Unknown ID or invalid packet - the byte was not a real packet start,
            # go back to ID crawling from the next byte
            idx = idx + 1

        return processed_data
