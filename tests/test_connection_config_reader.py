import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ovladacka.connection import connection_config_reader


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



class TestFindConnectionConfiguration(unittest.TestCase):
    """connection.json is looked for in the current folder, then in the user config folder"""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name) / 'cwd'
        self.config_home = Path(tmp.name) / 'config'
        self.cwd.mkdir()
        old_cwd = os.getcwd()
        os.chdir(self.cwd)
        self.addCleanup(os.chdir, old_cwd)
        patcher = mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': str(self.config_home)})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.user_config = self.config_home / 'ovladacka' / 'connection.json'

    @staticmethod
    def _write(path, name):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'BTLE': {'name': name}}))

    def test_user_config_file_follows_xdg_config_home(self):
        self.assertEqual(connection_config_reader.user_config_file(), self.user_config)

    def test_user_config_file_defaults_to_dot_config(self):
        with mock.patch.dict(os.environ, {'HOME': str(self.cwd)}):
            del os.environ['XDG_CONFIG_HOME']
            self.assertEqual(connection_config_reader.user_config_file(),
                             self.cwd / '.config' / 'ovladacka' / 'connection.json')

    def test_empty_xdg_config_home_is_ignored(self):
        with mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': '', 'HOME': str(self.cwd)}):
            self.assertEqual(connection_config_reader.user_config_file(),
                             self.cwd / '.config' / 'ovladacka' / 'connection.json')

    def test_relative_xdg_config_home_is_ignored(self):
        with mock.patch.dict(os.environ, {'XDG_CONFIG_HOME': 'relative/dir', 'HOME': str(self.cwd)}):
            self.assertEqual(connection_config_reader.user_config_file(),
                             self.cwd / '.config' / 'ovladacka' / 'connection.json')

    def test_found_file_is_logged_with_absolute_path(self):
        self._write(self.cwd / 'connection.json', 'cwd')
        with self.assertLogs(connection_config_reader.logger, 'INFO') as logs:
            connection_config_reader.read_connection_configuration()
        self.assertIn(f'"{self.cwd / "connection.json"}"', logs.output[0])

    def test_current_folder(self):
        self._write(self.cwd / 'connection.json', 'cwd')
        self.assertEqual(connection_config_reader.read_connection_configuration(), {'BTLE': {'name': 'cwd'}})

    def test_user_config_folder(self):
        self._write(self.user_config, 'user')
        self.assertEqual(connection_config_reader.read_connection_configuration(), {'BTLE': {'name': 'user'}})

    def test_current_folder_comes_first(self):
        self._write(self.cwd / 'connection.json', 'cwd')
        self._write(self.user_config, 'user')
        self.assertEqual(connection_config_reader.read_connection_configuration(), {'BTLE': {'name': 'cwd'}})

    def test_explicit_file_wins(self):
        self._write(self.cwd / 'connection.json', 'cwd')
        explicit = self.cwd / 'my_robot.json'
        self._write(explicit, 'explicit')
        self.assertEqual(connection_config_reader.read_connection_configuration(str(explicit)),
                         {'BTLE': {'name': 'explicit'}})

    def test_not_found_lists_where_it_looked(self):
        with self.assertLogs(connection_config_reader.logger, 'ERROR') as logs:
            self.assertIsNone(connection_config_reader.read_connection_configuration())
        self.assertIn(str(self.cwd / 'connection.json'), logs.output[0])
        self.assertIn(str(self.user_config), logs.output[0])
        self.assertIn('-c', logs.output[0])


if __name__ == '__main__':
    unittest.main()
