import csv
import pandas as pd
from abc import ABC, abstractmethod


class PacketWriter(ABC):
    """
    Interface defining packet writers
    """
    @abstractmethod
    def write_packet(self, packet_id, packet_data):
        """
        Store packet data somewhere (file, database...)
        :param packet_id: packet id
        :param packet_data: list of values of packet fields
        """
        pass

    @abstractmethod
    def close(self):
        """
        Perform operation needed before writer lifetime ends - usually close a file 
        """
        pass


class USNDPacketWriter(PacketWriter):
    """
    Writer for ultrasound measurement packets
    """
    def __init__(self, path, usnd_packet_ids, column_names):
        """
        Constructor method
        :param path: path including name of the output file without extension
        :param usnd_packet_ids: list of all packet ids that can contain ultrasound measurement data
        :param list[str] column_names: names of output columns, one per packet id in usnd_packet_ids (same order). The
        first column is the front sensor, the others are side sensors used to compute the "right_min" column
        """
        if len(column_names) != len(usnd_packet_ids):
            raise ValueError(f'Expected {len(usnd_packet_ids)} column names, got {len(column_names)}')

        self.data_frame_dict = {}
        self.usnd_packet_ids = usnd_packet_ids
        self.column_names = list(column_names)
        self.closed = False
        self.path = path

    def write_packet(self, packet_id, packet_data):
        """
        Add measurement to measurement database
        :param packet_id: packet id
        :param packet_data: list of values of packet fields
        """
        # TODO: work directly with DataFrame
        timestamp = packet_data[1]
        measurement = packet_data[2]
        if timestamp in self.data_frame_dict:
            self.data_frame_dict[timestamp][packet_id] = measurement
        else:
            self.data_frame_dict[timestamp] = dict.fromkeys(self.usnd_packet_ids, None)
            self.data_frame_dict[timestamp][packet_id] = measurement

    def close(self):
        """
        Dump measurement database to csv file
        """
        if not self.closed:
            if self.data_frame_dict:
                data_frame = pd.DataFrame(self.data_frame_dict)
                data_frame = data_frame.transpose()
                data_frame.index.name = 'tick_ms'
                # Add a column containing minimum of the other columns
                data_frame.columns = self.column_names
                data_frame['right_min'] = data_frame[self.column_names[1:]].min(axis=1)
            else:
                data_frame = pd.DataFrame(columns=self.column_names)
                data_frame.index.name = 'tick_ms'
                data_frame['right_min'] = pd.Series(dtype=float)

            data_frame.to_csv(self.path + '.csv')
            self.closed = True


class StatusPacketWriter(PacketWriter):
    def __init__(self, path, header):
        """
        Constructor method
        :param str path: path including name of the output file without extension
        :param list[str] header: list of strings corresponding to names of columns in csv header
        """
        self.status_file = open(path + '.csv', 'w', newline='')
        self.status_csv = csv.writer(self.status_file)
        self.status_csv.writerow(header)

    def write_packet(self, packet_id, packet_data):
        """
        Write packet data to csv file
        :param int packet_id: packed id, currently not used
        :param packet_data: list of values of packet fields
        :return:
        """
        self.status_csv.writerow(packet_data)

    def close(self):
        """
        Close the output csv file
        """
        self.status_file.close()

