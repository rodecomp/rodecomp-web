"""Build and link the P1 contract slice, not a playable release."""
import argparse
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

from audit import load, save
from sandbox import ROOT, BUILD, IMAGE, run

CONFIGS = {'Debug':['-O0','-gsource-map','-sASSERTIONS=2'],
           'Instrumented':['-O1','-gsource-map','-sASSERTIONS=2','-sSAFE_HEAP=1'],
           'Release':['-O3','-sASSERTIONS=0']}


def build(profile, config, *, cache=None):
    from adapt import generate
    generate(profile)
    target = BUILD / 'profiles' / profile / config
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        staging = Path(temp) / 'new'
        staging.mkdir()
        run('python3','-B','-c','import sys; sys.path.insert(0,"scripts"); import build; build.compile_slice(*sys.argv[1:])',
            profile, config, staging.relative_to(ROOT).as_posix(),
            (cache or BUILD / 'objects').relative_to(ROOT).as_posix())
        shutil.copyfile(ROOT / 'web/worker.js', staging / 'worker.js')
        old = Path(temp) / 'old'
        if target.exists():
            target.rename(old)
        try:
            staging.rename(target)
        except OSError:
            if old.exists():
                old.rename(target)
            raise
    return target


def compile_slice(profile, config, destination, cache_path='build/objects'):
    from hashlib import sha256
    out = Path(destination)
    overlay = Path('build/overlay') / profile
    info = load(overlay / 'sources.json')
    cache = Path(cache_path)
    cache.mkdir(exist_ok=True)
    options = CONFIGS[config]
    compile_options = [option for option in options if not option.startswith('-s')]
    units = {overlay / name: info['files'][name]['flags'] for name in info['selected']}
    units[Path('web/grid.cpp')] = ['-std=c++20','-fexceptions']
    units[Path('web/contracts.cpp')] = ['-std=c++20','-fexceptions'] + (['-DCLIENT_PROBE'] if profile == 'client' else [])
    objects, records = [], []
    for unit, flags in units.items():
        # The native build includes the C headers before every unit.
        command = ['em++', *flags, *compile_options, '-include','cstring','-include','cstdint', '-fno-fast-math', '-I'+str(overlay / 'Source'), str(unit)]
        deps = subprocess.check_output([*command, '-MM','-MT','unit'], text=True)
        files = [Path(p) for p in shlex.split(deps.replace('\\\n',' '))[1:]]
        hashes = {}
        for path in files:
            resolved = path.resolve()
            if not any(resolved.is_relative_to(base.resolve()) for base in (overlay, Path('web'))):
                raise ValueError(f'Unexpected dependency: {path}')
            hashes[str(path)] = sha256(path.read_bytes()).hexdigest()
        identity = [IMAGE, info['generator'], command, hashes]
        if unit.is_relative_to(overlay):
            identity.append(info['files'][str(unit.relative_to(overlay))]['input'])
        key = sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        obj = cache / (key + '.o')
        hit = obj.exists()
        if not hit:
            partial = out / (key + '.o')
            subprocess.run([*command,'-c','-o',partial], check=True)
            partial.replace(obj)
        objects.append(obj)
        records.append(dict(unit=str(unit), key=key, dependencies=hashes, arguments=command, cached=hit))
    exports = '_grid_size,_grid_coordinate,_parse_probe,_allocation_probe'
    if profile == 'client':
        exports += ',_queue_probe'
    link = ['em++', *map(str,objects), *options, '-fexceptions','--no-entry','-sMODULARIZE=1',
            '-sENVIRONMENT=worker','-sEXPORT_NAME=createProbe','-sEXPORTED_FUNCTIONS='+exports,
            '-sEXPORTED_RUNTIME_METHODS=HEAPU8','-sMIN_WEBGL_VERSION=2','-sMAX_WEBGL_VERSION=2',
            '-sERROR_ON_UNDEFINED_SYMBOLS=1','-sALLOW_MEMORY_GROWTH=1','-sMAXIMUM_MEMORY=64MB',
            '-sINITIAL_MEMORY=16MB','-sABORTING_MALLOC=0','-Wl,-Map='+str(out/'link-map.txt'),'-o',str(out/'probe.js')]
    subprocess.run(link, check=True)
    save(out/'build.json', dict(profile=profile, config=config, image=IMAGE, inputs=info['inputs'],
         policy=info['policy'], objects=records, link=link))


if __name__ == '__main__':
    from adapt import PROFILES
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', choices=PROFILES, required=True)
    parser.add_argument('--config', choices=CONFIGS, required=True)
    args = parser.parse_args()
    print(build(args.profile, args.config))
