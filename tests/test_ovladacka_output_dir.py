import json
import os
import tempfile
import unittest
from unittest import mock

import ovladacka


class TestOutputDirErrors(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = os.path.join(self.tmp.name, 'connection.json')
        with open(self.config, 'w') as f:
            json.dump({'BTLE': {'name': 'test', 'char_uuid': '0000FFE1-0000-1000-8000-00805F9B34FB'}}, f)

    def _run_main(self, output_dir):
        with mock.patch.object(ovladacka.keyboard_manager, 'KeyboardManager') as key_mgr, \
                self.assertLogs(ovladacka.logger, 'ERROR') as logs:
            status = ovladacka.main(self.config, ovladacka.PACKET_DEF_FILE, output_dir)
        key_mgr.assert_not_called()
        self.assertEqual(status, ovladacka.EXIT_ERROR)
        return logs.output

    def test_output_dir_is_a_file(self):
        not_a_dir = os.path.join(self.tmp.name, 'file')
        open(not_a_dir, 'w').close()
        logs = self._run_main(not_a_dir)
        self.assertIn('Cannot write robot data', logs[0])

    def test_output_files_cannot_be_created(self):
        with mock.patch.object(ovladacka.input_data_writer, 'InputDataWriter', side_effect=PermissionError('denied')):
            logs = self._run_main(os.path.join(self.tmp.name, 'out'))
        self.assertIn('denied', logs[0])

    def test_output_dir_expands_user(self):
        with mock.patch.dict(os.environ, {'HOME': self.tmp.name}), \
                mock.patch.object(ovladacka.input_data_writer, 'prepare_output_folder',
                                  side_effect=OSError('stop')) as prepare:
            self._run_main('~/data')
        self.assertEqual(prepare.call_args.args[1], os.path.join(self.tmp.name, 'data'))


if __name__ == '__main__':
    unittest.main()
