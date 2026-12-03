"""Perfiles portables de cantidades, sin checks ni identidad de cada unidad."""
from contextlib import contextmanager
from datetime import datetime
import json
import logging
import os
from pathlib import Path
import time
import uuid
from .ports import PortChecklist
from .snapshots import application_directory

PLACEHOLDERS={'','N/D','NO DISPONIBLE','UNKNOWN','SYSTEM MANUFACTURER','SYSTEM PRODUCT NAME','DEFAULT STRING','TO BE FILLED BY O.E.M.'}
HINT_SOURCE='https://www.dell.com/en-us/shop/dell-laptops-and-notebooks/latitude-5420-laptop/spd/latitude-5420-laptop/s021l542014usca'


def normalized(value):return ' '.join(str(value or '').split()).upper()


def identity(manufacturer,model,sku=''):
    manufacturer=normalized(manufacturer);model=normalized(model);sku=normalized(sku)
    if manufacturer in PLACEHOLDERS or model in PLACEHOLDERS:return None
    if sku in PLACEHOLDERS:sku=''
    return {'manufacturer':manufacturer,'model':model,'sku':sku}


def model_hints(identifier):
    if identifier and identifier['manufacturer'] in {'DELL','DELL INC.'} and identifier['model']=='LATITUDE 5420':
        return {'HDMI':1}
    return {}


def with_model_hints(proposal,identifier):
    result=dict(proposal or {});result['counts']=dict(result.get('counts',{}));result['sources']=list(result.get('sources',[]))
    hints=model_hints(identifier)
    if hints:
        for kind,count in hints.items():result['counts'][kind]=max(result['counts'].get(kind,0),count)
        source='Especificación del modelo Dell Latitude 5420: HDMI 1 (propuesta editable)'
        if source not in result['sources']:result['sources'].append(source)
    return result


def validated_profile(profile):
    if not isinstance(profile,dict):raise ValueError('Perfil no válido')
    ident=identity(profile.get('manufacturer'),profile.get('model'),profile.get('sku'))
    if not ident:raise ValueError('Identificación de perfil no válida')
    counts=profile.get('counts');custom=profile.get('custom_types',[])
    if not isinstance(counts,dict) or not isinstance(custom,list):raise ValueError('Cantidades de perfil no válidas')
    if len(custom)>100 or any(not isinstance(kind,str) or len(kind)>40 for kind in custom):raise ValueError('Catálogo personalizado no válido')
    check=PortChecklist();check.configure(counts,custom_types=custom)
    return {**ident,'counts':{k:v for k,v in check.counts.items() if v},'custom_types':check.custom_types}


class ProfileStore:
    def __init__(self,path=None):self.path=Path(path) if path else application_directory()/'perfiles_puertos.json'

    def read(self):
        if not self.path.exists():return {'version':1,'profiles':[]}
        if self.path.stat().st_size>1024*1024:raise ValueError('Archivo de perfiles demasiado grande')
        data=json.loads(self.path.read_text(encoding='utf-8-sig'))
        if not isinstance(data,dict) or data.get('version')!=1 or not isinstance(data.get('profiles'),list):
            raise ValueError('Formato de perfiles no admitido; se conserva el archivo')
        if len(data['profiles'])>1000:raise ValueError('Demasiados perfiles')
        return data

    def load(self,identifier):
        if not identifier:return None
        for candidate in self.read()['profiles']:
            if not isinstance(candidate,dict):continue
            if identity(candidate.get('manufacturer'),candidate.get('model'),candidate.get('sku'))==identifier:
                return validated_profile(candidate)
        return None

    @contextmanager
    def locked(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        lock=Path(str(self.path)+'.lock');stream=None
        for _ in range(20):
            try:stream=lock.open('x');break
            except FileExistsError:time.sleep(.05)
        if stream is None:raise OSError('Perfiles en uso o bloqueo de sesión anterior: '+str(lock))
        try:yield
        finally:stream.close();lock.unlink(missing_ok=True)

    def save(self,identifier,counts,custom_types=()):
        entry=validated_profile({**identifier,'counts':counts,'custom_types':list(custom_types)})
        entry['updated']=datetime.now().isoformat(timespec='seconds')
        with self.locked():
            data=self.read()
            data['profiles']=[item for item in data['profiles'] if not isinstance(item,dict) or
                identity(item.get('manufacturer'),item.get('model'),item.get('sku'))!=identifier]+[entry]
            temp=self.path.with_name(self.path.name+'.'+uuid.uuid4().hex+'.tmp')
            try:
                temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
                if self.path.exists():Path(str(self.path)+'.bak').write_bytes(self.path.read_bytes())
                os.replace(temp,self.path)
            finally:temp.unlink(missing_ok=True)
        logging.getLogger(__name__).info('Perfil de puertos guardado; modelo=%s; SKU=%s; checks no persistidos',identifier['model'],identifier['sku'] or 'N/D')
