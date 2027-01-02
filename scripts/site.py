"""Write the web game and its dashboard as a static site, such as GitHub Pages serves.

    python scripts/site.py --relay wss://rodecomp-relay.example.workers.dev

Needs scripts/link_modes.py. The site goes to build/site. Its game files are in a folder named after their
contents, so a player's browser never mixes two versions. It has the landing page's scene, but no game data and no passwords.
"""
import argparse
import json
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'local')]
from dashboard import FONTS
from local import release
from serve import korean_font

OUT=ROOT/'build/site'


def replaced(text,old,new):
    if text.count(old)!=1: raise ValueError(f'Expected {old} once')
    return text.replace(old,new)


def build(relay,font,server=''):
    contents={name:path.read_bytes() for name,path in release.files(ROOT).items()}
    index=contents.pop(release.INDEX).decode()
    found=json.loads(contents[release.PLUGINS])
    contents['font.ttf']=font.read_bytes()
    files=f'v/{release.identify(contents)}/'
    shutil.rmtree(OUT,ignore_errors=True)
    def write(name,body):
        path=OUT/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(body if isinstance(body,bytes) else body.encode())
    for name,body in contents.items(): write(files+name,body)
    art=ROOT/release.ART
    for path in art.rglob('*'):
        if path.is_file(): write(f'art/{path.relative_to(art).as_posix()}',path.read_bytes())
    write('index.html',release.fill(index,dict(base=files,font=files+'font.ttf',art=' '.join(sorted(path.stem for path in art.iterdir() if path.is_file())),icon='art/icon.png',preview='',content='',choose='yes',stream='',ports='{}',
        relay=json.dumps(dict(address=relay,server=server,dashboard='dashboard/')),plugins=json.dumps(release.choices(found,{},{})))))
    page=(ROOT/'local/dashboard.html').read_text(encoding='utf-8')
    write('dashboard/index.html',replaced(page,'data-files="preview/" data-hosted=""',f'data-files="../{files}" data-hosted="yes"'))
    write('dashboard/hosted.js',(ROOT/'local/hosted.js').read_bytes())
    for name,path in FONTS.items(): write('dashboard'+name,path.read_bytes())
    write('dashboard/inter-license.txt',next(iter(FONTS.values())).with_name('Inter-LICENSE.txt').read_bytes())
    write('dashboard/preview/index.html',release.fill(index,dict(release.PREVIEW,base=f'../../{files}',font=f'../../{files}font.ttf')))
    # Debian's package has the licence of the font.
    licence=Path('/usr/share/doc/fonts-nanum/copyright')
    if licence.is_file() and 'nanum' in font.as_posix(): write(files+'font-license.txt',licence.read_bytes())
    write('.nojekyll','')
    return files


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--relay',default='',help='address of the relay; without one only servers behind a tunnel work')
    parser.add_argument('--server',default='',help='game server for players who open the page without ?server=, such as ro.example.com or wss://play.example.com')
    parser.add_argument('--font',type=Path,default=korean_font(),help='TrueType font with Korean characters, which every player downloads')
    options=parser.parse_args()
    if not options.font: parser.error('--font is needed: this computer has no font with Korean characters')
    print(f'Wrote build/site, with the game in {build(options.relay.rstrip("/"),options.font,options.server)}')
