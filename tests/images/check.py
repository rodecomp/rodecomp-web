"""Run the native image decoders in a browser worker. Needs the objects of the modes gate."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
from threading import Thread

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from sandbox import run
from window_units import C_UNITS

OUT=ROOT/'build/image-test'
BMP,TGA,PNG,JPEG=range(4)
WORKER='''
importScripts('decode.js');
const ready=create();
// An async handler hides its failures from the page's error event.
onunhandledrejection=e => { throw e.reason; };
onmessage=async ({data:{format,bytes}}) => {
    const m=await ready, at=m._malloc(bytes.length||1);
    m.HEAPU8.set(bytes,at);
    const ok=await m.ccall('decode','number',['number','number','number'],[format,at,bytes.length],{async:true});
    m._free(at);
    if (!ok) return postMessage(null);
    const width=m._width(), height=m._height(), from=m._pixels();
    postMessage({width,height,pixels:Array.from(new Uint32Array(m.HEAPU8.slice(from,from+width*height*4).buffer))});
};
'''


def picture(mode):
    # An odd width exercises row padding.
    image=Image.new(mode,(5,3))
    for y in range(3):
        for x in range(5):
            image.putpixel((x,y),(50*x,100*y,200-30*x,*((60*x,) if mode=='RGBA' else ())))
    return image


def encode(image,kind,**options):
    out=BytesIO()
    image.save(out,kind,**options)
    return out.getvalue()


def expected(image,alpha):
    return [((a if alpha else 255)<<24)|(r<<16)|(g<<8)|b for r,g,b,a in image.convert('RGBA').getdata()]


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    objects=['Resource.o','ResourceTransient.o','PakName.cpp.o','mode_images.o','BitmapImage.cpp.o','BitmapImageJpeg.cpp.o','BitmapImagePng.cpp.o',
             *(Path(unit).name+'.o' for unit in C_UNITS if 'zlib' in unit or 'libpng' in unit)]
    run('em++','-std=c++20','-w','-fexceptions','-fdeclspec','-include','windows.h','-Iplatform','-Icompat/include',
        '-Iupstream/rodecomp/Source','tests/images/decode.cpp',*('build/modes/'+name for name in objects),
        '--no-entry','-sASYNCIFY=1','-sENVIRONMENT=worker','-sMODULARIZE=1','-sEXPORT_NAME=create','-sALLOW_MEMORY_GROWTH=1',
        '-sSAFE_HEAP=1','-sEXPORTED_RUNTIME_METHODS=ccall,HEAPU8','-sEXPORTED_FUNCTIONS=_malloc,_free',
        '-o','build/image-test/decode.js')
    (OUT/'worker.js').write_text(WORKER)
    (OUT/'index.html').write_text('<!doctype html>')
    rgb,rgba=picture('RGB'),picture('RGBA')
    indexed=rgb.quantize(16)
    good=[
        ('24-bit BMP',BMP,encode(rgb,'BMP'),expected(rgb,False)),
        ('8-bit BMP',BMP,encode(indexed,'BMP'),expected(indexed.convert('RGB'),False)),
        ('TGA',TGA,encode(rgba,'TGA'),expected(rgba,True)),
        ('RLE TGA',TGA,encode(rgba,'TGA',compression='tga_rle'),expected(rgba,True)),
        ('RGBA PNG',PNG,encode(rgba,'PNG'),expected(rgba,True)),
        ('RGB PNG',PNG,encode(rgb,'PNG'),expected(rgb,False)),
        ('indexed PNG',PNG,encode(indexed,'PNG'),expected(indexed.convert('RGB'),False)),
        ('gray PNG',PNG,encode(rgb.convert('L'),'PNG'),expected(rgb.convert('L'),False)),
    ]
    bmp,tga=good[0][2],good[2][2]
    huge=bytearray(bmp); struct.pack_into('<ii',huge,18,1<<20,1<<20)
    negative=bytearray(bmp); struct.pack_into('<i',negative,22,-3)
    palette=bytearray(good[1][2]); struct.pack_into('<I',palette,46,1<<20)
    overrun=tga[:2]+b'\x0a'+tga[3:18]+(b'\xff'+b'\0'*4)*20
    bad=[('huge BMP',BMP,bytes(huge)),('negative BMP',BMP,bytes(negative)),('large palette',BMP,bytes(palette)),
         ('RLE row overrun',TGA,overrun),('text as PNG',PNG,b'not an image'),('text as JPEG',JPEG,b'not an image')]
    for name,kind,data,_ in good:
        bad.extend((f'{name} cut to {size}',kind,data[:size]) for size in (0,1,17,30,len(data)//2))
    handler=partial(SimpleHTTPRequestHandler,directory=OUT)
    with ThreadingHTTPServer(('127.0.0.1',0),handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch()
        try:
            page=browser.new_page()
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.evaluate("()=>{window.worker=new Worker('worker.js')}")

            def decode(kind,data):
                return page.evaluate('''([format,bytes])=>new Promise((resolve,reject)=>{
                    worker.onmessage=e=>resolve(e.data); worker.onerror=e=>reject(Error(e.message));
                    worker.postMessage({format,bytes:new Uint8Array(bytes)});
                })''',[kind,list(data)])

            for name,kind,data,pixels in good:
                result=decode(kind,data)
                assert result and (result['width'],result['height'])==(5,3),(name,result)
                assert result['pixels']==pixels,(name,[hex(v) for v in result['pixels']],[hex(v) for v in pixels])
            for name,kind,data in bad:
                assert decode(kind,data) is None,name
            # JPEG is lossy: compare flat halves, with an orientation tag that IJL ignores.
            halves=Image.new('RGB',(32,16),(220,30,40)); halves.paste((20,60,210),(16,0,32,16))
            exif=Image.Exif(); exif[0x112]=6
            result=decode(JPEG,encode(halves,'JPEG',quality=95,exif=exif))
            assert result and (result['width'],result['height'])==(32,16),result
            for x,color in ((4,(220,30,40)),(27,(20,60,210))):
                pixel=result['pixels'][8*32+x]
                actual=(pixel>>16&255,pixel>>8&255,pixel&255)
                assert pixel>>24==255 and all(abs(a-b)<=6 for a,b in zip(actual,color)),(x,actual)
            print('images PASS',json.dumps(dict(decoded=len(good)+1,rejected=len(bad))))
        finally:
            browser.close()
            server.shutdown()


if __name__=='__main__': main()
