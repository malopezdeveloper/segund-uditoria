"""Portable, source-backed model port templates. These are expectations, never test results."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import unicodedata
import uuid
import sys
from .port_profiles import ProfileStore,PLACEHOLDERS
from .ports import PortChecklist
from .snapshots import application_directory

BUILTIN=(Path(sys._MEIPASS)/'manual_tests' if getattr(sys,'frozen',False) and hasattr(sys,'_MEIPASS') else Path(__file__).resolve().parent.parent/'Scripts')/'modelos_puertos.json'
CATEGORIES={'portatil','sobremesa','minipc','tablet','movil'}


def normalized(value):
    value=unicodedata.normalize('NFKD',str(value or '')).encode('ascii','ignore').decode().upper()
    return ' '.join(re.sub('[^A-Z0-9]+',' ',value).split())


def manufacturer(value):
    name=normalized(value)
    aliases={'DELL INC':'DELL','HP INC':'HP','HEWLETT PACKARD':'HP','HEWLETT PACKARD COMPANY':'HP','LENOVO GROUP LIMITED':'LENOVO',
             'ASUSTEK COMPUTER INC':'ASUS','ASUSTEK COMPUTER':'ASUS','APPLE INC':'APPLE','MICROSOFT CORPORATION':'MICROSOFT','ACER INCORPORATED':'ACER','DYNABOOK INC':'DYNABOOK','TOSHIBA':'DYNABOOK','TOSHIBA CORPORATION':'DYNABOOK'}
    return aliases.get(name,name)


def machine_identity(brand,model,sku='',category='sobremesa',product_version=''):
    if normalized(brand) in {normalized(x) for x in PLACEHOLDERS} or normalized(model) in {normalized(x) for x in PLACEHOLDERS}:return None
    if category not in CATEGORIES:raise ValueError('Tipo de equipo no válido')
    return {'manufacturer':manufacturer(brand),'model':normalized(model),'sku':normalized(sku) if normalized(sku) not in {normalized(x) for x in PLACEHOLDERS} else '',
            'category':category,'product_version':normalized(product_version)}


def validate_entry(entry):
    if not isinstance(entry,dict):raise ValueError('Entrada de modelo no válida')
    result=dict(entry)
    if not result.get('id') or not isinstance(result['id'],str) or len(result['id'])>160:raise ValueError('Identificador no válido')
    if result.get('category') not in CATEGORIES:raise ValueError('Formato de equipo no válido')
    if not manufacturer(result.get('manufacturer')):raise ValueError('Fabricante vacío')
    aliases=result.get('models')
    if not isinstance(aliases,list) or not aliases or len(aliases)>100 or any(not isinstance(v,str) or not normalized(v) or len(v)>200 for v in aliases):raise ValueError('Nombres de modelo no válidos')
    custom=result.get('custom_types',[])
    if not isinstance(custom,list) or len(custom)>100:raise ValueError('Tipos personalizados no válidos')
    check=PortChecklist();check.configure(result.get('counts',{}),custom_types=custom)
    result['counts']={k:n for k,n in check.counts.items() if n};result['custom_types']=check.custom_types
    if result.get('confidence') not in {'manufacturer','auditor'}:raise ValueError('Procedencia no válida')
    sources=result.get('sources',[])
    if not isinstance(sources,list) or len(sources)>20 or any(not isinstance(s,str) or not s.startswith('https://') or len(s)>2048 for s in sources):raise ValueError('Fuentes no válidas')
    if result['confidence']=='manufacturer' and not sources:raise ValueError('Modelo de fabricante sin fuente')
    result.setdefault('variant','');result.setdefault('optional_ports',[])
    if not isinstance(result['variant'],str) or len(result['variant'])>120:raise ValueError('Variante no válida')
    if not isinstance(result['optional_ports'],list) or len(result['optional_ports'])>50 or any(not isinstance(v,str) or len(v)>500 for v in result['optional_ports']):raise ValueError('Opcionales no válidos')
    return result


def read_document(path):
    if not path.exists():return {'version':1,'models':[]}
    if path.stat().st_size>32*1024*1024:raise ValueError('Catálogo demasiado grande')
    doc=json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(doc,dict) or doc.get('version')!=1 or not isinstance(doc.get('models'),list) or len(doc['models'])>10000:raise ValueError('Formato de catálogo no admitido')
    entries=[validate_entry(e) for e in doc['models']]
    if len({e['id'] for e in entries})!=len(entries):raise ValueError('IDs duplicados en catálogo')
    return {**doc,'models':entries}


def template_summary(entry):
    if not entry:return 'Modelo pendiente de registrar'
    facts=' · '.join(f'{n} {kind}' for kind,n in entry['counts'].items()) or 'Sin puertos declarados'
    return facts


class ModelCatalog:
    def __init__(self,builtin=None,user_path=None):
        self.builtin=Path(builtin) if builtin else BUILTIN
        self.user_path=Path(user_path) if user_path else application_directory()/'modelos_puertos_usuario.json'
        self._base=None

    def entries(self):
        if self._base is None:self._base=read_document(self.builtin)
        merged={e['id']:e for e in self._base['models']}
        merged.update({e['id']:e for e in read_document(self.user_path)['models']})
        return sorted(merged.values(),key=lambda e:(e['manufacturer'],e['models'][0],e['variant']))

    def find(self,identity):
        if not identity:return []
        found=[]
        for entry in self.entries():
            if manufacturer(entry['manufacturer'])!=identity['manufacturer']:continue
            aliases={normalized(v) for v in entry['models']}
            if not aliases.intersection({identity['model'],identity.get('product_version','')}):continue
            if entry.get('sku') and normalized(entry['sku'])!=identity['sku']:continue
            found.append(entry)
        return found

    def edit(self,entry,counts,custom_types=(),variant=None):
        updated={**entry,'counts':counts,'custom_types':list(custom_types),
                 'variant':entry.get('variant','') if variant is None else variant,
                 'confidence':'auditor','sources':[], 'updated':datetime.now().isoformat(timespec='seconds')}
        return self._write(validate_entry(updated))

    def _write(self,entry):
        with ProfileStore(self.user_path).locked():
            document=read_document(self.user_path)
            document['models']=[v for v in document['models'] if v['id']!=entry['id']]+[entry]
            temp=self.user_path.with_name(self.user_path.name+'.'+uuid.uuid4().hex+'.tmp')
            try:
                with temp.open('w',encoding='utf-8') as stream:
                    json.dump(document,stream,ensure_ascii=False,indent=2);stream.flush();os.fsync(stream.fileno())
                if self.user_path.exists():Path(str(self.user_path)+'.bak').write_bytes(self.user_path.read_bytes())
                os.replace(temp,self.user_path)
            finally:temp.unlink(missing_ok=True)
        return entry

    def save(self,identity,counts,custom_types=(),variant='',template=None):
        if not identity:raise ValueError('Identificación del equipo no disponible')
        key='|'.join(identity[k] for k in ('manufacturer','model','sku','category'))
        if variant:key+='|'+normalized(variant)
        entry=validate_entry({'id':'auditor-'+hashlib.sha256(key.encode()).hexdigest()[:24],
            'manufacturer':identity['manufacturer'],'models':[identity['model']],'sku':identity['sku'],'category':identity['category'],
            'variant':str(variant).strip()[:120],'counts':counts,'custom_types':list(custom_types),'confidence':'auditor',
            'sources':[],'optional_ports':[],'updated':datetime.now().isoformat(timespec='seconds')})
        if template is not None:
            template=validate_entry(template)
            entry.update(confidence=template['confidence'],sources=template.get('sources',[]),optional_ports=template.get('optional_ports',[]),notes='Variante elegida por el auditor; identidad/SKU local. '+template.get('notes',''))
            entry=validate_entry(entry)
        return self._write(entry)
