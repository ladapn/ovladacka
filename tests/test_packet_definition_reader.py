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

    def test_valid_file(self):
        path = self._write('[{"id": [1, 2], "name": "a"}]')
        self.assertEqual(packet_definition_reader.read_packet_definition(path),
                         {1: {'name': 'a'}, 2: {'name': 'a'}})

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
