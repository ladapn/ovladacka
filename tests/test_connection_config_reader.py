import json
import os
import tempfile
import unittest

from connection import connection_config_reader


class TestReadConnectionConfiguration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _write(self, content):
        path = os.path.join(self.tmp.name, 'connection.json')
        with open(path, 'w') as f:
            f.write(content)
        return path

    def test_valid_file(self):
        config = {'BTLE': {'name': 'wallckr'}}
        path = self._write(json.dumps(config))
        self.assertEqual(connection_config_reader.read_connection_configuration(path), config)

    def test_missing_file(self):
        with self.assertLogs(connection_config_reader.logger, 'ERROR'):
            path = os.path.join(self.tmp.name, 'missing.json')
            self.assertIsNone(connection_config_reader.read_connection_configuration(path))

    def test_directory(self):
        with self.assertLogs(connection_config_reader.logger, 'ERROR'):
            self.assertIsNone(connection_config_reader.read_connection_configuration(self.tmp.name))

    def test_invalid_json(self):
        path = self._write('{"BTLE": {"name": "wallckr",}}')
        with self.assertLogs(connection_config_reader.logger, 'ERROR'):
            self.assertIsNone(connection_config_reader.read_connection_configuration(path))


if __name__ == '__main__':
    unittest.main()
