import pathlib

from ovladacka.data_writers import packet_writer


def prepare_output_folder(data_folder_name, master_folder_name='robot_outputs'):
    """
    Create output folder structure. If the folders do not exist yet, create them
    :param data_folder_name: name of a folder to hold files with robot data for each run of ovladacka; must be a
    relative path so that it stays inside master_folder_name
    :param master_folder_name: name of folder to hold all data folders from all runs of ovladacka, defaults to
    "robot_outputs"; an empty name means the current folder
    :return: pathlib.Path of the data folder - i.e. "master_folder_name/data_folder_name"
    :raises ValueError: if data_folder_name is an absolute path
    """
    if pathlib.PurePath(data_folder_name).is_absolute():
        raise ValueError(f'Data folder name must be relative, got "{data_folder_name}"')

    path = pathlib.Path(master_folder_name) / data_folder_name
    path.mkdir(parents=True, exist_ok=True)

    return path


class InputDataWriter:
    """
    Class to write input (i.e. data coming from robot) data into files
    """
    def __init__(self, packet_info, path, filename_prefix):
        """
        Constructor method
        :param packet_info: dictionary of dictionaries, where first key is packet id, second is packet information type.
        At least "writer", "name" and "header" second keys must be present. See doc/packet_definition.md for more
        information on these fields
        :param path: folder to hold all output files (str or pathlib.Path)
        :param str filename_prefix: common prefix for names of all output files
        """
        self.id_to_writer = {}

        # All ultrasound packets go to one writer; its columns follow the order of packet ids in the definition
        usnd_packet_ids = [packet_id for packet_id in packet_info if packet_info[packet_id]['writer'] == 'ultrasound']
        usnd_writer = None

        path = pathlib.Path(path)

        for packet_id in packet_info:
            file_path = str(path / (filename_prefix + '_' + packet_info[packet_id]['name']))
            writer = packet_info[packet_id]['writer']
            if writer == 'generic':
                self.id_to_writer[packet_id] = packet_writer.StatusPacketWriter(file_path,
                                                                                packet_info[packet_id]['header'])
            elif writer == 'ultrasound':
                if not usnd_writer:
                    usnd_writer = packet_writer.USNDPacketWriter(file_path, usnd_packet_ids,
                                                                 packet_info[packet_id]['header'])

                self.id_to_writer[packet_id] = usnd_writer
            else:
                self.close()
                raise ValueError(f'Unknown writer "{writer}" for packet id {packet_id}')

    def write(self, packets):
        """
        Write parsed packet data using dedicated writer (determined by packet id)
        :param packets: list of tuples, where first tuple element is packet id and the other one is a list of packet
        field values
        """
        for packet_id, packet_data in packets:
            self.id_to_writer[packet_id].write_packet(packet_id, packet_data)

    def flush_stale(self):
        """
        Let all writers write data that have been waiting too long (see PacketWriter.flush_stale)
        """
        for packet_id in self.id_to_writer:
            self.id_to_writer[packet_id].flush_stale()

    def close(self):
        """
        Close all writers
        """
        for packet_id in self.id_to_writer:
            self.id_to_writer[packet_id].close()

    def __enter__(self):
        """
        When entering context manager no additional operation is performed
        """
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """
        When exiting context manager close all writers
        """
        self.close()
