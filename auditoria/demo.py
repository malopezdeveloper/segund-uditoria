"""Datos ficticios para revisar diseño y probarlo sin hardware Windows."""
from .model import Row, Section, ram_rows, disk_rows, license_rows, battery_detail


def sections(laptop=False):
    data = {
        'equipo': Section('equipo', 'EQUIPO', [
            Row('MARCA', 'Dell Inc.', 'computer'),
            Row('MODELO', 'Latitude 5420' if laptop else 'OptiPlex 7090', 'computer'),
            Row('SN', 'DEMO123', 'barcode')],metadata={'optional_hardware':{'touchpad':laptop,'battery':laptop,'external_power':True if laptop else None,'pending':False,'keyboards':['Teclado HID'],'microphones':['Micrófono integrado'] if laptop else [],'speakers':['Altavoces (Realtek Audio)'] if laptop else [],'touchpads':['Precision Touchpad'] if laptop else [],'evidence':['DATOS SIMULADOS']}}),
        'licencia': Section('licencia', 'WINDOWS Y LICENCIA', license_rows('Windows 11 Pro',
            [{'LicenseStatus': 1, 'PartialProductKey': 'KLMNO', 'Description': 'Windows(R) Operating System, OEM_DM channel'}],
            'ABCDE-12345-FGHIJ-67890-KLMNO', 'ABCDE-12345-FGHIJ-67890-KLMNO')),
        'ram': Section('ram', 'MEMORIA RAM', ram_rows([
            {'Capacity': 8 * 2**30, 'SMBIOSMemoryType': 26, 'ConfiguredClockSpeed': 3200,
             'Manufacturer': 'Kingston', 'PartNumber': 'KF3200C16D4/8GX'},
            {'Capacity': 8 * 2**30, 'SMBIOSMemoryType': 26, 'ConfiguredClockSpeed': 3200,
             'Manufacturer': 'Kingston', 'PartNumber': 'KF3200C16D4/8GX'}])),
        'discos': Section('discos', 'ALMACENAMIENTO', disk_rows([
            {'Index': 0, 'Model': 'KINGSTON SA400S37240G', 'Size': 240e9, 'SerialNumber': '50026B778273409E'},
            {'Index': 1, 'Model': 'SAMSUNG MZVLQ512', 'Size': 512e9, 'SerialNumber': 'DEMO-NVME-002'}],
            [{'SerialNumber': '50026B778273409E', 'MediaType': 4},
             {'SerialNumber': 'DEMO-NVME-002', 'MediaType': 'SSD'}])),
        'bateria': Section('bateria', 'BATERÍA', [], 'hidden'),
        'pantalla': Section('pantalla', 'PANTALLA', [Row('PANTALLA 1','1920 × 1080 | Principal','screen')]),
    }
    if laptop:
        data['bateria'] = Section('bateria', 'BATERÍA', [Row('BATERÍA 1', 'Carga: 86 %', 'battery')] +
            battery_detail({'Charging': True, 'PowerOnline': True, 'RemainingCapacity': 40000,
                            'Voltage': 12000, 'ChargeRate': 18000},
                           {'Capabilities': 0, 'DesignedCapacity': 54000},
                           {'FullChargedCapacity': 48000}, {'CycleCount': 124}, 1))
        data['webcam'] = Section('webcam','WEBCAM',[Row('WEBCAM 1','Integrated Camera | Detectada','camera')])
        data['pantalla'] = Section('pantalla', 'PANTALLA', [Row('PANTALLA 1', '1920 × 1080 | Principal', 'screen')])
    return data
