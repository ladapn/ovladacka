import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from ovladacka import cli
from ovladacka.data_parsers import packet_definition_reader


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
        packet_info = packet_definition_reader.read_packet_definition(cli.PACKET_DEF_FILE)
        self.assertEqual(sorted(packet_info), [80, 100, 101, 102, 103])

    def test_traversable_that_is_not_a_path(self):
        """A Traversable that built-in open() does not accept, as importlib.resources gives for a zip import"""
        zip_name = os.path.join(self.tmp.name, 'defs.zip')
        with zipfile.ZipFile(zip_name, 'w') as zip_file:
            zip_file.writestr('packet_definition.json', json.dumps([self._generic()]))
        with zipfile.ZipFile(zip_name) as zip_file:
            traversable = zipfile.Path(zip_file, 'packet_definition.json')
            self.assertNotIsInstance(traversable, os.PathLike)
            self.assertEqual(sorted(packet_definition_reader.read_packet_definition(traversable)), [80])

    def test_missing_traversable(self):
        zip_name = os.path.join(self.tmp.name, 'defs.zip')
        with zipfile.ZipFile(zip_name, 'w') as zip_file:
            zip_file.writestr('other.json', '[]')
        with zipfile.ZipFile(zip_name) as zip_file, \
                self.assertLogs(packet_definition_reader.logger, 'ERROR'):
            missing = zipfile.Path(zip_file, 'packet_definition.json')
            self.assertIsNone(packet_definition_reader.read_packet_definition(missing))

    def test_default_definition_from_zipped_package(self):
        """The default packet definition is loaded when the ovladacka package is imported from a zip"""
        package_dir = Path(cli.__file__).resolve().parent
        zip_name = os.path.join(self.tmp.name, 'ovladacka.zip')
        with zipfile.ZipFile(zip_name, 'w') as zip_file:
            for path in package_dir.rglob('*'):
                if path.suffix in ('.py', '.json'):
                    zip_file.write(path, path.relative_to(package_dir.parent).as_posix())
        code = ('import sys; sys.path.insert(0, sys.argv[1]); '
                'from ovladacka import cli; '
                'from ovladacka.data_parsers import packet_definition_reader; '
                'assert cli.__file__.startswith(sys.argv[1]), cli.__file__; '
                'print(sorted(packet_definition_reader.read_packet_definition(cli.PACKET_DEF_FILE)))')
        # -I: only the zip and site-packages are importable, not the repository folder
        result = subprocess.run([sys.executable, '-I', '-c', code, zip_name], cwd=self.tmp.name,
                                capture_output=True, text=True, check=False, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), '[80, 100, 101, 102, 103]')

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

    def test_id_out_of_range(self):
        self._assert_invalid([self._generic(id=[256])], 'range 0-255')
        self._assert_invalid([self._generic(id=-1)], 'range 0-255')

    def test_id_range_boundaries(self):
        path = self._write(json.dumps([self._generic(id=[0, 255])]))
        self.assertEqual(sorted(packet_definition_reader.read_packet_definition(path)), [0, 255])

    def test_ultrasound_without_header_uses_legacy_columns(self):
        definition = self._ultrasound(id=[100, 101, 102, 103])
        del definition['header']
        path = self._write(json.dumps([definition]))
        with self.assertLogs(packet_definition_reader.logger, 'WARNING') as logs:
            packet_info = packet_definition_reader.read_packet_definition(path)
        self.assertIn('no "header"', logs.output[0])
        self.assertEqual(sorted(packet_info), [100, 101, 102, 103])
        for packet_id in packet_info:
            self.assertEqual(packet_info[packet_id]['header'],
                             ['front', 'right_front', 'right_center', 'right_back'])

    def test_ultrasound_without_header_wrong_id_count(self):
        definition = self._ultrasound(id=[100, 101, 102])
        del definition['header']
        self._assert_invalid([definition], 'missing required key(s): header')

    def test_generic_without_header(self):
        definition = self._generic(id=[1, 2, 3, 4])
        del definition['header']
        self._assert_invalid([definition], 'missing required key(s): header')

    def test_ultrasound_single_id(self):
        self._assert_invalid([self._ultrasound(id=[100], header=['front'])], 'at least 2 packet ids')

    def test_ultrasound_too_few_fields(self):
        self._assert_invalid([self._ultrasound(structure='<BB', length=2)], 'at least 3 fields')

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
