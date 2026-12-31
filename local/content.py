"""Serve a client folder's files to a page on the same machine. For tests: players select their own
folder in the page, and local/folder.js reads it there."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import struct
import sys
import tomllib
from urllib.parse import unquote
import zlib

from gateway.stream import HOST
from local.archive import SEALED, archive_keys, extract

FOLDERS=('System','SystemEN','AI','data','BGM','CustomUI')
# The desktop CustomPaths plugin's settings, and the client files each one replaces.
REPLACED=json.loads(Path(__file__).with_name('replaced.json').read_text(encoding='utf-8'))


def decode(name):
    """The client's own rule: CP949, else one character per byte."""
    try: return name.decode('cp949')
    except UnicodeDecodeError: return name.decode('latin-1')


def plugin(folder,name):
    """A desktop plugin's manifest, or None when the client folder does not use it."""
    path,disabled=folder/'plugins'/f'{name}.toml',folder/'plugins/disabled.txt'
    if not path.is_file() or disabled.is_file() and name in disabled.read_text(encoding='utf-8').split(): return None
    return tomllib.loads(path.read_text(encoding='utf-8'))


class Content:
    """Archive entries and loose files, by lower-case path. Later archives win.

    The client reads archives first. File choices the desktop plugins make are applied here.
    local/folder.js applies the same rules in the page."""
    def __init__(self,folder):
        self.archive,self.loose,raws={},{},[]
        order=[]
        for line in (folder/'DATA.INI').read_text(encoding='latin-1').splitlines():
            number,_,name=line.partition('=')
            if name.strip() and number.strip().isdigit(): order.append((int(number),folder/name.strip()))
        for _,path in sorted(order,reverse=True): raws+=self.index(path)
        for name in FOLDERS:
            for path in (folder/name).rglob('*'):
                if path.is_file(): self.loose[path.relative_to(folder).as_posix().lower()]=path
        self.restore_names(raws)
        if plugin(folder,'ReadDataFolderFirst') is not None:
            for name in self.loose: self.archive.pop(name,None)
        for setting,options in (plugin(folder,'CustomPaths') or {}).get('settings',{}).items():
            wanted=options.get('value','').replace('\\','/').lower()
            if not wanted or setting not in REPLACED: continue
            # Script names have no extension.
            source=next((self.loose[name] for name in (wanted,wanted+'.lub',wanted+'.lua') if name in self.loose),None)
            if source is None: raise ValueError(f'CustomPaths {setting}: {wanted} is missing')
            for name in REPLACED[setting]:
                self.archive.pop(name,None)
                self.loose[name]=source

    def restore_names(self,raws):
        """Give loose files the Korean names the client means.

        It asks Windows for files by CP949 bytes, which Windows reads in its own code page. Translations store
        their Korean folders under the names that gives. The archives hold the bytes: they tell which name is meant."""
        strange=lambda part: not part.isascii() and not any('가'<=c<='힣' for c in part)
        wanted={part for path in self.loose for part in path.split('/') if strange(part)}
        if not wanted: return
        western=lambda raw: ''.join(bytes([b]).decode('cp1252','ignore') or chr(b) for b in raw)
        meant={}
        for raw in raws:
            if raw.isascii(): continue
            parts=decode(raw).replace('\\','/').lower().split('/')
            for name in (raw.decode('utf-8','replace'),western(raw)):
                shown=name.replace('\\','/').lower().split('/')
                if len(shown)==len(parts): meant.update((a,b) for a,b in zip(shown,parts) if a in wanted)
        self.loose={'/'.join(meant.get(part,part) for part in path.split('/')):file for path,file in self.loose.items()}

    def index(self,path):
        """Adds an archive's entries. Returns their names as stored."""
        with path.open('rb') as file:
            header=file.read(46)
            offset,count,version=struct.unpack('<QII',header[30:])
            if header[:14]!=b'Event Horizon\0' or version!=0x300: raise ValueError(f'{path.name}: unsupported archive')
            file.seek(46+offset)
            extra,packed,size=struct.unpack('<3I',file.read(12))
            table=zlib.decompress(file.read(packed))
            keys=archive_keys(file.read(extra))
        if len(table)!=size: raise ValueError(f'{path.name}: damaged index')
        at,raws=0,[]
        for _ in range(count):
            end=table.index(0,at)
            stored,aligned,decoded,flags,start=struct.unpack_from('<IIIBQ',table,end+1)
            # Folder records have neither flag and no data.
            if flags&(1|SEALED) or not flags and decoded:
                raw=table[at:end]
                raws.append(raw)
                self.archive[decode(raw).replace('\\','/').lower()]=(path,46+start,stored,decoded,aligned,flags,raw,keys)
            at=end+22
        return raws

    def listing(self):
        return json.dumps({'archive':[[name,entry[3]] for name,entry in self.archive.items()],
                           'loose':[[name,path.stat().st_size] for name,path in self.loose.items()]}).encode()

    def read(self,root,name):
        if root=='loose': return self.loose[name].read_bytes()
        path,offset,stored,decoded,aligned,flags,raw,keys=self.archive[name]
        if not decoded: return b''
        with path.open('rb') as file:
            file.seek(offset)
            # Only encrypted entries need their padding.
            data=file.read(aligned if flags&~1 else stored)
        data=extract(data,raw,flags,stored,keys)
        if len(data)!=decoded: raise ValueError(f'{name}: damaged entry')
        return data


def content_server(content,origin):
    listing=content.listing()

    class Handler(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.1'
        def log_message(self,*args): pass

        def do_GET(self):
            status,body=200,b''
            if self.headers.get('Host')!=f'{HOST}:{self.server.server_port}' or self.headers.get('Origin')!=origin(): status=403
            elif self.path=='/index': body=listing
            else:
                root,_,name=self.path[1:].partition('/')
                try: body=content.read(root,unquote(name))
                except (KeyError,OSError): status=404
                except (ValueError,zlib.error) as error:
                    print(error,file=sys.stderr)
                    status=500
            self.send_response(status)
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Content-Type','application/octet-stream')
            self.send_header('Cache-Control','no-store')
            if status!=403: self.send_header('Access-Control-Allow-Origin',origin())
            self.end_headers()
            self.wfile.write(body)
    return ThreadingHTTPServer((HOST,0),Handler)
