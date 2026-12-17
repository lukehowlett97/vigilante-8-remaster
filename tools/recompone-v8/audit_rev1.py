"""Offline diagnostic only. Writes candidate metadata, never patches code."""
import argparse
import hashlib
from bisect import bisect_left
import csv
import json
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

from prepare_loose_media import DataTrack, parse_cue, catalog_files

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from dll_preproc import reloc

MAIN, DLL = 0x80010000, 0x80100000
REG = 'zero at v0 v1 a0 a1 a2 a3 t0 t1 t2 t3 t4 t5 t6 t7 s0 s1 s2 s3 s4 s5 s6 s7 t8 t9 k0 k1 gp sp fp ra'.split()
R = dict(zip('sll srl sra sllv srlv srav jr jalr syscall break mfhi mthi mflo mtlo mult multu div divu add addu sub subu and or xor nor slt sltu'.split(),
             [0,2,3,4,6,7,8,9,12,13,16,17,18,19,24,25,26,27,32,33,34,35,36,37,38,39,42,43]))
I = dict(zip('beq bne blez bgtz addi addiu slti sltiu andi ori xori lui lb lh lwl lw lbu lhu lwr sb sh swl sw swr'.split(),
             [4,5,6,7,8,9,10,11,12,13,14,15,32,33,34,35,36,37,38,40,41,42,43,46]))


def token(w):
    # Keep registers, shifts and R-type operations. Ignore addresses/immediates.
    op = w >> 26
    if op in (2, 3):
        return op << 26
    if not op:
        if w & 63 in (33, 37) and not (w >> 16 & 31):
            return w | 37
        return w
    if op in (9, 13) and not (w >> 21 & 31):
        return (9 << 26) | (w & 0x1f0000)
    return w & 0xffff0000


def parse(m, operands):
    a = re.split('[,()]', operands)
    def reg(i):
        return REG.index(a[i])
    if m == 'nop':
        return 0
    if m in ('move', 'clear'):
        return (reg(0)<<11) | ((reg(1) if m == 'move' else 0)<<21) | 37
    if m == 'li':
        return (9<<26) | (reg(0)<<16)
    if m in ('j','jal'):
        return (2 if m == 'j' else 3)<<26
    if m in ('bltz','bgez'):
        return (1<<26) | reg(0)<<21 | (m == 'bgez')<<16
    if m in I:
        op = I[m]
        if op >= 32:
            s,t = reg(2),reg(0)
        elif op < 8:
            s,t = reg(0),reg(1) if op < 6 else 0
        else:
            s,t = reg(1) if op != 15 else 0,reg(0)
        return token(op<<26 | s<<21 | t<<16)
    if m in R:
        fn = R[m]
        s=t=d=h=0
        if fn < 4:
            d,t,h = reg(0),reg(1),int(a[2],0)
        elif fn < 8:
            d,t,s = reg(0),reg(1),reg(2)
        elif fn in (8,9,17,19):
            s = reg(len(a)-1)
            d = (reg(0) if len(a)>1 else 31) if fn == 9 else 0
        elif fn in (16,18):
            d = reg(0)
        elif fn in (24,25,26,27):
            s,t = reg(len(a)-2),reg(len(a)-1)
        elif fn >= 32:
            d,s,t = reg(0),reg(1),reg(2)
        else:
            return None
        return token(s<<21 | t<<16 | d<<11 | h<<6 | fn)


def words(data,base):
    return {base+i*4:w for i,(w,) in enumerate(struct.iter_unpack('<I',data))}


def anchors(old,new,n=10):
    def index(table):
        seen = {}
        window = []
        prev = None
        for pc in sorted(table):
            if pc-4 != prev:
                window.clear()
            prev = pc
            window.append(table[pc])
            if len(window)>n:
                window.pop(0)
            if len(window)==n:
                key = tuple(window)
                seen[key] = None if key in seen else pc
        return seen
    x,y = index(old),index(new)
    hits = defaultdict(set)
    for k,end in x.items():
        dest = y.get(k)
        if end and dest:
            for i in range(n):
                hits[end-4*i].add(dest-end)
    return {pc:next(iter(v)) for pc,v in hits.items() if len(v)==1}


def fmt(x):
    return f'{x:08X}' if x is not None else ''


def write(name,header,rows):
    with (out/name).open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(header.split())
        writer.writerows(rows)


parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('cue',type=Path)
parser.add_argument('--generated',type=Path,default=ROOT/'reference/generated')
args=parser.parse_args()
out=args.generated/'audit'
out.mkdir(parents=True,exist_ok=True)
cfg=json.loads((args.generated/'v8.recompone.json').read_text())
disc=DataTrack(parse_cue(args.cue)[0]['file'])
files={i['path']:i for i in catalog_files(disc)[1]}

def read(name):
    item=files[name]
    return disc.read_extent(item['lba'],item['size'])

boot=read('SLUS_005.10')
if hashlib.sha256(boot).hexdigest() != '48feba840d7e16e134bd0a12d6d50a29c7febc29023e2a02840c3a583b190e60':
    raise SystemExit('Expected the verified SLUS_005.10 Rev 1 executable')
main=words(boot[2048:],MAIN)
print('header entry, load, size',*[fmt(struct.unpack_from('<I',boot,i)[0]) for i in (16,24,28)],
      'trailing zero bytes',len(boot)-len(boot.rstrip(b'\0')))
old={}
calls={}
exports=set()
for file in sorted((ROOT/'analysis/SLUS_005.10/mips').glob('8*.s')):
    exports.add(int(file.stem,16))
    for p,m,a in re.findall(r'^(8\w{7}):\s+_?(\w+)[ \t]*(.*)$',file.read_text(),re.M):
        pc=int(p,16)
        if m=='jal' and a.startswith('0x'):
            calls[pc]=int(a,16)
        try:
            t=parse(m,a)
        except (ValueError,IndexError):
            continue
        if t is not None:
            old[pc]=t
new={pc:token(w) for pc,w in main.items()}
hits=anchors(old,new)
print('main',len(old),'parsed',len(hits),'anchored',Counter(hits.values()).most_common(15))
votes=defaultdict(Counter)
for pc,target in calls.items():
    if pc in hits:
        votes[target][0x80000000 | ((main[pc+hits[pc]] & 0x3ffffff)<<2)] += 1
print('anchored JALs',sum(pc in hits for pc in calls),len(calls))
tables={'main':(old,new,hits)}
overlays=[]
for item in cfg['overlays']:
    name=item['name']
    raw=bytearray(read(item['file'].replace('\\','/').upper()))
    reloc(raw,DLL)
    reference=(ROOT/'analysis/dll_pre'/f'{name}.bin').read_bytes()
    a=words(reference,DLL)
    b=words(raw[:struct.unpack_from('<I',raw)[0]],DLL)
    # Historical preprocessor omitted 32-bit overflow on local J/JAL.
    fixed={p:w-0x20000000 for p,w in a.items() if w>>16 in (0x2804,0x2c04) and (w&65535)*4<len(reference)}
    a.update(fixed)
    x={p:token(w) for p,w in a.items()}
    y={p:token(w) for p,w in b.items()}
    h=anchors(x,y)
    tables[name]=(x,y,h)
    print(name,len(a)*4,len(b)*4,fmt(a[DLL+4]),fmt(b[DLL+4]),'legacy',len(fixed),'normdiff',sum(w!=y.get(p) for p,w in x.items()),'changed',sum(w!=b.get(p) for p,w in a.items()),'anchors',Counter(h.values()).most_common(4))
    overlays.append([name,len(a)*4,len(b)*4,fmt(a[DLL+4]),fmt(b[DLL+4]),len(fixed),
                     sum(w!=y.get(p) for p,w in x.items()),len(h),sum(d!=0 for d in h.values())])
    for p,d in h.items():
        if a[p]>>26==3:
            target=0x80000000 | ((a[p]&0x3ffffff)<<2)
            if MAIN<=target<0x80060000:
                votes[target][0x80000000 | ((b[p+d]&0x3ffffff)<<2)] += 1
disc.close()
write('overlays.csv','name old_size new_size old_entry new_entry legacy_jump_candidates normalized_differences anchored shifted',overlays)
print('target votes',len(votes),'conflicts',sum(len(v)>1 for v in votes.values()))

keys={k:sorted(t[2]) for k,t in tables.items()}


# Additional checks on indirect callback addresses missed by direct calls.
# These are review hypotheses for the pinned disc, never automatic rewrite rules.
def address_pair(p):
    hi,lo=main[p],main[p+4]
    assert hi>>26==15 and lo>>26 in (9,35) and (hi&0x1f0000)>>16==(lo>>21)&31
    return ((hi&65535)<<16) + ((lo&65535)^32768)-32768


joint_tables=[p for p,w in main.items() if w==2 and
              [main.get(p+i*8) for i in range(6)]==[2,0,17,7,10,13]]
assert len(joint_tables)==1
joint=joint_tables[0]
indirect={p:(main[joint+8*i+4],'joint-table') for i,p in enumerate(
          [0x80031864,0x80031fa0,0x8003302c,0x800336fc,0x80034920,0x8003565c])}
special=address_pair(0x8003d1f0+hits[0x8003d1f0])
indirect[0x8003607c]=(main[special+12*4],'special-slot12')
child=main[special+9*4]
assert main[address_pair(child+40)+5*4]==child+0x20c and main[child+0x218]==0xac400060
indirect[0x800378d0]=(child,'event5')
indirect[0x8002b98c]=(address_pair(0x8002bca8+hits[0x8002bca8]),'stored-pointer')
vehicle=[p for p,w in main.items() if w==0x27bdffe8 and main.get(p+36)==0xae020064 and
         main.get(p+64)==0xae020058 and main.get(p+60)==(3<<26 | ((0x80021cf8>>2)&0x3ffffff))]
assert len(vehicle)==1
indirect[0x80021e5c]=(vehicle[0],'vehicle-shape')
print('table candidates',fmt(joint),fmt(special),'heap',fmt(address_pair(0x80046180)),
      'RNG',fmt(address_pair(0x80017208)))
gap=range(0x80022de0,0x80023ddc,4)
prologues=[p for p in gap if main[p]>>16==0x27bd and main[p]&32768]
print('gap bytes',len(gap)*4,'calls',sum(main[p]>>26==3 for p in gap),
      'returns',sum(main[p]==0x03e00008 for p in gap),'frames',list(map(fmt,prologues)),
      'early pointers',sum(main[p] in prologues for p in range(MAIN,MAIN+0x40,4)))


def candidate(k,p):
    x,y,h=tables[k]
    v=votes.get(p,{}) if k=='main' else {}
    pos=bisect_left(keys[k],p)
    before=keys[k][pos-1] if pos else None
    after=keys[k][pos] if pos<len(keys[k]) else None
    direct=p in h and all(h.get(q)==h[p] for q in range(p,p+16,4))
    delta=h[p] if direct else None
    if len(v)>1 or (direct and v and p+delta not in v):
        return None,'conflict'
    if direct:
        return p+delta,'both' if v else 'fingerprint'
    if v:
        return next(iter(v)),'call'
    if k=='main' and p in indirect:
        return indirect[p]
    if before and after and after-before<=512 and h[before]==h[after]:
        return p+h[before],'bracket'
    return None,'unknown'


maps={}
rows=[]
for k,(x,y,h) in tables.items():
    path=args.generated/'function-maps'/('SLUS_005.10.json' if k=='main' else k+'.json')
    maps[k]={int(f['address'],16):f for f in json.loads(path.read_text())['functions']}
    counts=Counter()
    for p,f in maps[k].items():
        q,status=candidate(k,p)
        counts[status]+=1
        offsets={h[i] for i in range(p,p+f['size'],4) if i in h}
        rows.append([k,fmt(p),f['size'],fmt(q),status,len(offsets),sum(votes.get(p,{}).values()) if k=='main' else '',f['name']])
    print(k,len(maps[k]),counts)
write('functions.csv','module old old_size candidate evidence distinct_body_offsets call_votes symbol',rows)
print('Ghidra exports',Counter(candidate('main',p)[1] for p in exports))
print('multi-offset bodies',Counter(row[0] for row in rows if row[5]>1))
print('call validation',Counter(candidate('main',p)[1] for p in votes))
write('calls.csv','target candidate votes',[(fmt(p),fmt(q),n) for p,v in sorted(votes.items()) for q,n in v.items()])
patches=[]
for patch in cfg['patches']:
    k,p=patch['overlay'],int(patch['address'],16)
    q,status=candidate(k,p)
    patches.append([k,fmt(p),fmt(q),status,patch['mode'],patch['target'].split('.')[-1]])
write('patches.csv','module old candidate evidence mode method',patches)
print('patches',Counter((r[0],r[3]) for r in patches))
strings=[]
for line in (ROOT/'analysis/SLUS_005.10/strings.txt').read_text().splitlines():
    p,_,s=line.partition('\t')
    if len(s)<8 or not s.isascii() or '\\' in s:
        continue
    needle=s.encode()+b'\0'
    if boot[2048:].count(needle)==1:
        q=MAIN+boot.index(needle,2048)-2048
        strings.append([p,fmt(q),q-int(p,16)])
write('strings.csv','old candidate delta',strings)
print('strings',len(strings),Counter(r[2] for r in strings).most_common(10))
sites=[]
for folder in ('tools/recompone-reference/RecompOne.Runtime','tools/recompone-reference/RecompOne.Recompiler','tools/recompone-v8'):
    for path in sorted((ROOT/folder).rglob('*')):
        if path.suffix not in ('.cs','.py') or any(part in ('bin','obj') for part in path.parts) or path.name.startswith(('V82','audit_rev1')):
            continue
        for line_no,line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(),1):
            for value in re.findall(r'(?i)(?:0x|FUN_|LAB_|L|func_)(80[01][a-f0-9]{5})(?![a-f0-9])',line):
                p=int(value,16)
                if p<MAIN:
                    continue
                q,status=candidate('main',p) if p in maps['main'] else (None,'context')
                sites.append([str(path.relative_to(ROOT)),line_no,fmt(p),fmt(q),status])
write('literals.csv','path line address candidate evidence',sites)
print('literal review',len(sites),len(set(r[2] for r in sites)))

# Compare longer windows without feeding their results into candidate selection.
long_hits=anchors(old,new,16)
shared=hits.keys() & long_hits.keys()
print('16-word test',len(long_hits),'shared',len(shared),'disagree',
      sum(hits[p]!=long_hits[p] for p in shared))
print('unique patch sites',Counter(r[3] for r in set(tuple(r[:4]) for r in patches)))
print('moved patches',sum(r[1]!=r[2] for r in patches))
print('unresolved main cases',sum(r[0]=='main' and r[4]=='unknown' and r[-1].startswith('caseD') for r in rows))
