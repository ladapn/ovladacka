import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

import pytest

import ovladacka
from connection.robot_connection import ConnectionLostError

REPO_DIR = Path(ovladacka.__file__).resolve().parent


class TestMainExitStatus(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out_dir = os.path.join(self.tmp.name, 'out')
        self.config = self._write_config({'BTLE': {'name': 'test',
                                                   'char_uuid': '0000FFE1-0000-1000-8000-00805F9B34FB'}})
        patcher = mock.patch.object(ovladacka.keyboard_manager, 'KeyboardManager')
        self.key_mgr = patcher.start().return_value
        self.addCleanup(patcher.stop)
        # Escape is pressed right away
        self.key_mgr.get_key_nowait.side_effect = ovladacka.keyboard_manager.TerminationRequested

    def _write_config(self, config):
        path = os.path.join(self.tmp.name, 'connection.json')
        with open(path, 'w') as f:
            json.dump(config, f)
        return path

    def _main(self, config=None, packet_def_file=ovladacka.PACKET_DEF_FILE, simulate=False):
        return ovladacka.main(config or self.config, packet_def_file, self.out_dir, simulate)

    def test_normal_quit_in_simulation_mode(self):
        with self.assertLogs(ovladacka.logger, 'INFO') as logs:
            status = self._main(simulate=True)
        self.assertEqual(status, ovladacka.EXIT_OK)
        self.assertEqual(status, 0)
        self.assertIn('Good Bye', logs.output[-1])

    def test_normal_quit_with_robot(self):
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        conn.wait_for_notifications.return_value = False
        with mock.patch.object(ovladacka.btle_connection, 'BTLEConnection', return_value=conn):
            self.assertEqual(self._main(), ovladacka.EXIT_OK)

    def test_missing_connection_configuration(self):
        with self.assertLogs(ovladacka.logger, 'ERROR'):
            status = self._main(config=os.path.join(self.tmp.name, 'missing.json'))
        self.assertEqual(status, ovladacka.EXIT_ERROR)

    def test_incomplete_connection_configuration(self):
        config = self._write_config({'BTLE': {'name': 'test'}})
        with self.assertLogs(ovladacka.logger, 'ERROR'):
            self.assertEqual(self._main(config=config), ovladacka.EXIT_ERROR)

    def test_packet_definition_cannot_be_loaded(self):
        with self.assertLogs(ovladacka.logger, 'ERROR') as logs:
            status = self._main(packet_def_file=os.path.join(self.tmp.name, 'missing.json'), simulate=True)
        self.assertEqual(status, ovladacka.EXIT_ERROR)
        self.assertIn('Cannot load packet definition', logs.output[-1])

    def test_output_cannot_be_written(self):
        with mock.patch.object(ovladacka.input_data_writer, 'prepare_output_folder', side_effect=OSError('denied')), \
                self.assertLogs(ovladacka.logger, 'ERROR') as logs:
            status = self._main(simulate=True)
        self.assertEqual(status, ovladacka.EXIT_ERROR)
        self.assertIn('Cannot write robot data', logs.output[0])

    def test_robot_cannot_be_connected(self):
        with mock.patch.object(ovladacka.simulated_connection.SimConnection, 'connect', return_value=False), \
                self.assertLogs(ovladacka.logger, 'ERROR') as logs:
            status = self._main(simulate=True)
        self.assertEqual(status, ovladacka.EXIT_ERROR)
        self.assertIn('Connection error: Failed to connect to robot', logs.output[0])

    def test_connection_lost(self):
        self.key_mgr.get_key_nowait.side_effect = None
        self.key_mgr.get_key_nowait.return_value = None
        with mock.patch.object(ovladacka.simulated_connection.SimConnection, 'wait_for_notifications',
                               side_effect=ConnectionLostError('Robot disconnected')), \
                self.assertLogs(ovladacka.logger, 'ERROR') as logs:
            status = self._main(simulate=True)
        self.assertEqual(status, ovladacka.EXIT_CONNECTION_LOST)
        self.assertIn('Lost connection to robot', logs.output[0])

    def test_statuses_are_distinct(self):
        statuses = {ovladacka.EXIT_OK, ovladacka.EXIT_ERROR, ovladacka.EXIT_CONNECTION_LOST}
        self.assertEqual(len(statuses), 3)
        self.assertEqual(ovladacka.EXIT_OK, 0)
        # 2 is used by argparse for invalid command line options
        self.assertNotIn(2, statuses)


@pytest.mark.parametrize('status', [ovladacka.EXIT_OK, ovladacka.EXIT_ERROR, ovladacka.EXIT_CONNECTION_LOST])
def test_run_returns_main_status(status):
    with mock.patch('ovladacka.main', return_value=status):
        assert ovladacka.run([]) == status


def test_console_script_calls_run():
    """The ovladacka console script wrapper calls sys.exit(run()), so it exits with the status run() returns"""
    with open(REPO_DIR / 'pyproject.toml', 'rb') as f:
        assert tomllib.load(f)['project']['scripts']['ovladacka'] == 'ovladacka:run'


def test_invalid_option_exits_with_2():
    with pytest.raises(SystemExit) as exc_info:
        ovladacka.run(['--no-such-option'])
    assert exc_info.value.code == 2


def test_script_exits_with_status(tmp_path):
    """Running ovladacka.py as a script passes the status on to the shell"""
    env = dict(os.environ, QT_QPA_PLATFORM='offscreen')
    result = subprocess.run([sys.executable, ovladacka.__file__, '--simulate', '-o', str(tmp_path),
                             '-p', str(tmp_path / 'missing.json')],
                            env=env, capture_output=True, text=True, check=False, timeout=60)
    assert result.returncode == ovladacka.EXIT_ERROR
    assert 'Cannot load packet definition' in result.stderr
