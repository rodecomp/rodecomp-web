"""Compile a mode object in the pinned SDK, rechecking actual include resolution."""
from hashlib import sha256
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

from sandbox import IMAGE, ROOT, BUILD


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


TOKEN=re.compile(r'''//[^\n]*|/\*.*?\*/|(?P<prefix>\b(?:u8|[uUL])?R?)?(?P<text>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')''',re.S)


def native_literals(text):
    """Narrow literals hold CP949 bytes in the native build; clang only emits UTF-8."""
    def encode(match):
        literal=match['text']
        if not literal or literal.isascii() or match['prefix'] in ('L','u','U','u8'): return match[0]
        if match['prefix']: raise ValueError('Unsupported raw native literal')
        return ''.join(chr(b) if b<128 else f'\\{b:03o}' for b in literal.encode('cp949'))
    return TOKEN.sub(encode,text)


def is_native(name):
    """Native code and files generated from it, unlike the port's own UTF-8 sources."""
    path=Path(name).resolve()
    return path.is_relative_to(ROOT) and path.relative_to(ROOT).parts[:1] in (('upstream',),('build',))


MARKER=re.compile(r'^# \d+ "((?:\\.|[^"\\\n])*)"[^\n]*\n',re.M)


def encode_preprocessed(text):
    """Convert the literals of native files, using the line markers to tell files apart."""
    chunks,start,native=[],0,False
    for marker in MARKER.finditer(text):
        part=text[start:marker.start()]
        chunks+=[native_literals(part) if native else part,marker[0]]
        start,native=marker.end(),is_native(marker[1])
    chunks.append(native_literals(text[start:]) if native else text[start:])
    return ''.join(chunks)


def encoded_unit(command,source,folder):
    """Preprocess a native source, convert its literals into a file in folder, and return the command that compiles that file."""
    preprocessing=[arg for i,arg in enumerate(command) if arg not in ('-c','-o') and command[i-1]!='-o']
    text=subprocess.run([*preprocessing,'-E'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout.decode('utf-8')
    encoded=Path(folder)/(Path(source).stem+('.i' if source.endswith('.c') else '.ii'))
    encoded.write_text(encode_preprocessed(text),encoding='utf-8')
    return [str(encoded) if arg==source else arg for i,arg in enumerate(command) if arg!='-include' and command[i-1]!='-include']


def compile_object(args):
    if args[-2]!='-o' or '-c' not in args:
        raise ValueError('Expected object compilation with an explicit destination')
    destination=Path(args[-1])
    if destination.resolve().parent!=BUILD/'modes' or destination.suffix!='.o':
        raise ValueError('Invalid native object path')
    command=['em++',*args[:-2]]
    # Re-run the preprocessor even on hits: a newly generated shadow header
    # can change resolution without changing any previously known dependency.
    preprocessing=[arg for arg in command if arg!='-c']
    deps=subprocess.check_output([*preprocessing,'-MM','-MT','unit'],text=True)
    files=shlex.split(deps.replace('\\\n',' '))[1:]
    if not files:
        raise ValueError('Missing compiler dependencies')
    hashes={}
    for name in files:
        path=Path(name).resolve(strict=True)
        if not path.is_relative_to(ROOT):
            raise ValueError(f'Unexpected mode dependency: {name}')
        hashes[name]=digest(path)
    record=dict(command=command,dependencies=hashes,image=IMAGE,generator=digest(Path(__file__)))
    key=sha256(json.dumps(record,sort_keys=True).encode()).hexdigest()
    metadata=destination.with_suffix('.object.json')
    if metadata.is_file() and destination.is_file():
        previous=json.loads(metadata.read_text())
        if previous['key']==key and previous['sha256']==digest(destination):
            print('hit',destination)
            return
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        obj=Path(temp)/destination.name
        source=args[args.index('-c')+1]
        building=command
        # Included native files need the conversion too, so it runs on the preprocessed unit.
        if any(is_native(name) and native_literals(text)!=text for name in files
               if not (text:=Path(name).read_text(encoding='utf-8')).isascii()):
            building=encoded_unit(command,source,temp)
        subprocess.run([*building,'-o',obj],check=True)
        record.update(key=key,sha256=digest(obj))
        manifest=Path(temp)/metadata.name
        manifest.write_text(json.dumps(record,sort_keys=True)+'\n')
        obj.replace(destination)
        manifest.replace(metadata)
    print('built',destination)


if __name__=='__main__':
    compile_object(sys.argv[1:])
