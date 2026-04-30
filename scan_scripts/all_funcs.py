import PyJ2534
import PyJ2534.error
#from PyJ2534.dll import *
#j2534 includes everything inside  PyJ2534.define

#search methods using PyJ2534 and PyJ2534.dll as the base from which attributes/objects/classes can be applied
    #PyJ2534.define.ProtocolID == PyJ2534.ProtocolID

#loader == PyJ2534



pt = PyJ2534.define
loader = PyJ2534.dll
error = PyJ2534.error

ifaces = loader.get_interfaces()
print("available interfaces:", ifaces)
# >>> available interfaces: {'MDI 2': 'C:\\Program Files (x86)\\Bosch\\VTX-VCI\\VCI Software (GM)\\Products\\MDI 2\\Dynamic Link Libraries\\BVTX4J32.dll'}

iface_names, iface_paths = list(ifaces.keys()), list(ifaces.values())
iface = loader.load_interface(iface_paths[0])
print("loaded interface:", iface)
# >>> loaded interface: <J2534Dll: C:\Program Files (x86)\Bosch\VTX-VCI\VCI Software (GM)\Products\MDI 2\Dynamic Link Libraries\BVTX4J32.dll>

#MDI needed at this point.
device_id = iface.PassThruOpen() #returns a device id that is created by the DLL, it is a memory handle that is used to identify the device in subsequent calls to the DLL functions. 
print("device id:", device_id)

channel_id = iface.PassThruConnect(device_id, pt.ProtocolID.ISO15765, pt.ConnectFlag.CAN_29BIT_ID, 500000) #returns a channel id that is created by the DLL, it is a memory handle that is used to identify the channel in subsequent calls to the DLL functions.
print("channel id:", channel_id)
