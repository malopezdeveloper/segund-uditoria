"""Consulta de hubs raíz USB mediante SetupAPI e IOCTL documentados de Windows.

Sólo operaciones de lectura. No cuenta hubs externos ni puertos que el controlador
no declare accesibles al usuario. Los parsers son independientes de Windows.
"""
import struct
import sys
import time
import uuid

IOCTL_HUB_INFO = (0x22 << 16) | (277 << 2)
IOCTL_CONNECTOR = (0x22 << 16) | (278 << 2)


def hub_key(value):
    value = str(value or '').casefold()
    for prefix in ('\\\\?\\', '\\??\\', '\\\\.\\'):
        if value.startswith(prefix):
            value = value[len(prefix):]
    return value.rstrip('\x00')


def parse_connector(data: bytes):
    if len(data) < 16:
        raise ValueError('Respuesta USB incompleta')
    index, length, flags, companion_index, companion_port = struct.unpack_from('<IIIHH', data)
    if length > len(data):
        raise ValueError('Respuesta USB truncada')
    name = data[16:].decode('utf-16-le', errors='replace').split('\x00', 1)[0]
    return {'port': index, 'user': bool(flags & 1), 'type_c': bool(flags & 8),
            'companion_port': companion_port, 'companion_hub': name}


def usb_counts(records):
    """Fusionar puertos compañeros: USB 2/3 y ambas orientaciones de Type-C."""
    parent = {}
    def find(key):
        parent.setdefault(key, key)
        if parent[key] != key:
            parent[key] = find(parent[key])
        return parent[key]
    for record in records:
        key = (hub_key(record['hub']), record['port'])
        find(key)
        for hub, port in record.get('companions', []):
            other = (hub_key(hub) or key[0], port)
            parent[find(other)] = find(key)
    groups = {}
    for record in records:
        if not record.get('user'):
            continue
        root = find((hub_key(record['hub']), record['port']))
        groups[root] = groups.get(root, False) or record.get('type_c', False)
    return {'USB-C': sum(groups.values()), 'USB (tipo N/D)': len(groups) - sum(groups.values())}


def root_usb_ports():
    if sys.platform != 'win32':
        return []
    import ctypes as c
    U32, U16, PTR = c.c_uint32, c.c_uint16, c.c_void_p
    class GUID(c.Structure):
        _fields_ = [('Data1', U32), ('Data2', U16), ('Data3', U16), ('Data4', c.c_ubyte * 8)]
    class Interface(c.Structure):
        _fields_ = [('cbSize', U32), ('guid', GUID), ('flags', U32), ('reserved', c.c_size_t)]
    class Device(c.Structure):
        _fields_ = [('cbSize', U32), ('guid', GUID), ('devinst', U32), ('reserved', c.c_size_t)]
    guid = GUID.from_buffer_copy(uuid.UUID('f18a0e88-c30c-11d0-8815-00a0c906bed8').bytes_le)
    setup = c.WinDLL('setupapi', use_last_error=True)
    kernel = c.WinDLL('kernel32', use_last_error=True)
    setup.SetupDiGetClassDevsW.argtypes = [c.POINTER(GUID), c.c_wchar_p, PTR, U32]
    setup.SetupDiGetClassDevsW.restype = PTR
    setup.SetupDiEnumDeviceInterfaces.argtypes = [PTR, PTR, c.POINTER(GUID), U32, c.POINTER(Interface)]
    setup.SetupDiGetDeviceInterfaceDetailW.argtypes = [PTR, c.POINTER(Interface), PTR, U32, c.POINTER(U32), c.POINTER(Device)]
    setup.SetupDiGetDeviceRegistryPropertyW.argtypes = [PTR, c.POINTER(Device), U32, c.POINTER(U32), PTR, U32, c.POINTER(U32)]
    setup.SetupDiDestroyDeviceInfoList.argtypes = [PTR]
    kernel.CreateFileW.argtypes = [c.c_wchar_p, U32, U32, PTR, U32, U32, PTR]
    kernel.CreateFileW.restype = PTR
    kernel.DeviceIoControl.argtypes = [PTR, U32, PTR, U32, PTR, U32, c.POINTER(U32), PTR]
    kernel.CloseHandle.argtypes = [PTR]
    invalid = PTR(-1).value
    devices = setup.SetupDiGetClassDevsW(c.byref(guid), None, None, 2 | 16)
    if devices in (None, invalid):
        return []
    records = []
    deadline = time.monotonic() + 7
    def ioctl(handle, code, payload, length):
        buffer = c.create_string_buffer(length)
        if payload:
            c.memmove(buffer, payload, min(len(payload), length))
        returned = U32()
        if not kernel.DeviceIoControl(handle, code, buffer, length, buffer, length, c.byref(returned), None):
            return None
        return buffer.raw[:returned.value]
    try:
        for n in range(64):
            if time.monotonic() > deadline:
                break
            interface = Interface(); interface.cbSize = c.sizeof(interface)
            if not setup.SetupDiEnumDeviceInterfaces(devices, None, c.byref(guid), n, c.byref(interface)):
                if c.get_last_error() == 259:  # ERROR_NO_MORE_ITEMS
                    break
                continue
            size = U32()
            setup.SetupDiGetDeviceInterfaceDetailW(devices, c.byref(interface), None, 0, c.byref(size), None)
            if not 8 <= size.value <= 65536:
                continue
            detail = c.create_string_buffer(size.value)
            c.cast(detail, c.POINTER(U32))[0] = 8 if c.sizeof(PTR) == 8 else 6
            device = Device(); device.cbSize = c.sizeof(device)
            if not setup.SetupDiGetDeviceInterfaceDetailW(devices, c.byref(interface), detail,
                                                          size.value, None, c.byref(device)):
                continue
            hardware = c.create_string_buffer(4096)
            if not setup.SetupDiGetDeviceRegistryPropertyW(devices, c.byref(device), 1, None,
                                                            hardware, len(hardware), None):
                continue
            ids = hardware.raw.decode('utf-16-le', errors='replace').upper()
            if not any(item.startswith('USB\\ROOT_HUB') for item in ids.split('\x00')):
                continue
            path = c.wstring_at(c.addressof(detail) + 4)
            handle = kernel.CreateFileW(path, 0x40000000, 3, None, 3, 0, None)
            if handle in (None, invalid):
                continue
            try:
                info = ioctl(handle, IOCTL_HUB_INFO, b'', 128)
                if not info or len(info) < 6:
                    continue
                highest = min(struct.unpack_from('<H', info, 4)[0], 255)
                for port in range(1, highest + 1):
                    if time.monotonic() > deadline:
                        break
                    record = None
                    for companion in range(8):
                        payload = struct.pack('<IIIHH', port, 0, 0, companion, 0)
                        raw = ioctl(handle, IOCTL_CONNECTOR, payload, 16384)
                        if not raw:
                            break
                        try:
                            result = parse_connector(raw)
                        except ValueError:
                            break
                        if record is None:
                            record = {'hub': path, 'port': port, 'user': result['user'],
                                      'type_c': result['type_c'], 'companions': []}
                        if not result['companion_port']:
                            break
                        record['companions'].append((result['companion_hub'] or path, result['companion_port']))
                    if record:
                        records.append(record)
            finally:
                kernel.CloseHandle(handle)
    finally:
        setup.SetupDiDestroyDeviceInfoList(devices)
    return records
