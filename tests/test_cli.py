import logging
import os
import unittest
from unittest import mock

from ovladacka import app, cli, keyboard_manager
from ovladacka.connection import btle_connection, connection_config_reader
from ovladacka.data_parsers import incoming_data_processor, packet_definition_reader


class TestParseArgs(unittest.TestCase):
    def test_default_config(self):
        # None: connection.json is looked for in the default places
        self.assertIsNone(cli.parse_args([]).config)

    def test_short_option(self):
        self.assertEqual(cli.parse_args(['-c', 'other.json']).config, 'other.json')

    def test_long_option(self):
        self.assertEqual(cli.parse_args(['--config', 'other.json']).config, 'other.json')

    def test_default_packet_definition_is_in_the_package(self):
        args = cli.parse_args([])
        package_dir = os.path.dirname(os.path.abspath(cli.__file__))
        self.assertEqual(args.packet_definition, cli.PACKET_DEF_FILE)
        self.assertEqual(os.path.dirname(os.path.abspath(str(args.packet_definition))), package_dir)
        self.assertTrue(args.packet_definition.is_file())

    def test_output_dir(self):
        self.assertEqual(cli.parse_args([]).output_dir, 'robot_outputs')
        self.assertEqual(cli.parse_args(['-o', 'out']).output_dir, 'out')
        self.assertEqual(cli.parse_args(['--output-dir', 'out']).output_dir, 'out')

    def test_packet_definition_option(self):
        self.assertEqual(cli.parse_args(['-p', 'p.json']).packet_definition, 'p.json')
        self.assertEqual(cli.parse_args(['--packet-definition', 'p.json']).packet_definition, 'p.json')

    def test_simulate_option(self):
        self.assertFalse(cli.parse_args([]).simulate)
        self.assertTrue(cli.parse_args(['-s']).simulate)
        self.assertTrue(cli.parse_args(['--simulate']).simulate)

    def test_verbose_option(self):
        self.assertFalse(cli.parse_args([]).verbose)
        self.assertTrue(cli.parse_args(['-v']).verbose)
        self.assertTrue(cli.parse_args(['--verbose']).verbose)


class TestConfigureLogging(unittest.TestCase):
    def setUp(self):
        names = cli.APP_LOGGERS + ('bleak',)
        levels = {name: logging.getLogger(name).level for name in names}
        self.addCleanup(lambda: [logging.getLogger(name).setLevel(level) for name, level in levels.items()])
        for name in names:
            logging.getLogger(name).setLevel(logging.NOTSET)
        patcher = mock.patch('logging.basicConfig')
        self.basic_config = patcher.start()
        self.addCleanup(patcher.stop)

    def test_default_is_info(self):
        cli.configure_logging()
        self.basic_config.assert_called_once_with(level=logging.INFO)
        for name in cli.APP_LOGGERS:
            self.assertEqual(logging.getLogger(name).level, logging.NOTSET)

    def test_verbose_enables_debug_only_for_own_loggers(self):
        cli.configure_logging(verbose=True)
        self.basic_config.assert_called_once_with(level=logging.INFO)
        for module in (app, keyboard_manager, btle_connection, connection_config_reader, incoming_data_processor,
                       packet_definition_reader):
            self.assertTrue(module.logger.isEnabledFor(logging.DEBUG), module.__name__)
        self.assertTrue(logging.getLogger('__main__').isEnabledFor(logging.DEBUG))
        self.assertEqual(logging.getLogger('bleak').level, logging.NOTSET)
        self.assertFalse(logging.getLogger('bleak').isEnabledFor(logging.DEBUG))


if __name__ == '__main__':
    unittest.main()
