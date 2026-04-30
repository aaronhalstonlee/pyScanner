"""
Code Flow:

1. Initialization

    Functions/Methods:
        fopen(outfile, "wb") - Opens log file for writing
        j2534.init() - Loads and initializes J2534 DLL
        j2534.PassThruOpen(NULL, &devID) - Opens J2534 device
        j2534.PassThruConnect(devID, protocol, SNIFF_MODE|CAN_ID_BOTH, baudrate, &chanID) - Opens communication channel with specified protocol and baud rate

    Variables:
        fpo - File pointer for log file
        devID - Device ID returned from PassThruOpen
        chanID - Channel ID returned from PassThruConnect
        protocol - CAN or ISO15765 (from command-line args)
        baudrate - CAN baud rate, default 500000


    python:
    from PyJ2534 import load_interface, get_interfaces, ProtocolID, ProtocolFlags

    # List available J2534 devices
    interfaces = get_interfaces()
    dll_path = list(interfaces.values())[0]  # Get first device's DLL path

    # Load the J2534 DLL
    j2534 = load_interface(dll_path)

    # Open the device
    dev_id = j2534.PassThruOpen()

    # Connect to CAN channel with specific protocol and baud rate
    chan_id = j2534.PassThruConnect(
        device_id=dev_id,
        protocol=ProtocolID.CAN,
        flags=ProtocolFlags.CAN_ID_BOTH,  # Capture both 11-bit and 29-bit CAN IDs
        baud=500000
    )

    # Open log file
    fpo = open(outfile, 'wb')

    [
        Key PyJ2534 equivalents:
        load_interface(dll_path) → j2534.init()
        PassThruOpen() → j2534.PassThruOpen(NULL, &devID)
        PassThruConnect(dev_id, protocol, flags, baud) → j2534.PassThruConnect(...)
    ]

2. Filter Setup

    Functions/Methods:

        j2534.PassThruStartMsgFilter() - Creates message filters (called 1-2 times depending on protocol)

    Variables:

        txmsg - Template message structure with protocol settings
        msgMask - Defines which bits in CAN ID to check
        msgPattern - Defines expected values for matching
        msgFlow - Flow control ID for ISO15765 (receive counter-ID)
        msgId - Filter ID returned from PassThruStartMsgFilter

    Protocol-specific:

        CAN mode: Pass-all filter (mask/pattern all zeros = match everything)
        ISO15765 mode: Two flow-control filters for 0x07E0↔0x07E8 (OBD-II request/response)

    python:
        from PyJ2534 import PASSTHRU_MSG, FilterType, ProtocolID

        # For CAN: Pass-all filter
        mask_msg = PASSTHRU_MSG()
        mask_msg.ProtocolID = ProtocolID.CAN
        mask_msg.DataSize = 4
        mask_msg.Data[:4] = [0x00, 0x00, 0x00, 0x00]  # Mask everything to 0

        pattern_msg = PASSTHRU_MSG()
        pattern_msg.ProtocolID = ProtocolID.CAN
        pattern_msg.DataSize = 4
        pattern_msg.Data[:4] = [0x00, 0x00, 0x00, 0x00]  # Match everything

        filter_id = j2534.PassThruStartMsgFilter(
            channel_id=chan_id,
            filter_type=FilterType.PASS_FILTER,
            mask_msg=mask_msg,
            pattern_msg=pattern_msg
        )

        # For ISO15765: Flow-control filter (0x07E0 <-> 0x07E8)
        flow_mask = PASSTHRU_MSG()
        flow_mask.ProtocolID = ProtocolID.ISO15765
        flow_mask.DataSize = 4
        flow_mask.Data[:4] = [0xFF, 0xFF, 0xFF, 0xFF]  # Check all 4 bytes

        pattern_msg = PASSTHRU_MSG()
        pattern_msg.ProtocolID = ProtocolID.ISO15765
        pattern_msg.DataSize = 4
        pattern_msg.Data[:4] = [0x00, 0x00, 0x07, 0xE0]

        flow_msg = PASSTHRU_MSG()
        flow_msg.ProtocolID = ProtocolID.ISO15765
        flow_msg.DataSize = 4
        flow_msg.Data[:4] = [0x00, 0x00, 0x07, 0xE8]

        filter_id = j2534.PassThruStartMsgFilter(
            channel_id=chan_id,
            filter_type=FilterType.FLOW_CONTROL_FILTER,
            mask_msg=flow_mask,
            pattern_msg=pattern_msg,
            flow_msg=flow_msg
        )




3. Message Loop
    
    Functions/Methods:
        j2534.PassThruReadMsgs(chanID, &rxmsg, &numRxMsg, 1000) - Polls for messages (1000ms timeout)
        dump_msg(&rxmsg) - Writes message to log file
    
    Variables:
        rxmsg - Received message structure (timestamp, data, size, etc.)
        numRxMsg - Count of messages received (typically 0 or 1)
        msgCnt - Running total of messages logged
        last_status_update - Timestamp for status printing

    Control:
        _kbhit() - Exits loop when user presses a key

    python:
        import time

        msg_cnt = 0
        last_status_update = time.time()

        print("Logging. Press Ctrl+C to exit...")
        try:
            while True:
                # Read up to 1 message with 1000ms timeout
                messages = j2534.PassThruReadMsgs(
                    channel_id=chan_id,
                    num_msgs=1,
                    timeout=1000
                )
                
                if messages:
                    for msg in messages:
                        dump_msg(fpo, msg)
                        msg_cnt += 1
                        
                        # Print status every second
                        if time.time() - last_status_update > 1:
                            print(f"Messages received: {msg_cnt}\r", end='')
                            last_status_update = time.time()
        except KeyboardInterrupt:
            pass
            
        [helper function:]

        def dump_msg(fpo, msg):
            from PyJ2534.define import RxFlags
            
            if msg.RxStatus & RxFlags.START_OF_MESSAGE:
                return  # Skip incomplete messages
            
            fpo.write(f"[{msg.Timestamp}] ")
            for i in range(msg.DataSize):
                fpo.write(f"{msg.Data[i]:02X} ")
            fpo.write("\n")

4. Cleanup

    Functions/Methods:
        j2534.PassThruDisconnect(chanID) - Closes communication channel
        j2534.PassThruClose(devID) - Closes J2534 device
        fclose(fpo) - Closes log file

    Variables Cleaned Up:
        chanID - Channel to disconnect
        devID - Device to close

    python:
        # Cleanup
        j2534.PassThruDisconnect(chan_id)
        j2534.PassThruClose(dev_id)
        fpo.close()

"""