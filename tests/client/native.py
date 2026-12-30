"""Capture a reference scene from the matched Windows client on the local server.

    python tests/client/native.py --plugins <rodecomp-plugins folder> --client <installed client> --content <client folder>

Set RO_BENCH_USER and RO_BENCH_PASSWORD. Neither folder is changed: a copy of --content with linked
archives runs from build/native/client. It uses the program files and plugins of --client, on OpenGL,
with only the plugins the capture needs. Use the content folder that the browser client reads.
Windows narrows the window on a small desktop; compare such a picture with the middle of a wider one.
The picture and its conditions go to build/native/.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
# AllowModifiedGrfs and ReadDataFolderFirst accept the owner's repacked archives and loose files, which
# Gravity's list lacks. The client needs an audio output to start, even though the test is silent.
# GrfsEmbedded opens every archive named in DATA.INI.
NEEDED={'GameControl','PerfMonitor','AllowMultipleInstances','ClientInfo','RendererCore','RendererOpenGL',
        'AllowModifiedGrfs','ReadDataFolderFirst','GrfsEmbedded'}


# The browser client has no clientinfo.xml: it runs as service 0 and its gateway selects the login port.
SERVICE='''<?xml version="1.0" encoding="euc-kr" ?>
<clientinfo><servicetype>korea</servicetype><servertype>primary</servertype><connection>
<display>Local</display><address>127.0.0.1</address><port>6900</port><version>55</version><langtype>0</langtype>
</connection></clientinfo>
'''


def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plugins',type=Path,required=True)
    parser.add_argument('--client',type=Path,required=True)
    parser.add_argument('--content',type=Path,required=True)
    parser.add_argument('--map',default='pay_fild01')
    parser.add_argument('--cell',type=int,nargs=2,default=(137,170))
    options=parser.parse_args()
    sys.path.insert(0,str(options.plugins.resolve()/'scripts'))
    import renderer_matrix as matrix
    credentials=os.environ['RO_BENCH_USER'],os.environ['RO_BENCH_PASSWORD']
    source,output=options.client.resolve(),ROOT/'build/native'
    client=output/'client'
    matrix.guard_sessions([source],credentials[0])
    if not client.exists(): matrix.build_isolated(options.content.resolve(),client,False)
    # The executable, its libraries and its signed file list belong together. Archives come from --content.
    for path in source.iterdir():
        if path.is_file() and path.suffix.lower() in ('.exe','.dll','.asi','.m3d','.dat','.des'):
            shutil.copy2(path,client/path.name)
    shutil.rmtree(client/'plugins',ignore_errors=True) # Plugins that --client no longer has.
    shutil.copytree(source/'plugins',client/'plugins')
    matrix.reset_mutable(source,client)
    (client/'data/clientinfo.xml').write_text(SERVICE,encoding='ascii')
    documents=matrix.manifests(client/'plugins')
    needed=set(NEEDED)
    while more:={name for plugin in needed for name in documents[plugin].get('dependencies',{})}-needed: needed|=more
    disabled=set(documents)-needed
    matrix.set_values(client/'plugins',documents,'GameControl',{'Enabled':True})
    matrix.set_values(client/'plugins',documents,'ClientInfo',{'FixedServer':''}) # It would replace the address in SERVICE.
    matrix.write_backend(client/'plugins',matrix.BACKENDS['gl'][0])
    matrix.write_options(client,1024,768)
    # The browser client starts without saved options, so use the outdoor camera of the content's
    # System/LuaFiles514/OptionInfo.lub, and fog. Tests are silent. The last assignment in the file wins.
    with (client/'SaveData/OptionInfo.lua').open('a',encoding='latin-1',newline='') as file:
        file.write('\r\nOptionInfoList["Outdoor_ViewLatitude"] = -45.0\r\nOptionInfoList["Outdoor_ViewDistance"] = 400.0\r\n'
                   'CmdOnOffList["/fog"] = 1\r\nCmdOnOffList["/bgm"] = 0\r\nCmdOnOffList["/sound"] = 0\r\n')
    env={'RO_PLUGINS_ON':','.join(sorted(needed)),'RO_PLUGINS_OFF':','.join(sorted(disabled))}
    game=matrix.Client(client,'Ragexe.exe',env,credentials,0,None)
    try:
        game.wait_registered(time.monotonic()+120)
        game.login(time.monotonic()+180)
        game.call('game_chat',{'text':f'@warp {options.map} {options.cell[0]} {options.cell[1]}'})
        game.call('game_wait',{'until':'map','map':options.map,'cell':list(options.cell),'timeout':60},timeout=70)
        time.sleep(12) # The map title fades out.
        game.call('game_wait',{'until':'still','frames':60},timeout=30)
        camera=game.call('game_camera')
        shot=matrix.screenshot(game,output,'scene')
        state=game.call('game_state')
    finally: game.close()
    assert shot['height']==768,f'Unexpected picture size: {shot}'
    report={'map':options.map,'cell':list(options.cell),'camera':camera,'screenshot':shot,'state':state,
            'exe':digest(client/'Ragexe.exe'),'host':digest(client/'RoPluginHost.dll'),
            'plugins':[line.split('\t')[:2] for line in (client/'plugins/status.txt').read_text(encoding='utf-8').splitlines()
                       if '\tloaded' in line]}
    (output/'scene.json').write_text(json.dumps(report,indent=1),encoding='utf-8')
    print(json.dumps(report,indent=1))


if __name__=='__main__': main()
