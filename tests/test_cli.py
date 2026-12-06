import logging
import os
import unittest
from unittest import mock
import cli


class TestParseArgs(unittest.TestCase):
    def test_default_config(self):
        self.assertEqual(cli.parse_args([]).config, cli.CONFIG_FILE)

    def test_short_option(self):
        self.assertEqual(cli.parse_args(['-c', 'other.json']).config, 'other.json')

    def test_long_option(self):
        self.assertEqual(cli.parse_args(['--config', 'other.json']).config, 'other.json')

    def test_defaults_are_next_to_the_program(self):
        args = cli.parse_args([])
        repo_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.assertEqual(args.config, os.path.join(repo_dir, 'connection.json'))
        self.assertEqual(args.packet_definition, os.path.join(repo_dir, 'packet_definition.json'))
        self.assertTrue(os.path.isfile(args.packet_definition))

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
        for name in ('__main__', 'keyboard_manager', 'connection.btle_connection',
                     'data_parsers.incoming_data_processor', 'data_writers.input_data_writer'):
            self.assertTrue(logging.getLogger(name).isEnabledFor(logging.DEBUG), name)
        self.assertEqual(logging.getLogger('bleak').level, logging.NOTSET)


if __name__ == '__main__':
    unittest.main()
