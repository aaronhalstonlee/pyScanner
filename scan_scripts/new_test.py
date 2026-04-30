import time
from PyJ2534 import load_interface, get_interfaces, ProtocolID, ProtocolFlags, PASSTHRU_MSG, FilterType
from PyJ2534.define import RxFlags

# ===== 1. INITIALIZATION =====
interfaces = get_interfaces()
dll_path = list(interfaces.values())[0]

j2534 = load_interface(dll_path)

dev_id = j2534.PassThruOpen()
chan_id = j2534.PassThruConnect(
    device_id=dev_id,
    protocol=ProtocolID.CAN,
    flags=ProtocolFlags.CAN_ID_BOTH,
    baud=500000
)

# Open log file
log_file = open('can_log.txt', 'w')

# ===== 2. FILTER SETUP =====
# Pass-all filter for CAN
mask_msg = PASSTHRU_MSG()
mask_msg.ProtocolID = ProtocolID.CAN
mask_msg.DataSize = 4
mask_msg.Data[:4] = [0x00, 0x00, 0x00, 0x00]

pattern_msg = PASSTHRU_MSG()
pattern_msg.ProtocolID = ProtocolID.CAN
pattern_msg.DataSize = 4
pattern_msg.Data[:4] = [0x00, 0x00, 0x00, 0x00]

filter_id = j2534.PassThruStartMsgFilter(
    channel_id=chan_id,
    filter_type=FilterType.PASS_FILTER,
    mask_msg=mask_msg,
    pattern_msg=pattern_msg
)

# ===== 3. MESSAGE LOOP =====
def dump_msg(msg, fpo=None):
    """Print and optionally log message"""
    if msg.RxStatus & RxFlags.START_OF_MESSAGE:
        return  # Skip incomplete messages
    
    # Format message
    msg_str = f"[{msg.Timestamp}] "
    for i in range(msg.DataSize):
        msg_str += f"{msg.Data[i]:02X} "
    
    # Print to terminal
    print(msg_str)
    
    # Log to file if provided
    if fpo:
        fpo.write(msg_str + "\n")
        fpo.flush()  # Ensure it's written immediately

msg_cnt = 0
last_status_update = time.time()

print("Logging to 'can_log.txt'. Press Ctrl+C to exit...\n")
try:
    while True:
        messages = j2534.PassThruReadMsgs(
            channel_id=chan_id,
            num_msgs=1,
            timeout=1000
        )
        
        if messages:
            for msg in messages:
                dump_msg(msg, fpo=log_file)
                msg_cnt += 1
                
                # Print status every second
                if time.time() - last_status_update > 1:
                    print(f">>> Total messages: {msg_cnt}", flush=True)
                    last_status_update = time.time()
except KeyboardInterrupt:
    print("\n\nShutting down...")

# ===== 4. CLEANUP =====
j2534.PassThruDisconnect(chan_id)
j2534.PassThruClose(dev_id)
log_file.close()

print(f"Logged {msg_cnt} messages to 'can_log.txt'")
