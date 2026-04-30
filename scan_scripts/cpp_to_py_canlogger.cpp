#include <iostream>
#include <tchar.h>
#include <windows.h>
#include <conio.h>
#include <time.h>

#include "..\common\J2534.h"

void usage()
{
	printf(
		"logs (sniffs) CAN data.\n\n"
		"canlogger [logfile] {switches}\n\n"
		"    [outfile]          log file to write\n"
		"    /b [baudrate]		CAN baud rate to use (500000 is the default)\n"
		"    /p {can,iso15765}  protocol to use (can (default) passes all IDs, iso15765 only looks at 0x07E0 and 0x07E8\n"
		);
	exit(0);
}

J2534 j2534;
unsigned long devID;
unsigned long chanID;
FILE *fpo;

void reportJ2534Error()
{
	char err[512];
	j2534.PassThruGetLastError(err);
	printf("J2534 error [%s].",err);
}

void dump_msg(PASSTHRU_MSG* msg)
{
	if (msg->RxStatus & START_OF_MESSAGE)
		return; // skip

	fprintf(fpo,"[%u] ",msg->Timestamp);
	for (unsigned int i = 0; i < msg->DataSize; i++)
		fprintf(fpo,"%02X ",msg->Data[i]);
	fprintf(fpo,"\n");
}

int _tmain(int argc, _TCHAR* argv[])
{
	char* outfile = NULL;
	unsigned int protocol = CAN;
	unsigned int baudrate = 500000;

	for (int argi = 1; argi < argc; argi++)
	{
		if (argv[argi][0] == '/' || argv[argi][0] == '-')
		{
			// looks like a switch
			char *sw = &argv[argi][1];
			if (strcmp(sw,"p") == 0)
			{
				argi++;
				if (argi >= argc)
					usage();

				if (strcmp(argv[argi],"can") == 0)
					protocol = CAN;
				else if (strcmp(argv[argi],"iso15765") == 0)
					protocol = ISO15765;
				else
					usage();
			}
			else if (strcmp(sw,"b") == 0)
			{
				argi++;
				if (argi >= argc)
					usage();

				if (sscanf(argv[argi],"%d",&baudrate) != 1)
					usage();
			}
			else
				usage();
		}
		else
		{
			if (!outfile)
				outfile = argv[argi];
			else
				usage();
		}
	}
	if (!outfile)
		usage();

	if (NULL == (fpo = fopen(outfile,"wb")))
	{
		printf("can't open output file.\n");
		return 0;
	}

	if (!j2534.init())
	{
		printf("can't connect to J2534 DLL.\n");
		return 0;
	}

	if (j2534.PassThruOpen(NULL,&devID))
	{
		reportJ2534Error();
		return 0;
	}

	// use SNIFF_MODE to listen to packets without any acknowledgement or flow control
	// use CAN_ID_BOTH to pick up both 11 and 29 bit CAN messages
	if (j2534.PassThruConnect(devID,protocol,SNIFF_MODE|CAN_ID_BOTH,baudrate,&chanID))
	{
		reportJ2534Error();
		return 0;
	}

	// now setup the filter(s)
	PASSTHRU_MSG rxmsg,txmsg;
	PASSTHRU_MSG msgMask,msgPattern,msgFlow;
	unsigned long msgId;
	unsigned long numRxMsg;

	if (protocol == CAN)
	{
		// in the CAN case, we simply create a "pass all" filter so that we can see
		// everything unfiltered in the raw stream

		txmsg.ProtocolID = protocol;
		txmsg.RxStatus = 0;
		txmsg.TxFlags = ISO15765_FRAME_PAD;
		txmsg.Timestamp = 0;
		txmsg.DataSize = 5;
		txmsg.ExtraDataIndex = 0;
		msgMask = msgPattern  = txmsg;
		memset(msgMask.Data,0,5); // mask the first 4 byte to 0
		memset(msgPattern.Data,0,5);// match it with 0 (i.e. pass everything)
		if (j2534.PassThruStartMsgFilter(chanID,PASS_FILTER,&msgMask,&msgPattern,NULL,&msgId))
		{
			reportJ2534Error();
			return 0;
		}
	}
	else
	{
		// in the ISO15765 case, we need to create specific flow control filters for the
		// source and destination IDs we would like to listen to (0x07E0 and 0x07E8)

		txmsg.ProtocolID = protocol;
		txmsg.RxStatus = 0;
		txmsg.TxFlags = ISO15765_FRAME_PAD;
		txmsg.Timestamp = 0;
		txmsg.DataSize = 4;
		txmsg.ExtraDataIndex = 0;
		msgMask = msgPattern = msgFlow = txmsg;
		memset(msgMask.Data,0xFF,txmsg.DataSize);

		msgPattern.Data[0] = 0x00;
		msgPattern.Data[1] = 0x00;
		msgPattern.Data[2] = 0x07;
		msgPattern.Data[3] = 0xE0;
		msgFlow.Data[0] = 0x00;
		msgFlow.Data[1] = 0x00;
		msgFlow.Data[2] = 0x07;
		msgFlow.Data[3] = 0xE8;

		if (j2534.PassThruStartMsgFilter(chanID,FLOW_CONTROL_FILTER,&msgMask,&msgPattern,&msgFlow,&msgId))
		{
			reportJ2534Error();
			return 0;
		}

		msgPattern.Data[0] = 0x00;
		msgPattern.Data[1] = 0x00;
		msgPattern.Data[2] = 0x07;
		msgPattern.Data[3] = 0xE8;
		msgFlow.Data[0] = 0x00;
		msgFlow.Data[1] = 0x00;
		msgFlow.Data[2] = 0x07;
		msgFlow.Data[3] = 0xE0;

		if (j2534.PassThruStartMsgFilter(chanID,FLOW_CONTROL_FILTER,&msgMask,&msgPattern,&msgFlow,&msgId))
		{
			reportJ2534Error();
			return 0;
		}
	}

	// continuously poll for new messages, waiting up to 1000ms for a new one
	// if someone hits a key, quit.

	unsigned int msgCnt = 0;
	time_t last_status_update = time(NULL);

	printf("Logging. Press any key to exit...\n");
	while (!_kbhit())
	{
		numRxMsg = 1;
		j2534.PassThruReadMsgs(chanID,&rxmsg,&numRxMsg,1000);
		if (numRxMsg)
		{
			dump_msg(&rxmsg);
			msgCnt++;
			if (time(NULL) - last_status_update > 0)
			{
				last_status_update = time(NULL);
				printf("messages received: %d\r",msgCnt);
			}
		}
	}

	fclose(fpo);

	// shut down the channel

	if (j2534.PassThruDisconnect(chanID))
	{
		reportJ2534Error();
		return 0;
	}

	// close the device

	if (j2534.PassThruClose(devID))
	{
		reportJ2534Error();
		return 0;
	}
}


//python below:
/**
 * import sys
import time
import struct
from ctypes import *
from enum import IntEnum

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
 */