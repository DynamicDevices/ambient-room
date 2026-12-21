# SPDX-License-Identifier: GPL-3.0-or-later. Assisted-by: Briar.
# Existing installed Paho only. No site directories, hooks, bytecode or network.
import hashlib
import importlib.abc
import importlib.util
import json
import os
from pathlib import Path
import re
import stat
import sys

PAHO_ROOT=Path('/usr/lib/python3/dist-packages/paho')


def checked_bytes(path,root,owner):
    if path.relative_to(root).suffix!='.py':raise ValueError('Python source required')
    for parent in [root,*path.relative_to(root).parents]:
        parent=root/parent if not parent.is_absolute() else parent
        info=parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid!=owner or info.st_mode&0o022:raise ValueError('unprotected Paho directory')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,'rb') as stream:
        info=os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=owner or info.st_mode&0o022 or info.st_size>1048576:raise ValueError('unprotected Paho source')
        return stream.read()


def snapshot_paho(root=PAHO_ROOT,owner=0):
    files={str(p.relative_to(root)):hashlib.sha256(checked_bytes(p,root,owner)).hexdigest() for p in sorted(root.rglob('*.py'))}
    if not 1<=len(files)<=64 or 'mqtt/client.py' not in files:raise ValueError('installed Paho unavailable')
    return {'schema':1,'root':str(root),'files':files}


def install_paho(manifest,root=PAHO_ROOT,owner=0):
    if manifest.get('schema')!=1 or manifest.get('root')!=str(root):raise ValueError('wrong Paho source root')
    if any(n=='paho' or n.startswith('paho.') for n in sys.modules):raise ValueError('Paho imported before verification')
    files=manifest['files']
    if not 1<=len(files)<=64 or 'mqtt/client.py' not in files:raise ValueError('Paho closure required')
    modules={};packages={'paho'}
    for name,digest in files.items():
        if not re.fullmatch(r'(?:[A-Za-z_][A-Za-z0-9_]*/)*[A-Za-z_][A-Za-z0-9_]*\.py',name) or not re.fullmatch('[a-f0-9]{64}',digest):raise ValueError('invalid Paho binding')
        path=root/name;raw=checked_bytes(path,root,owner)
        if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Paho source changed')
        parts=Path(name).with_suffix('').parts;package=parts[-1]=='__init__'
        module='.'.join(('paho',*(parts[:-1] if package else parts)))
        if module in modules:raise ValueError('ambiguous Paho module')
        modules[module]=(path,digest,package)
        for i in range(1,len(module.split('.'))):packages.add('.'.join(module.split('.')[:i]))
    class FrozenPaho(importlib.abc.MetaPathFinder,importlib.abc.Loader):
        def find_spec(self,fullname,path=None,target=None):
            if fullname!='paho' and not fullname.startswith('paho.'):return None
            if fullname not in modules and fullname not in packages:raise ModuleNotFoundError('Unbound Paho module')
            return importlib.util.spec_from_loader(fullname,self,is_package=modules.get(fullname,(None,None,True))[2])
        def create_module(self,spec):return None
        def exec_module(self,module):
            row=modules.get(module.__name__)
            if row is None:return # Installed namespace package, no generated code.
            path,digest,_=row;raw=checked_bytes(path,root,owner)
            if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('Paho import drift')
            module.__file__=str(path)
            exec(compile(raw,str(path),'exec'),module.__dict__)
    finder=FrozenPaho();sys.meta_path.insert(0,finder);return finder
