import sys
import time
import struct
from ctypes import *
from enum import IntEnum
import PyJ2534

# J2534 constants
PASSTHRU_MSG = None  # Will be defined later

class ProtocolID(IntEnum):
    CAN = 1
    ISO15765 = 2

class CANBaudRate:
    STANDARD = 500000

class RxStatus:
    START_OF_MESSAGE = 0x01

class PassThruMsg(Structure):
    _fields_ = [
        ("ProtocolID", c_ulong),
        ("RxStatus", c_ulong),
        ("TxFlags", c_ulong),
        ("Timestamp", c_ulong),
        ("DataSize", c_ulong),
        ("ExtraDataIndex", c_ulong),
        ("Data", c_ubyte * 4128)
    ]

class J2534:
    def __init__(self):
        self.dll = None
        self.device_id = None
        self.channel_id = None
        
    def load_dll(self, dll_path="j2534.dll"):
        try:
            self.dll = CDLL(dll_path)
            return True
        except:
            print(f"Failed to load J2534 DLL from {dll_path}")
            return False
    
    def PassThruOpen(self, pName, pDeviceID):
        if not self.dll:
            return -1
        return self.dll.PassThruOpen(pName, pDeviceID)
    
    def PassThruConnect(self, deviceID, protocolID, flags, baudRate, pChannelID):
        if not self.dll:
            return -1
        return self.dll.PassThruConnect(deviceID, protocolID, flags, baudRate, pChannelID)
    
    def PassThruDisconnect(self, channelID):
        if not self.dll:
            return -1
        return self.dll.PassThruDisconnect(channelID)
    
    def PassThruClose(self, deviceID):
        if not self.dll:
            return -1
        return self.dll.PassThruClose(deviceID)
    
    def PassThruReadMsgs(self, channelID, pMsg, pNumMsgs, timeout):
        if not self.dll:
            return -1
        return self.dll.PassThruReadMsgs(channelID, pMsg, pNumMsgs, timeout)
    
    def PassThruGetLastError(self, errorStr):
        if not self.dll:
            return -1
        return self.dll.PassThruGetLastError(errorStr)

def usage():
    print(
        "logs (sniffs) CAN data.\n\n"
        "canlogger [logfile] {switches}\n\n"
        "    [outfile]          log file to write\n"
        "    /b [baudrate]      CAN baud rate to use (500000 is the default)\n"
        "    /p {can,iso15765}  protocol to use (can (default) passes all IDs, iso15765 only looks at 0x07E0 and 0x07E8\n"
    )
    sys.exit(0)

def report_j2534_error(j2534):
    err = create_string_buffer(512)
    j2534.PassThruGetLastError(err)
    print(f"J2534 error [{err.value.decode('utf-8', errors='ignore')}].")

def dump_msg(fpo, msg):
    if msg.RxStatus & RxStatus.START_OF_MESSAGE:
        return  # skip
    
    fpo.write(f"[{msg.Timestamp}] ")
    for i in range(msg.DataSize):
        fpo.write(f"{msg.Data[i]:02X} ")
    fpo.write("\n")

def main():
    global j2534, devID, chanID, fpo
    
    # Parse command line arguments
    args = sys.argv[1:]
    
    if not args or args[0] in ['/h', '/?', '-h', '--help']:
        usage()
    
    logfile = args[0]
    baudrate = CANBaudRate.STANDARD
    protocol = ProtocolID.CAN
    
    i = 1
    while i < len(args):
        if args[i] == '/b':
            i += 1
            if i < len(args):
                baudrate = int(args[i])
            else:
                print("Error: /b requires a baudrate value")
                usage()
        elif args[i] == '/p':
            i += 1
            if i < len(args):
                if args[i].lower() == 'can':
                    protocol = ProtocolID.CAN
                elif args[i].lower() == 'iso15765':
                    protocol = ProtocolID.ISO15765
                else:
                    print(f"Error: Unknown protocol {args[i]}")
                    usage()
            else:
                print("Error: /p requires a protocol value")
                usage()
        i += 1
    
    # Initialize J2534
    j2534 = J2534()
    if not j2534.load_dll():
        print("Failed to load J2534 DLL")
        return 1
    
    # Open device
    devID = c_ulong(0)
    result = j2534.PassThruOpen(None, byref(devID))
    if result != 0:
        report_j2534_error(j2534)
        return 1
    
    # Connect to channel
    chanID = c_ulong(0)
    result = j2534.PassThruConnect(devID, protocol, 0, baudrate, byref(chanID))
    if result != 0:
        report_j2534_error(j2534)
        j2534.PassThruClose(devID)
        return 1
    
    # Open log file
    try:
        fpo = open(logfile, 'w')
    except IOError as e:
        print(f"Error opening log file {logfile}: {e}")
        j2534.PassThruDisconnect(chanID)
        j2534.PassThruClose(devID)
        return 1
    
    print(f"Logging CAN data to {logfile}...")
    print(f"Baudrate: {baudrate}, Protocol: {protocol.name}")
    print("Press Ctrl+C to stop...")
    
    try:
        while True:
            msg = PassThruMsg()
            num_msgs = c_ulong(1)
            
            result = j2534.PassThruReadMsgs(chanID, byref(msg), byref(num_msgs), 100)
            
            if result == 0 and num_msgs.value > 0:
                dump_msg(fpo, msg)
                fpo.flush()
            
            time.sleep(0.001)  # Small delay to prevent CPU overload
            
    except KeyboardInterrupt:
        print("\nStopping...")
    finally:
        fpo.close()
        j2534.PassThruDisconnect(chanID)
        j2534.PassThruClose(devID)
        print("Logging stopped.")

if __name__ == "__main__":
    main()