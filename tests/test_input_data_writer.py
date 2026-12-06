import os
import tempfile
import unittest
from unittest import mock
from data_writers import input_data_writer
import pathlib


class InputDataWriterTestCase(unittest.TestCase):
    def test_write_status(self):
        packet_definition = {80: {"structure": "<BIIHHHB",
                                  "length": 16,
                                  "header": ['id', 'tick_ms', 'commit_id', 'battery_v_adc', 'total_i_adc',
                                             'motor_i_adc', 'crc'],
                                  "writer": "generic",
                                  "name": "status"}
                             }
        in_writer = input_data_writer.InputDataWriter(packet_definition, 'tests/', 'test_status_file')
        in_writer.write([(80, [80, 433439, 178771540, 117, 0, 0, 142])])
        in_writer.close()

        test_file_name = 'tests/test_status_file' + '_' + packet_definition[80]['name'] + '.csv'
        with open(test_file_name, 'r') as test_file:
            actual = test_file.readlines()

        pathlib.Path(test_file_name).unlink()

        expected = ['id,tick_ms,commit_id,battery_v_adc,total_i_adc,motor_i_adc,crc\n',
                    '80,433439,178771540,117,0,0,142\n']

        self.assertEqual(actual, expected)

    def test_write_ultrasound(self):
        packet_definition = {100: {"structure": "<BIIB",
                                   "length": 10,
                                   "header": ['front', 'right_front', 'right_center', 'right_back'],
                                   "writer": "ultrasound",
                                   "name": "ultrasound"},
                             101: {"structure": "<BIIB",
                                   "length": 10,
                                   "header": ['front', 'right_front', 'right_center', 'right_back'],
                                   "writer": "ultrasound",
                                   "name": "ultrasound"},
                             102: {"structure": "<BIIB",
                                   "length": 10,
                                   "header": ['front', 'right_front', 'right_center', 'right_back'],
                                   "writer": "ultrasound",
                                   "name": "ultrasound"},
                             103: {"structure": "<BIIB",
                                   "length": 10,
                                   "header": ['front', 'right_front', 'right_center', 'right_back'],
                                   "writer": "ultrasound",
                                   "name": "ultrasound"},
                             }

        in_writer = input_data_writer.InputDataWriter(packet_definition, 'tests/', 'test_file')
        in_writer.write([(100, [100, 35267, 117, 91]),
                         (101, [101, 35267, 118, 91]),
                         (102, [102, 35267, 119, 91]),
                         (103, [103, 35267, 120, 91])]
                        )
        in_writer.close()

        test_file_name = 'tests/test_file_' + packet_definition[100]['name'] + '.csv'
        with open(test_file_name, 'r') as test_file:
            actual = test_file.readlines()

        pathlib.Path(test_file_name).unlink()

        expected = ['tick_ms,front,right_front,right_center,right_back,right_min\n', '35267,117,118,119,120,118\n']

        self.assertEqual(actual, expected)

    def test_write_ultrasound_ids_and_columns_from_definition(self):
        info = {"structure": "<BIIB", "length": 10, "header": ['ahead', 'left', 'right'], "writer": "ultrasound",
                "name": "sonar"}
        packet_definition = {20: info, 22: info, 21: info}

        with tempfile.TemporaryDirectory() as tmp:
            with input_data_writer.InputDataWriter(packet_definition, tmp, 'run') as in_writer:
                in_writer.write([(20, [20, 500, 30, 0]),
                                 (21, [21, 500, 10, 0]),
                                 (22, [22, 500, 20, 0])])

            with open(os.path.join(tmp, 'run_sonar.csv'), 'r') as test_file:
                actual = test_file.readlines()

        # columns follow the order of ids in the definition (20, 22, 21), right_min is min of all but the first
        self.assertEqual(actual, ['tick_ms,ahead,left,right,right_min\n', '500,30,20,10,10\n'])

    def test_unknown_writer(self):
        packet_definition = {5: {"header": ['a'], "writer": "fancy", "name": "x"}}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                input_data_writer.InputDataWriter(packet_definition, tmp, 'run')

    def test_flush_stale_writes_old_ultrasound_rows(self):
        packet_definition = {packet_id: {"structure": "<BIIB", "length": 10, "writer": "ultrasound",
                                         "header": ['front', 'right_front', 'right_center', 'right_back'],
                                         "name": "ultrasound"} for packet_id in [100, 101, 102, 103]}
        packet_definition[80] = {"structure": "<BII", "length": 9, "writer": "generic", "name": "status",
                                 "header": ["id", "tick_ms", "commit_id"]}

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch('data_writers.packet_writer.time.monotonic', return_value=10.0) as monotonic:
            with input_data_writer.InputDataWriter(packet_definition, tmp, 'test_file') as in_writer:
                in_writer.write([(100, [100, 35267, 117, 91])])
                usnd_file_name = os.path.join(tmp, 'test_file_ultrasound.csv')

                monotonic.return_value = 20.0
                in_writer.flush_stale()
                with open(usnd_file_name, 'r') as test_file:
                    actual = test_file.readlines()

        expected = ['tick_ms,front,right_front,right_center,right_back,right_min\n', '35267,117,,,,\n']
        self.assertEqual(actual, expected)


class TestPrepareOutputFolder(unittest.TestCase):
    def test_creates_nested_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = input_data_writer.prepare_output_folder('run1', os.path.join(tmp, 'out'))
            self.assertEqual(path, pathlib.Path(tmp, 'out', 'run1'))
            self.assertTrue(path.is_dir())

    def test_trailing_separator_does_not_double(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = input_data_writer.prepare_output_folder('run1', os.path.join(tmp, 'out') + '/')
            self.assertEqual(path, pathlib.Path(tmp, 'out', 'run1'))
            self.assertTrue(path.is_dir())

    def test_absolute_data_folder_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                input_data_writer.prepare_output_folder(os.path.join(tmp, 'run1'), os.path.join(tmp, 'out'))
            self.assertFalse(os.path.exists(os.path.join(tmp, 'out')))

    def test_empty_master_folder_means_current_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            self.addCleanup(os.chdir, cwd)
            path = input_data_writer.prepare_output_folder('run1', '')
            self.assertEqual(path, pathlib.Path('run1'))
            self.assertTrue(pathlib.Path(tmp, 'run1').is_dir())


if __name__ == '__main__':
    unittest.main()
