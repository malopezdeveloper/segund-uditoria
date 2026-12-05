"""Merge physical Ethernet evidence, including disabled/missing-driver devices."""
import logging
import re

log=logging.getLogger(__name__)


def ethernet_count(adapters=(), legacy=(), devices=()):
    groups=[]
    legacy_by_guid={str(a.get('GUID') or '').strip('{}').casefold():a for a in legacy if a.get('GUID')}
    for source,records in (('MSFT',adapters),('Win32',legacy),('PnP',devices)):
        for a in records:
            guid=str(a.get('InterfaceGuid') or a.get('GUID') or '').strip('{}').casefold()
            fallback=legacy_by_guid.get(guid,{})
            pnp=str(a.get('PnPDeviceID') or a.get('PNPDeviceID') or a.get('DeviceID') or fallback.get('PNPDeviceID') or '').upper()
            name=str(a.get('Name') or a.get('Description') or '')
            reason=None
            if a.get('Virtual') or re.search(r'virtual|vpn|wi.?fi|wireless|bluetooth|802\.11|wan miniport|hyper.v',name,re.I):reason='inalámbrico o virtual'
            elif a.get('NdisPhysicalMedium') in (1,9) or a.get('InterfaceType')==71 or a.get('AdapterTypeID')==9:reason='medio inalámbrico'
            elif not pnp.startswith(('PCI\\','ACPI\\')):reason='sin evidencia de bus interno (USB/base o identificador ausente)'
            elif source=='MSFT' and not (a.get('NdisPhysicalMedium')==14 or a.get('InterfaceType')==6 or a.get('NdisMedium')==0):reason='medio Ethernet no publicado'
            elif source=='Win32' and a.get('AdapterTypeID')!=0:reason='tipo Ethernet no publicado'
            elif source=='PnP' and not any(re.search(r'PCI\\CC_0200',str(x),re.I) for x in (a.get('CompatibleID') or [])):reason='clase PCI no es Ethernet'
            if reason:
                log.info('LAN descarta fuente=%s id=%s motivo=%s',source,pnp or guid or name,reason)
                continue
            aliases={value for value in (pnp,guid) if value}
            # Union aliases across all sources; same adapter can have GUID only in one source.
            matching=[g for g in groups if g & aliases]
            for group in matching:aliases.update(group);groups.remove(group)
            groups.append(aliases)
            log.info('LAN candidato fuente=%s id=%s; no se exige cable, estado habilitado ni ConnectorPresent',source,pnp)
    return len(groups)
