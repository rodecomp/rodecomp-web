// Windows sends the key of the player's keyboard layout, and a browser only tells the place of a key and what it
// types. The characters seen so far tell the layout, and the layout tells the virtual key of every place. This
// also works in Firefox, which cannot be asked for the layout.

const FIXED={Backspace:8,Tab:9,Enter:13,NumpadEnter:13,ShiftLeft:16,ShiftRight:16,ControlLeft:17,ControlRight:17,AltLeft:18,AltRight:18,
    PrintScreen:44,Pause:19,CapsLock:20,Escape:27,Space:32,PageUp:33,PageDown:34,End:35,Home:36,ArrowLeft:37,ArrowUp:38,ArrowRight:39,ArrowDown:40,
    Insert:45,Delete:46,NumpadMultiply:106,NumpadAdd:107,NumpadSubtract:109,NumpadDecimal:110,NumpadDivide:111};
for (let i=0;i<10;++i) FIXED['Numpad'+i]=96+i;
for (let i=1;i<=12;++i) FIXED['F'+i]=111+i;

// The places whose key depends on the layout, in the order of the strings below, with their scan codes.
const PLACES=['Backquote',...Array.from('1234567890',digit => 'Digit'+digit),'Minus','Equal',...Array.from('QWERTYUIOP',letter => 'Key'+letter),
    'BracketLeft','BracketRight','Backslash',...Array.from('ASDFGHJKL',letter => 'Key'+letter),'Semicolon','Quote',
    ...Array.from('ZXCVBNM',letter => 'Key'+letter),'Comma','Period','Slash','IntlBackslash','IntlRo','IntlYen'];
const run=(first,count) => Array.from({length:count},(_,i) => first+i);
const SCANS=[0x29,...run(2,12),...run(0x10,12),0x2b,...run(0x1e,11),...run(0x2c,10),0x56,0x73,0x7d];

// The virtual keys that are not a letter or a digit, written as the character they type on a US keyboard.
const OEM={';':186,'=':187,',':188,'-':189,'.':190,'/':191,'`':192,'_':193,'[':219,'\\':220,']':221,"'":222,'!':223,'<':226,' ':0};

// Read from the layout files of Windows. A row has the virtual keys of all places, then what each place types
// without and with Shift for every layout that has these keys: ◌ is a dead key and a space is nothing. Of layouts
// that type the same so far, the first one counts, so the common ones come first.
const LAYOUTS=[
    ['`1234567890-=QWERTYUIOP[]\\ASDFGHJKL;\'ZXCVBNM,./<_ ',
        '`1234567890-=qwertyuiop[]\\asdfghjkl;\'zxcvbnm,./\\  ~!@#$%^&*()_+QWERTYUIOP{}|ASDFGHJKL:"ZXCVBNM<>?|  ', // US
        '\'1234567890-=qwertyuiop◌[]asdfghjklç◌zxcvbnm,.;\\/ "!@#$%◌&*()_+QWERTYUIOP◌{}ASDFGHJKLÇ◌ZXCVBNM<>:|? ', // Portuguese (Brazilian ABNT)
        '`1234567890-=qwertyuiop[]\\asdfghjkl;\'zxcvbnm,./\\  ◌!@#$%^&*()_+QWERTYUIOP{}|ASDFGHJKL:"ZXCVBNM<>?|  '], // Polish (Programmers)
    ['\'1234567890[=AZERTYUIOP];\\QSDFGHJKLM`WXCVBN,./!<_ ',
        '²&é"\'(-è_çà)=azertyuiop◌$*qsdfghjklmùwxcvbn,;:!<   1234567890°+AZERTYUIOP◌£µQSDFGHJKLM%WXCVBN?./§>  '], // French (Legacy, AZERTY)
    ['\\1234567890[]QWERTZUIOP;=/ASDFGHJKL`\'YXCVBNM,.-<_ ',
        '◌1234567890ß◌qwertzuiopü+#asdfghjklöäyxcvbnm,.-<  °!"§$%&/()=?◌QWERTZUIOPÜ*\'ASDFGHJKLÖÄYXCVBNM;:_>  '], // German
    ['\\1234567890[]QWERTYUIOP;=/ASDFGHJKL`\'ZXCVBNM,.-<_ ',
        'º1234567890\'¡qwertyuiop◌+çasdfghjklñ◌zxcvbnm,.-<  ª!"·$%&/()=?¿QWERTYUIOP◌*ÇASDFGHJKLÑ◌ZXCVBNM;:_>  ', // Spanish
        '\\1234567890\'ìqwertyuiopè+ùasdfghjklòàzxcvbnm,.-<  |!"£$%&/()=?^QWERTYUIOPé*§ASDFGHJKLç°ZXCVBNM;:_>  ', // Italian
        '|1234567890\'¿qwertyuiop◌+}asdfghjklñ{zxcvbnm,.-<  °!"#$%&/()=?¡QWERTYUIOP◌*]ASDFGHJKLÑ[ZXCVBNM;:_>  '], // Latin American
    ['\\1234567890[]QWERTYUIOP=;/ASDFGHJKL`\'ZXCVBNM,.-<_ ',
        '\\1234567890\'«qwertyuiop+◌◌asdfghjklçºzxcvbnm,.-<  |!"#$%&/()=?»QWERTYUIOP*◌◌ASDFGHJKLÇªZXCVBNM;:_>  '], // Portuguese
    ['!1234567890-=QWERTYUIOP[]\'ASDFGHJKL;`ZXCVBNM,./\\_ ',
        '`1234567890-=qwertyuiop[]#asdfghjkl;\'zxcvbnm,./\\  ¬!"£$%^&*()_+QWERTYUIOP{}~ASDFGHJKL:@ZXCVBNM<>?|  '], // United Kingdom
    ['`1234567890[]\',.PYFGCRL/=\\AOEUIDHTNS-;QJKXBMWVZ<_ ',
        '`1234567890[]\',.pyfgcrl/=\\aoeuidhtns-;qjkxbmwvz\\  ~!@#$%^&*(){}"<>PYFGCRL?+|AOEUIDHTNS_:QJKXBMWVZ|  '], // United States-Dvorak
    ['\'1234567890[-AZERTYUIOP];\\QSDFGHJKLM`WXCVBN,./=<_ ',
        '²&é"\'(§è!çà)-azertyuiop◌$µqsdfghjklmùwxcvbn,;:=<  ³1234567890°_AZERTYUIOP◌*£QSDFGHJKLM%WXCVBN?./+>  '], // Belgian French
    ['/1234567890[]QWERTZUIOP;`!ASDFGHJKL\'\\YXCVBNM,.-<_ ',
        '§1234567890\'◌qwertzuiopü◌$asdfghjklöäyxcvbnm,.-<  °+"*ç%&/()=?◌QWERTZUIOPè!£ASDFGHJKLéàYXCVBNM;:_>  ', // Swiss German
        '§1234567890\'◌qwertzuiopè◌$asdfghjkléàyxcvbnm,.-<  °+"*ç%&/()=?◌QWERTZUIOPü!£ASDFGHJKLöäYXCVBNM;:_>  '], // Swiss French
    ['\\1234567890=[QWERTYUIOP];/ASDFGHJKL`\'ZXCVBNM,.-<_ ',
        '½1234567890+◌qwertyuiopå◌\'asdfghjklæøzxcvbnm,.-<  §!"#¤%&/()=?◌QWERTYUIOPÅ◌*ASDFGHJKLÆØZXCVBNM;:_>  ', // Danish
        '§1234567890+◌qwertyuiopå◌\'asdfghjklöäzxcvbnm,.-<  ½!"#¤%&/()=?◌QWERTYUIOPÅ◌*ASDFGHJKLÖÄZXCVBNM;:_>  ', // Swedish
        '|1234567890+\\qwertyuiopå◌\'asdfghjkløæzxcvbnm,.-<  §!"#¤%&/()=?◌QWERTYUIOPÅ◌*ASDFGHJKLØÆZXCVBNM;:_>  '], // Norwegian
    ['\'1234567890[/QWERTYUIOP];\\ASDFGHJKL=`ZXCVBNM,.-<_ ',
        '@1234567890/°qwertyuiop◌*<asdfghjkl+◌zxcvbnm,.-]  §!"#$%&_()\'?◌QWERTYUIOP◌|>ASDFGHJKL±◌ZXCVBNM;:=[  '], // Dutch
    ['`1234567890=/QWERTZUIOP[]\\ASDFGHJKL;\'YXCVBNM,.-<_ ',
        ';+ěščřžýáíé=◌qwertzuiopú)◌asdfghjklů§yxcvbnm,.-\\  ◌1234567890%◌QWERTZUIOP/(\'ASDFGHJKL"!YXCVBNM?:_|  '], // Czech
    ['0123456789`/=QWERTZUIOP[]\\ASDFGHJKL;\'YXCVBNM,.-<_ ',
        '0123456789öüóqwertzuiopőúűasdfghjkléáyxcvbnm,.-í  §\'"+!%/=()ÖÜÓQWERTZUIOPŐÚŰASDFGHJKLÉÁYXCVBNM?:_Í  '], // Hungarian
    ['`1234567890!-QWERTYUIOP[],ASDFGHJKL;\'ZXCVBNM/\\.<_ ',
        '"1234567890*-qwertyuıopğü,asdfghjklşizxcvbnmöç.<  é!\'◌+%&/()=?_QWERTYUIOPĞÜ;ASDFGHJKLŞİZXCVBNMÖÇ:>  '], // Turkish Q
    ['`1234567890=-FG;IODRNHPQWXU[EA]TKMLY\'J\\VC/ZSB.,<_ ',
        '+1234567890/-fgğıodrnhpqwxuieaütkmlyşjövcçzsb.,<  *!"◌$%&\'()=?_FGĞIODRNHPQWXUİEAÜTKMLYŞJÖVCÇZSB:;>  '], // Turkish F
    ['`1234567890-=QWFPGJLUY;[]\\ARSTDHNEIO\'ZXCVBKM,./<_ ',
        '`1234567890-=qwfpgjluy;[]\\arstdhneio\'zxcvbkm,./-  ~!@#$%^&*()_+QWFPGJLUY:{}|ARSTDHNEIO"ZXCVBKM<>?_  '], // Colemak
    ['\'1234567890-=B;PO/[VDLJZW\\AUIE,CTSRNM]YX.K`QGHF<_ ',
        '$"«»()@+-/*=%bépoè◌vdljzwçauie,ctsrnmàyx.k’qghfê  #1234567890°`BÉPOÈ!VDLJZWÇAUIE;CTSRNMÀYX:K?QGHFÊ  '], // French (Standard, BÉPO)
    ['`1234567890\']AZERTYUIOP-=\\QSDFGHJKLM[WXCVBN.,/;<_ ',
        '@àéèê()‘’«»\'◌azertyuiop-+*qsdfghjklm/wxcvbn.,:;<  #1234567890"◌AZERTYUIOP–±½QSDFGHJKLM\\WXCVBN?!…=>  '], // French (Standard, AZERTY)
    [' 1234567890-\'QWERTYUIOP`[]ASDFGHJKL=;ZXCVBNM,./ <\\',
        ' 1234567890-^qwertyuiop@[]asdfghjkl;:zxcvbnm,./ \\\\ !"#$%&\'() =~QWERTYUIOP`{}ASDFGHJKL+*ZXCVBNM<>? _|'], // Japanese 106
    ['`1234567890-=QWERTYUIOP[]\\ASDFGHJKL;\'ZXCVBNM,./<_ ',
        'ё1234567890-=йцукенгшщзхъ\\фывапролджэячсмитьбю.\\  Ё!"№;%:?*()_+ЙЦУКЕНГШЩЗХЪ/ФЫВАПРОЛДЖЭЯЧСМИТЬБЮ,/  ', // Russian
        '`1234567890-=;ςερτυθιοπ[]\\ασδφγηξκλ◌\'ζχψωβνμ,./<  ~!@#$%^&*()_+:◌ΕΡΤΥΘΙΟΠ{}|ΑΣΔΦΓΗΞΚΛ◌"ΖΧΨΩΒΝΜ<>?>  ', // Greek
        ';1234567890-=/\'\u05e7\u05e8\u05d0\u05d8\u05d5\u05df\u05dd\u05e4][\\\u05e9\u05d3\u05d2\u05db\u05e2\u05d9\u05d7\u05dc\u05da\u05e3,\u05d6\u05e1\u05d1\u05d4\u05e0\u05de\u05e6\u05ea\u05e5.\\  ~!@#$%^&*)(_+QWERTYUIOP}{|ASDFGHJKL:"ZXCVBNM><?|  ', // Hebrew
        '_ๅ/-ภถ\u0e38\u0e36คตจขชๆไำพะ\u0e31\u0e35รนยบลฃฟหกดเ\u0e49\u0e48าสวงผปแอ\u0e34\u0e37ทมใฝฃ  %+๑๒๓๔\u0e39฿๕๖๗๘๙๐"ฎฑธ\u0e4d\u0e4aณฯญฐ,ฅฤฆฏโฌ\u0e47\u0e4bษศซ.()ฉฮ\u0e3a\u0e4c?ฒฬฦฅ  ', // Thai Kedmanee
        '`!"/;:,.?()_+ąžertyuiopį“|asdfghjklųėzūcvbnmčšę\\  ~1234567890-=ĄŽERTYUIOPĮ”\\ASDFGHJKLŲĖZŪCVBNMČŠĘ|  ', // Lithuanian IBM
        '`1234567890-=љњертѕуиопшѓжасдфгхјклчќзџцвбнм,./ё  ~!„“’%‘&*()_+ЉЊЕРТЅУИОПШЃЖАСДФГХЈКЛЧЌЗЏЦВБНМ;:?Ё  ', // Macedonian (North Macedonia)
        '„!?№§%:.;,/–=ღჯუკენგშწზხც(ფძვთაპროლდჟჭჩყსმიტქბჰ(  “1234567890-+ღჯუკენგშწზხც)ფძვთაპროლდჟჭჩყსმიტქბჰ)  ', // Georgian
        '\u200c១២៣៤៥៦៧៨៩០-=ឆ\u17b9\u17c1រតយ\u17bb\u17b7\u17c4ផ\u17be\u17bf\\\u17b6សដថងហញកល\u17c8\u17cbឋខចវបនមអ។\u200b   \u200d!ៗ\u17ca៛\u17d0\u17cc\u17cd\u17cf\u17ce\u17d1_+ឈ\u17ba\u17c2ឬទ\u17bd\u17bc\u17b8\u17c5ភ \u17c0/\u17c3 ឌធ \u17c7 គឡ៖\u17c9ឍឃជ ពណ\u17c6,.?   ', // Khmer
        '"ຢຟໂຖ\u0eb8\u0eb9ຄຕຈຂຊ\u0ecd\u0ebbໄຳພະ\u0eb4\u0eb5ຮນຍບລ/\u0eb1ຫກດເ\u0ec9\u0ec8າສວງຜປແອ\u0eb6\u0eb7ທມໃຝ   \'1234\u0ecc\u0ebc56789  0*_+  ຣໜຽ- \\ ;.,:\u0eca\u0ecb!?%=₭(ຯx  ໆໝ$)   ', // Lao
        '`1234567890◌+љњертзуиопшђжасдфгхјклчћѕџцвбнм,.-<  ~!"#$%&/()=?*ЉЊЕРТЗУИОПШЂЖАСДФГХЈКЛЧЋЅЏЦВБНМ;:_>  ', // Serbian (Cyrillic)
        '²& "\'(- _  )=ⴰⵣⴻⵔⵜⵢⵓⵉⵄⵃⵯ$*ⵇⵙⴷⴼⴳⵀⵊⴽⵍⵎ ⵡⵅⵛⵖⴱⵏ,;:!<   1234567890°+ ⵥ ⵕⵟ      £µ ⵚⴹ       %      ?./§>  ', // Tifinagh (Basic)
        ';+ěščřžýáíé=◌qwertyuiopú)◌asdfghjklů§zxcvbnm,.-\\  ◌1234567890%◌QWERTYUIOP/(\'ASDFGHJKL"!ZXCVBNM?:_|  ', // Czech (QWERTY)
        ';+ľščťžýáíé=◌qwertyuiopúäňasdfghjklô§zxcvbnm,.-&  ◌1234567890%◌QWERTYUIOP/()ASDFGHJKL"!ZXCVBNM?:_*  ', // Slovak (QWERTY)
        'ċ1234567890-=qwertyuiopġħ#asdfghjkl;\'zxcvbnm,./ż  Ċ!"€$%^&*()_+QWERTYUIOPĠĦ~ASDFGHJKL:@ZXCVBNM<>?Ż  ', // Maltese 48-Key
        '>&é"\'(-è_çà)=\u0636\u0635\u062b\u0642\u0641\u063a\u0639\u0647\u062e\u062d\u062c\u062f\u0630\u0634\u0633\u064a\u0628\u0644\u0627\u062a\u0646\u0645\u0643\u0637\u0626\u0621\u0624\u0631 \u0649\u0629\u0648\u0632\u0638\\  <1234567890°+\u064e\u064b\u064f\u064c \u0625‘÷×\u061b}{\u0651\\ ][ \u0623\u0640،/:"~\u0652\u0650\u064d \u0622’,.\u061f|  ', // Arabic (102) AZERTY
        'ъ1234567890-=яшерт◌уиоп[]\\а◌дфгх◌кл;ьзж◌вбнм,./\\  Ъ!"№;%:?*()_+ЯШЕРТ◌УИОП{}/А◌ДФГХ◌КЛ:ЬЗЖ◌ВБНМ<>?/  ', // Russian - Mnemonic
        '՝էթփձջւևրչճ-ժքոեռտըւիօպխծշասդֆգհյկլ;՛զղցվբնմ,․/»  ՜ԷԹՓՁՋՒևՐՉՃ—ԺՔՈԵՌՏԸՒԻՕՊԽԾՇԱՍԴՖԳՀՅԿԼ։"ԶՂՑՎԲՆՄ<>՞«  ', // Armenian Phonetic
        'ч1234567890-=явертъуиопшщюасдфгхйкл;\'зьцжбнм,./ю  Ч!@№$%€§*()_+ЯВЕРТЪУИОПШЩЮАСДФГХЙКЛ:"ЗѝЦЖБНМ<>?Ю  ', // Bulgarian (Phonetic Traditional)
        '„!჻,;%:?.()-“ⴙⴎⴓⴛⴝⴒⴇⴌⴅⴘⴉⴕ/ⴞⴈⴀⴄⴍⴃⴋⴑⴐⴁⴂⴟⴠⴗⴖⴏⴆⴚⴊⴔⴜ\\  \'1234567890+=ႹႮႳႻႽႲႧႬႥႸႩႵ§ႾႨႠႤႭႣႫႱႰႡႢႱჀႷႶႯႦႺႪႴႼ/  ', // Georgian (Old Alphabets)
        '<1234567890-=qwertyuiop[]`asdfghjkl;\'zxcvbnm,./\\  >!@#$%^&*()_+QWERTYUIOP{}~ASDFGHJKL:"ZXCVBNM,.?|  ', // US English Table for IBM Arabic 238_L
        '◌1234567890◌◌◌ςερτυθιοπ◌◌◌ασδφγηξκλ◌◌ζχψωβνμ,.◌<  ◌!@#$%^&*()◌◌◌◌ΕΡΤΥΘΙΟΠ◌◌◌ΑΣΔΦΓΗΞΚΛ◌◌ΖΧΨΩΒΝΜ<>◌>  ', // Greek Polytonic
        'ᚻ      ᛮᛯᛰ0  ᚦᚹᛖᚱᛏᛇᚢᛁᛟᛈ  ◌ᚨᛊᛞᚠᚷᚺᛃᚲᛚᛜᛝᛉ   ᛒᚾᛗ᛫᛬᛭                   ᛦ        ◌ᚬᛋ   ᚼᛅᚴ         ᛘ      '], // Futhark
    ['`1234567890-.,WERTYUIOP[]\\ASDFGHJKL;\'ZXCVBNM!Q/<_ ',
        '`1234567890-.,уеишщксдзц;(ьяаожгтнвмчюйъэфхпрлб\\  ~!?+"%=:/_№ІVыУЕИШЩКСДЗЦ§)ЬЯАОЖГТНВМЧЮЙЪЭФХПРЛБ|  '], // Bulgarian (Typewriter)
    ['`1234567890-=QWERTZUIOP[]\\ASDFGHJKL;\'YXCVBNM,./<_ ',
        ']1234567890+\'qwertzuiopăîâasdfghjklşţyxcvbnm,.-<  [!"#¤%&/()=?*QWERTZUIOPĂÎÂASDFGHJKLŞŢYXCVBNM;:_>  '], // Romanian (Legacy)
    ['`1234567890/=QWERTZUIOP[]\\ASDFGHJKL;\'YXCVBNM,.-<_ ',
        '◌1234567890\'+qwertzuiopšđžasdfghjklčćyxcvbnm,.-<  ◌!"#$%&/()=?*QWERTZUIOPŠĐŽASDFGHJKLČĆYXCVBNM;:_>  ', // Standard
        'ѝ1234567890-=љњертѕуиопшѓжасдфгхјклчќзџцвбнм,./ѐ  Ѝ!„“\'%‚‘*()-+ЉЊЕРТЅУИОПШЃЖАСДФГХЈКЛЧЌЗЏЦВБНМ;:?Ѐ  '], // Macedonian (North Macedonia) - Standard
    ['`1234567890/!QWERTZUIOP[]\\ASDFGHJKL;\'YXCVBNM,.-<_ ',
        ';+ľščťžýáíé=◌qwertzuiopúäňasdfghjklô§yxcvbnm,.-&  ◌1234567890%◌QWERTZUIOP/()ASDFGHJKL"!YXCVBNM?:_*  '], // Slovak
    ['\'1234567890-=QWERTYUIOP`[\\ASDFGHJKL;/ZXCVBNM,.]<_ ',
        '◌1234567890+◌qwertyuiopüõ\'asdfghjklöäzxcvbnm,.-<  ◌!"#¤%&/()=?◌QWERTYUIOPÜÕ*ASDFGHJKLÖÄZXCVBNM;:_>  '], // Estonian
    ['`1234567890-FQGJRMVNZWXYH\\;USILDATEC\'[B]KPO!,./<_ ',
        '\u00ad1234567890-fūgjrmvnzēčžhķšusildatec◌ņbīkpoā,.ļģ  ?!«»$%/&×()_FŪGJRMVNZĒČŽHĶŠUSILDATEC◌ŅBĪKPOĀ;:ĻĢ  '], // Latvian
    ['\'1234567890[/QWERTYUIOP];\\ASDFGHJKL=`ZXCVBNM,.-<_ ',
        '՝:ձյ՛,-.«»օռժխւէրտեըիոպչջ\'ասդֆքհճկլթփզցգվբնմշղծ\'  ՜1ՁՅ349և()ՕՌԺԽՒԷՐՏԵԸԻՈՊՉՋ՞ԱՍԴՖՔՀՃԿԼԹՓԶՑԳՎԲՆՄՇՂԾ՞  '], // Armenian Eastern
    ['!1234567890-=QWERTYUIOP[]\'ASDFGHJKL;`ZXCVBNM,./\\_ ',
        '`1234567890-=qüertyuiopöğ\\asdfghjklıəzxcvbnmçş.\\  ~!"№;%:?*()_+QÜERTYUİOPÖĞ/ASDFGHJKLIƏZXCVBNMÇŞ,/  ', // Azeri Latin
        '`1234567890-=qwertyuiop[]\\asdfghjkl;\'zxcvbnm,./\\  ~1234567890_+QWERTYUIOP{}|ASDFGHJKL:"ZXCVBNM<>?|  ', // Inuktitut - Latin
        '`1234567890-=qwertyuiop[◌\\asdfghjkl;\'zxcvbnm,./\\  ~!@#$%^&*()_+QWERTYUIOP{[|ASDFGHJKL:"ZXCVBNM<>?|  '], // Inuktitut - Naqittaut
    ['\'1234567890-=QWERTYUIOP[]\\ASDFGHJKL;`ZXCVBNM,./<_ ',
        '`   ᏙᏦᏜᏋᏖᏒᏄᎿᏳᎪᎳᎡᏛᏔᏯᎤᎢᎣᏁᏕᎶᏩᎠᏍᏗᎩᎦᎯᏚᎸᎵᏨ\'ᎬᏴᏓᎥᎨᎾᏅ,.Ꮒ   ᏊᎱᏇᏧᎰᎹᏝᏡᎺ()ᎼᎽᏆᏫᏣᏏᏘᏲᎭᏱᏬᏪᏑᏤᏮᏌᏎᏐᏈᏥᎲᎫᎧᎮᏠ"ᏃᏭᏟᏞᏰᎻᎷᏢᎴᏉ   ', // Cherokee Nation
        '°1234567890-=qwertyuiop◌çàasdfghjkl;èzxcvbnm,.éù  °!"#$%?&*()_+QWERTYUIOP◌ÇÀASDFGHJKL:ÈZXCVBNM\'.ÉÙ  '], // Canadian French (Legacy)
    ['`1234567890/[QWERTYUIOP=]\\ASDFGHJKL;\'ZXCVBNM,.-<_ ',
        '½1234567890\'];ςερτυθιοπ+}#ασδφγηξκλ◌◌ζχψωβνμ,.-<  ±!"£$%&/()=?[:~ΕΡΤΥΘΙΟΠ*{@ΑΣΔΦΓΗΞΚΛ◌◌ΖΧΨΩΒΝΜ;:_>  ', // Greek (220)
        '\\1234567890\']qwertyuiop+}#asdfghjkl◌◌zxcvbnm,.-<  |!"#$%&/()=?[QWERTYUIOP*{@ASDFGHJKL◌◌ZXCVBNM;:_>  '], // Greek (220) Latin
    ['\\1234567890-[QWERTYUIOP];/ASDFGHJKL`\'ZXCVBNM,.!<_ ',
        '\'1234567890-◌qwertyuiop÷◌◌asdfghjklñçzxcvbnm,.=<  ·ª"/()¡!¿?₧+◌QWERTYUIOP×◌◌ASDFGHJKLÑÇZXCVBNM;:%>  '], // Spanish Variation
    ['0123456789`-=QWERTYUIOP[]\\ASDFGHJKL;\'ZXCVBNM,./<_ ',
        'í123456789öüóqwertyuiopőúűasdfghjkléázxcvbnm,.-í  Í\'"+!%/=()ÖÜÓQWERTYUIOPŐÚŰASDFGHJKLÉÁZXCVBNM?:_Í  '], // Hungarian 101-key
    ['`1234567890=/QWERTZUIOP[]\\ASDFGHJKL;\'YXCVBNM,.-<_ ',
        '◌1234567890+\'qwertzuiopżśóasdfghjklłąyxcvbnm,.-<  ◌!"#¤%&/()=?*QWERTZUIOPńćźASDFGHJKLŁęYXCVBNM;:_>  '], // Polish (214)
    ['!1234567890-=QWERTYUIOP[]\\ASDFGHJKL;`ZXCVBNM,./<_ ',
        '#1234567890-=püşudbmyohxj gısarnəlicğçfvtkeqzö.   ~!"№;%:?*()_+PÜŞUDBMYOHXJ GISARNƏLİCĞÇFVTKEQZÖ,   ', // Azerbaijani (Standard)
        ' ᱑᱒᱓᱔᱕᱖᱗᱘᱙᱐    ᱟ  ᱵᱦᱜᱫᱡᱰᱹ ᱳᱮᱚᱤᱩᱯᱨᱠᱛᱪᱴᱷᱸᱢᱱᱣᱞᱥ,.ᱭ   ᱻ          ᱼ       ᱝ   ᱲᱧ          ᱺ ᱽ ᱬ ᱶ  ᱿᱾    '], // Ol Chiki
    ['`1234567890/=QWERTYUIOP[]\\ASDFGHJKL;\'ZXCVBNM,.-<_ ',
        'ю1234567890-=чшертъуиопящьасдфгхйкл;\'зжцвбнм,./ѝ  Ю!@№$%€§*()–+ЧШЕРТЪУИОПЯЩѝАСДФГХЙКЛ:"ЗЖЦВБНМ„“?Ѝ  ', // Bulgarian (Phonetic)
        '½1234567890\'+·ςερτυθιοπ[]²ασδφγηξκλ◌’ζχψωβνμ,.-§  ±!"£$%¬/()=°*―¦ΕΡΤΥΘΙΟΠ«»³ΑΣΔΦΓΗΞΚΛ◌‘ΖΧΨΩΒΝΜ;:_©  ', // Greek (319)
        '\\1234567890\'+qwertyuiop[]◌asdfghjkl◌◌zxcvbnm,.-<  |!"#$%&/()=?*QWERTYUIOP{}@ASDFGHJKL◌◌ZXCVBNM;:_>  '], // Greek (319) Latin
    ['\\1234567890=[QWERTYUIOP];/ASDFGHJKL`\'ZXCVBNM,.-<_ ',
        '`!-/;:,.=()?xąžertyuiopįwqasdšghjklųėzūcvbnmčfę<  ~1234567890+XĄŽERTYUIOPĮWQASDŠGHJKLŲĖZŪCVBNMČFĘ>  '], // Lithuanian Standard
    ['`[]/PFMLJ4321;QBYURSO.65=\\-KCDTHEAZ87\'XGVWNI,09<_ ',
        '`[]/pfmlj4321;qbyurso.65=\\-kcdtheaz87\'xgvwni,09\\  ~{}?PFMLJ$#@!:QBYURSO>^%+|_KCDTHEAZ*&"XGVWNI<)(|  '], // United States-Dvorak for left hand
    ['`1234JLMFP/[]56Q.ORSUYB;=\\78ZAEHTDCK-90X,INWVG\'<_ ',
        '`1234jlmfp/[]56q.orsuyb;=\\78zaehtdck-90x,inwvg\'\\  ~!@#$JLMFP?{}%^Q>ORSUYB:+|&*ZAEHTDCK_()X<INWVG"|  '], // United States-Dvorak for right hand
    ['!1234567890-=QWERTYUIOP[]\'ASDFGHJKL;`ZXCVBNM,./<_ ',
        ' 1234567890-=            \u0305         :\'       ,.·   ~!@#$%^&*()_+          []\\         ;"       <>/   '], // Gothic
];

const layouts=LAYOUTS.flatMap(([keys,...typed]) => {
    const codes=Array.from(keys,key => OEM[key] ?? key.charCodeAt(0));
    return typed.map(text => ({codes,typed:[text.slice(0,PLACES.length),text.slice(PLACES.length)]}));
});
const letter=text => /^[a-z]$/i.test(text);

// mac: Option types symbols there, so what is typed with it does not tell the layout.
export function createKeyboard(mac=false) {
    // What each place was seen to type, without and with Shift, and the virtual key of every key that is down.
    let seen=[new Map(),new Map()], layout=layouts[0], afterDead=false;
    const down=new Map();

    function choose() {
        let most=-1;
        for (const one of layouts) {
            let same=0;
            for (const level of [0,1]) for (const [place,text] of seen[level]) same+=one.typed[level][place]===text;
            if (same>most) { most=same; layout=one; }
        }
    }
    function learn(place,level,text) {
        const before=seen[level].get(place), restart=() => { seen=[new Map(),new Map()]; seen[level].set(place,text); choose(); };
        if (before===text) return;
        // getLayoutMap names a dead key by its accent. Any other change means that the player changed the layout.
        if (before && text==='◌' && /[\p{Sk}\p{M}~"']/u.test(before)) return;
        if (before) return restart();
        seen[level].set(place,text);
        choose();
        // So does a letter that belongs to another layout, or to another script.
        if (/\p{L}/u.test(text) && layout.typed[level][place]!==text &&
            (!/\p{Script=Latin}/u.test(text) || layouts.some(one => one.typed[level][place]===text))) restart();
    }
    // A layout that is not in the table still has its Latin letters.
    const code=(place,level,text) => letter(text) && layout.typed[level][place]!==text ? text.toUpperCase().charCodeAt(0) : layout.codes[place];
    const at=(place,otherwise='') => code(place,0,seen[0].get(place) ?? otherwise);

    function find(event) {
        const place=PLACES.indexOf(event.code), pressed=event.type==='keydown', dead=afterDead;
        if (place<0) {
            const fixed=FIXED[event.code] ?? 0;
            if (pressed && (fixed<16 || fixed>20)) afterDead=false;
            return fixed;
        }
        const text=event.key==='Dead' ? '◌' : event.key, altGr=event.getModifierState('AltGraph');
        if (pressed) afterDead=text==='◌';
        // AltGr types other characters, and the key after a dead key has the accent of that one.
        if (text.length!==1 || altGr || (event.altKey && (mac || event.ctrlKey)) || dead) {
            const base=dead ? text.normalize('NFD')[0].toLowerCase() : text.toLowerCase();
            return at(place,!altGr && letter(base) ? base : '');
        }
        // With Caps Lock, only the case of a letter tells whether it is the shifted one.
        const caps=event.getModifierState('CapsLock'), lower=text.toLowerCase();
        if (caps && lower===text.toUpperCase()) return at(place);
        const level=+(caps ? text!==lower : event.shiftKey);
        if (pressed) learn(place,level,text);
        return code(place,level,text);
    }

    return {
        // The virtual key of a keyboard event, or 0 for a key the game does not know. A key keeps the one it was
        // pressed with until it is released, whatever Shift or the layout do meanwhile.
        key(event) {
            const pressed=event.type==='keydown', held=down.get(event.code);
            const found=held && (!pressed || event.repeat) ? held : find(event);
            if (!pressed) down.delete(event.code);
            else if (found) down.set(event.code,found);
            return found;
        },
        release() { down.clear(); },
        // The virtual keys that are down. Both Shift keys have the same one.
        get held() { return [...new Set(down.values())]; },
        // The virtual key at each scan code. A key that is down has the one that the game got for it.
        get codes() {
            const codes=Array(128).fill(0);
            SCANS.forEach((scan,place) => { codes[scan]=down.get(PLACES[place]) ?? at(place); });
            return codes;
        },
        // What navigator.keyboard.getLayoutMap returned. It can be another of the player's layouts than the one in
        // use, so what the keys really type counts more.
        know(map) {
            if (seen[0].size || seen[1].size) return;
            PLACES.forEach((name,place) => { if (map.get(name)?.length===1) seen[0].set(place,map.get(name)); });
            choose();
        }
    };
}
