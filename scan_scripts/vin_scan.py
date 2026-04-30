from PyJ2534 import load_interface, get_interfaces, ProtocolID, ProtocolFlags, PASSTHRU_MSG, TxFlags

# ===== 1. INITIALIZATION =====
print("getting interfaces...")
interfaces = get_interfaces()
dll_path = list(interfaces.values())[0]
print(f"\n\n\nUsing J2534 interface: {dll_path}\n\n\n")

print("loading J2534 interface...")
j2534 = load_interface(dll_path)
print("J2534 interface loaded.")
print("opening device...")
dev_id = j2534.PassThruOpen()

print("Switching to ISO15765 (OBD-II diagnostic)...")
# Switch to ISO15765 (OBD-II diagnostic)
chan_id = j2534.PassThruConnect(
    device_id=dev_id,
    protocol=ProtocolID.ISO15765,  # NOT CAN
    flags=ProtocolFlags.CAN_ID_BOTH,
    baud=500000
)

print("Setting up flow control filters...")
# For ISO15765 OBD-II, set up a flow control filter to receive responses
# For simplicity, we'll use pass filters instead

# Mask: match all messages (0x00000000)
# Pattern: for broadcast (0x7DF) - but this seems to require CAN ID format
# Let's just send without filter first and see if the message format was the issue

#Create VIN request message with data at initialization
# For ISO15765, messages require PCI (Protocol Control Information) framing
# PCI byte format: (frame_type << 4) | length
# For single frame (type 0): 0x03 (length of 3 bytes)
diagnostic_data = bytes([0x22, 0xF1, 0x90])  # Service 0x22 + DID 0xF190 (VIN)
pci_byte = 0x03  # Single frame with 3 bytes of data
vin_data = bytes([pci_byte]) + diagnostic_data #add pci framing
#must use 11-bit CAN ID flag for OBD-II diagnostics
vin_request = PASSTHRU_MSG(
    ProtocolID.ISO15765,
    tx_flags=TxFlags.ISO15765_CAN_ID_11,
    data=vin_data
)

# Send it
print("Sending VIN request...")
j2534.PassThruWriteMsgs(chan_id, [vin_request], timeout=1000)

# Read response
print("Reading response...")
response = j2534.PassThruReadMsgs(chan_id, num_msgs=1, timeout=1000)

# Parse: Response starts with 0x62 (service 0x22 response) + DID, then 17 bytes of VIN data
if response:
    vin_bytes = response[0].Data[4:21]  # Skip header, extract 17 bytes
    vin = ''.join(chr(b) for b in vin_bytes)
    print(f"VIN: {vin}")

# Cleanup
j2534.PassThruDisconnect(chan_id)
j2534.PassThruClose(dev_id)
print("Cleanup completed.")