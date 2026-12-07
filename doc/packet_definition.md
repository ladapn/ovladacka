# packet_definition.json structure
This file defines information needed to parse, process and write to a file data packets received from the robot. The 
default one is [ovladacka/packet_definition.json](../ovladacka/packet_definition.json), which is installed with 
ovladacka as package data; another file can be used with `-p FILE`/`--packet-definition FILE`. Let's explain its 
content based on a simple example. 
```
[
  {
    "id" : [100, 101, 102, 103],
    "name" : "ultrasound",
    "structure" : "<BIIB",
    "length" : 10,
    "header" : ["front", "right_front", "right_center", "right_back"],
    "writer" : "ultrasound"
  },
  {
    "id" : [80],
    "name" : "status",
    "structure" : "<BIIHHHB",
    "length" : 16,
    "header" : ["id", "tick_ms", "commit_id", "battery_v_adc", "total_i_adc", "motor_i_adc", "crc"],
    "writer" : "generic"
  }
]
```
## id
List of packet ids sharing below defined information (a single integer is accepted too). Each id must be in range 0-255,
as the packet id is a single byte.
## name
Name of the packet or group of packets. It is used as a suffix for the name of the file to hold packet data. 
## structure
Recipe how to parse the actual packet. Syntax of Python's struct module is used - see [https://docs.python.org/3/library/struct.html#format-strings](https://docs.python.org/3/library/struct.html#format-strings)

## length
Length of the packet data - total number of bytes a packet consists of.   

## header
Names of columns of the output csv file to hold parsed packet data.
- "generic" writer: mandatory, one name per field of "structure".
- "ultrasound" writer: one name per packet id, in the same order as "id" - the measurement from the n-th id goes to the
n-th column. The first id/column is the front sensor, the remaining ones are side sensors. If omitted and there are
exactly 4 ids, it defaults to `["front", "right_front", "right_center", "right_back"]` (a warning is logged); otherwise
it is mandatory.

## writer
Class to process and write raw packet data. Currently, the following classes are defined:
1. "ultrasound"
   - Aggregates all measurement from ultrasound distance sensor packets (ids listed in "id") together, computes minimum
of value of side pointing sensors (all columns except the first one) into column "right_min" and puts all these data
into one output file. Only one packet definition can use this writer.
2. "generic"
   - Breaks packet down according to "structure" field and puts resulting values to separate columns of a csv file. No
further processing is performed. 

# Validation
The file is checked when ovladacka starts. It fails to start with an error message describing the problem if:
- the top level element is not a list, or any of its elements is not an object,
- any of "id", "name", "structure", "length", "writer" or "header" is missing (for the "ultrasound" writer with 4 ids,
"header" has a default, see above),
- "id" is not an integer or a non-empty list of integers, or any id is outside range 0-255,
- "writer" is not one of the writers listed above,
- "structure" is not a valid struct format string, or its size (`struct.calcsize`) differs from "length",
- "header" is not a list of strings,
- the number of "header" columns doesn't match the number of fields ("generic") or of ids ("ultrasound"),
- an "ultrasound" definition has fewer than 2 ids, or its "structure" has fewer than 3 fields (id, tick_ms, measurement),
- more than one definition uses the "ultrasound" writer,
- a packet id is defined more than once.

# Adding new packet
As long as breaking packet down into individual fields and putting the result into a csv file is sufficient, use packet 
id 80 from the example above as a template. In such a case no changes to source code are needed. 

In case more advance processing is needed, new writer class has to be implemented in data_writers.packet_writer. 


