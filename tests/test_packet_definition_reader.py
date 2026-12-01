import json
import os
import tempfile
import unittest
from data_parsers import packet_definition_reader


class TestReadPacketDefinition(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _write(self, content):
        path = os.path.join(self.tmp.name, 'packet_definition.json')
        with open(path, 'w') as f:
            f.write(content)
        return path

    @staticmethod
    def _generic(**overrides):
        definition = {'id': [80], 'name': 'status', 'structure': '<BIB', 'length': 6,
                      'header': ['id', 'tick_ms', 'crc'], 'writer': 'generic'}
        definition.update(overrides)
        return definition

    @staticmethod
    def _ultrasound(**overrides):
        definition = {'id': [100, 101], 'name': 'ultrasound', 'structure': '<BIIB', 'length': 10,
                      'header': ['front', 'right'], 'writer': 'ultrasound'}
        definition.update(overrides)
        return definition

    def _assert_invalid(self, definitions, message):
        path = self._write(json.dumps(definitions))
        with self.assertLogs(packet_definition_reader.logger, 'ERROR') as logs:
            self.assertIsNone(packet_definition_reader.read_packet_definition(path))
        self.assertIn(message, logs.output[0])

    def test_valid_file(self):
        path = self._write(json.dumps([self._ultrasound(), self._generic(id=7)]))
        usnd_info = {'name': 'ultrasound', 'structure': '<BIIB', 'length': 10, 'header': ['front', 'right'],
                     'writer': 'ultrasound'}
        status_info = {'name': 'status', 'structure': '<BIB', 'length': 6, 'header': ['id', 'tick_ms', 'crc'],
                       'writer': 'generic'}
        self.assertEqual(packet_definition_reader.read_packet_definition(path),
                         {100: usnd_info, 101: usnd_info, 7: status_info})

    def test_shipped_definition_is_valid(self):
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'packet_definition.json')
        packet_info = packet_definition_reader.read_packet_definition(path)
        self.assertEqual(sorted(packet_info), [80, 100, 101, 102, 103])

    def test_top_level_not_list(self):
        self._assert_invalid(self._generic(), 'must be a list')

    def test_definition_not_object(self):
        self._assert_invalid([1], 'not a JSON object')

    def test_missing_keys(self):
        definition = self._generic()
        del definition['header']
        del definition['length']
        self._assert_invalid([definition], 'missing required key(s): length, header')

    def test_bad_id(self):
        self._assert_invalid([self._generic(id=[])], '"id" must be')
        self._assert_invalid([self._generic(id='80')], '"id" must be')

    def test_unknown_writer(self):
        self._assert_invalid([self._generic(writer='fancy')], 'unknown writer "fancy"')

    def test_invalid_structure(self):
        self._assert_invalid([self._generic(structure='<Q?Z')], 'invalid structure')

    def test_length_mismatch(self):
        self._assert_invalid([self._generic(length=7)], 'is 6 bytes long, but length is 7')

    def test_header_not_list_of_strings(self):
        self._assert_invalid([self._generic(header='id')], '"header" must be a list of strings')

    def test_generic_header_field_count_mismatch(self):
        self._assert_invalid([self._generic(header=['id', 'crc'])], 'header has 2 columns, but structure')

    def test_ultrasound_header_id_count_mismatch(self):
        self._assert_invalid([self._ultrasound(header=['front'])], 'header has 1 columns, but there are 2')

    def test_duplicate_id(self):
        self._assert_invalid([self._generic(), self._generic(name='other')], 'Packet id 80 is defined more than once')

    def test_two_ultrasound_definitions(self):
        self._assert_invalid([self._ultrasound(), self._ultrasound(id=[110, 111])], 'Only one packet definition')

    def test_missing_file(self):
        with self.assertLogs(packet_definition_reader.logger, 'ERROR'):
            path = os.path.join(self.tmp.name, 'missing.json')
            self.assertIsNone(packet_definition_reader.read_packet_definition(path))

    def test_directory(self):
        with self.assertLogs(packet_definition_reader.logger, 'ERROR'):
            self.assertIsNone(packet_definition_reader.read_packet_definition(self.tmp.name))

    def test_invalid_json(self):
        path = self._write('[{"id": 1,}]')
        with self.assertLogs(packet_definition_reader.logger, 'ERROR'):
            self.assertIsNone(packet_definition_reader.read_packet_definition(path))


if __name__ == '__main__':
    unittest.main()
