from pathlib import Path
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from mode_compile import BUILD, compile_object, digest


def main():
    with tempfile.TemporaryDirectory(dir=BUILD/'modes') as temp:
        root=Path(temp)
        obj=root.with_suffix('.o')
        source=root/'main.cpp'
        source.write_text('#include <value.h>\nint value(){return VALUE;}\n')
        first,second=root/'first',root/'second'
        first.mkdir();second.mkdir()
        (second/'value.h').write_text('#define VALUE 1\n')
        args=['-std=c++20',f'-I{first}',f'-I{second}','-c',str(source),'-o',str(obj)]
        try:
            compile_object(args)
            before=digest(obj)
            stamp=obj.stat().st_mtime_ns
            compile_object(args)
            assert obj.stat().st_mtime_ns==stamp
            (first/'value.h').write_text('#define VALUE 2\n')
            compile_object(args)
            after=digest(obj)
            assert before!=after
            obj.write_bytes(b'corrupt')
            compile_object(args)
            assert digest(obj)==after
            (first/'value.h').unlink()
            compile_object(args)
            assert digest(obj)==before
            # Native literals become CP949, in the unit and in the files it includes.
            (second/'value.h').write_text('#define VALUE 1\ninline const char* included(){return "남";}\n',encoding='utf-8')
            source.write_text('#include <value.h>\nconst char* own(){return "여";}\nconst char* use(){return included();}\n'
                              'const char8_t* unicode(){return u8"한";}\n',encoding='utf-8')
            compile_object(args)
            data=obj.read_bytes()
            assert '남'.encode('cp949') in data and '여'.encode('cp949') in data and '한'.encode() in data
            assert '남'.encode() not in data and '여'.encode() not in data
        finally:
            obj.unlink(missing_ok=True)
            obj.with_suffix('.object.json').unlink(missing_ok=True)


if __name__=='__main__': main()
