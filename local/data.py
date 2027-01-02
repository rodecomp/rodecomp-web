"""Send players the parts of a client folder their game asks for, so they need no folder of their own.

The page reads archives itself, so this only copies bytes. A file's tag changes with the file, which
tells a player's browser what it can keep. Only the files that local/folder.js reads are offered.
"""
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import threading
import time

FOLDERS=('system','systemen','ai','data','bgm','customui')
PLUGINS=('readdatafolderfirst.toml','custompaths.toml','disabled.txt')
# Archives and music are compressed already.
TEXT=('.lub','.lua','.txt','.xml','.csv','.json','.ini','.toml')
# The most one answer holds, in bytes and in parts. local/remote.js asks for no more.
LARGEST,PARTS=4<<20,256
FRESH=10


class Changed(Exception):
    """The file was replaced since the player's game started."""


class Data:
    def __init__(self,folder):
        self.folder=folder
        self.lock=threading.Lock()
        self.checked=0
        self.listing()
        self.packed=lru_cache(32)(lambda request: gzip.compress(self.parts(request)[0],6))

    def find(self):
        entries={path.name.lower(): path for path in self.folder.iterdir()}
        if 'data.ini' not in entries: raise ValueError(f'{self.folder} has no DATA.INI. Choose the game client folder itself.')
        yield 'data.ini',entries['data.ini']
        for line in entries['data.ini'].read_text(encoding='latin-1').splitlines():
            number,_,name=line.partition('=')
            name=name.strip().lower()
            if not name or not number.strip().isdigit(): continue
            if name not in entries: raise ValueError(f'{name} is listed in DATA.INI but is not in {self.folder}')
            yield name,entries[name]
        for name in FOLDERS:
            if name in entries:
                for path in entries[name].rglob('*'): yield path.relative_to(self.folder).as_posix().lower(),path
        if 'plugins' in entries:
            for path in entries['plugins'].iterdir():
                if path.name.lower() in PLUGINS: yield 'plugins/'+path.name.lower(),path

    def listing(self):
        """Every file as [path, size, tag]. Reads the folder again when the last look is not recent."""
        with self.lock:
            if not self.checked or time.monotonic()-self.checked>FRESH: self.look()
            return self.body

    def look(self):
        """Read the folder again. Until that is done, body and files stay as they were."""
        files,rows={},[]
        for name,path in self.find():
            if not path.is_file(): continue
            state=path.stat()
            tag=hashlib.sha256(f'{name}|{state.st_size}|{state.st_mtime_ns}'.encode()).hexdigest()[:12]
            files[tag]=path,state.st_size,state.st_mtime_ns
            rows.append([name,state.st_size,tag])
        self.files,self.body=files,gzip.compress(json.dumps(rows,ensure_ascii=False).encode(),6)
        self.checked=time.monotonic()

    def parts(self,request):
        """The parts named in "tag.start.length,...", with both numbers in base 36, and whether all are text."""
        wanted=[]
        for part in request.split(','):
            tag,start,length=part.split('.')
            wanted.append((tag,int(start,36),int(length,36)))
        if len(wanted)>PARTS or sum(length for *_,length in wanted)>LARGEST: raise ValueError('too much at once')
        result,text=[],True
        for tag,start,length in wanted:
            if tag not in self.files:
                self.checked=0 # The next page load must see the new files.
                raise Changed
            path,size,changed=self.files[tag]
            if start<0 or length<0 or start+length>size: raise ValueError('outside the file')
            with path.open('rb') as file:
                file.seek(start)
                result.append(file.read(length))
            # Checked after reading, so the bytes belong to the tag.
            state=path.stat()
            if (state.st_size,state.st_mtime_ns)!=(size,changed):
                self.checked=0
                raise Changed
            text=text and path.suffix.lower() in TEXT
        return b''.join(result),text

    def answer(self,request):
        """(body, whether it is compressed)"""
        body,text=self.parts(request)
        return (self.packed(request),True) if text and len(body)>1024 else (body,False)
