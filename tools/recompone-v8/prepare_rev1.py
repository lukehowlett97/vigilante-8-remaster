"""Generate an isolated PS1 USA Rev 1 build tree. Never edit the base profile."""
import argparse
import csv
import json
import re
import runpy
import shutil
import struct
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / 'build-rev1'
GEN = OUT / 'reference/generated'
TOOLS = OUT / 'tools/recompone-reference'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2) + '\n', encoding='utf8')


def gp_offsets(a):
    # Take only actual GP-relative loads, stores and address constructions.
    votes = defaultdict(Counter)
    for f in (ROOT / 'analysis/SLUS_005.10/mips').glob('8*.s'):
        for line in f.read_text().splitlines()[1:]:
            m = re.search(r'(0x[0-9a-f]+)\(gp\)|gp,(0x[0-9a-f]+)', line)
            if not m:
                continue
            pc = int(line[:8], 16)
            if pc in a['hits']:
                w = a['main'][pc + a['hits'][pc]]
                if (w >> 21) & 31 == 28 and w >> 26 in (9,32,33,35,36,37,40,41,43):
                    votes[int(m[1] or m[2], 16)][w & 65535] += 1
    return {p: next(iter(c)) for p,c in votes.items() if len(c)==1}


def control(w):
    return w >> 26 in (1,2,3,4,5,6,7) or (w >> 26 == 0 and w & 63 in (8,9))


def extent(image, start, end):
    # Keep delay slots and extend through forward branch targets. J/JAL
    # targets outside the extent are handled by RecompOne's dispatcher.
    limit = next(reversed(image)) + 4
    end = min(limit, end)
    pc = start
    while pc < end:
        w = image[pc]
        if control(w):
            end = max(end, pc + 8)
            if w >> 26 in (1,4,5,6,7):
                target = pc + 4 + 4 * (((w & 65535) ^ 32768) - 32768)
                if pc < target < start + 0x3000 and target < limit:
                    end = max(end, target + 4)
        # A forward branch may land on the first instruction of a block.
        # Include its continuation through the next unconditional transfer.
        if pc+4 == end and end < limit and end-start < 0x3000:
            prev = image.get(pc-4,0)
            terminal = (prev>>26==2 or (prev>>26==0 and prev&63==8)
                        or prev>>16==0x1000)
            if not terminal:
                end += 4
        pc += 4
    require(end <= limit and end > start, f'bad extent {start:X}')
    return end


def make_map(a, name, image, patches):
    old = a['maps'][name]
    anchors = a['tables'][name][2]
    starts = {}
    stops = {}
    for p,f in old.items():
        q, kind = a['candidate'](name, p)
        if q is None or q not in image:
            continue
        if kind == 'bracket':
            # Only retain interpolated entries supported by local instructions.
            tokens, local, _ = a['tables'][name]
            evidence = [local.get(q+i)==tokens[p+i] for i in range(0,min(32,f['size']),4)
                        if p+i in tokens]
            if len(evidence)<2 or not all(evidence):
                continue
        if q in starts and kind != 'call':
            continue
        end = p + f['size']
        # The previous last instruction is often a return delay slot.
        delta = anchors.get(end-4, q-p)
        size = end + delta - q
        if size <= 0 or abs(size-f['size'])>0x400:
            size = f['size']
        starts[q] = f['name']
        stops[q] = q + size

    if name == 'main':
        require(starts[0x80011768]=='start' and stops[0x80011768]==0x800117a0,
                'startup loop or delay slot split')
        lo, hi = 0x80011768, 0x800578ec
        # Discover indirect callbacks in gaps in Ghidra's original inventory.
        # Require a stack frame and a return address save, or an actual pointer.
        pointers = set(image.values())
        for q in range(lo, hi, 4):
            w = image[q]
            if w >> 16 == 0x27bd and w & 0x8000 and not control(image[q-4]):
                if q in pointers or any(image.get(q+i,0)>>16 == 0xafbf for i in range(4,64,4)):
                    starts.setdefault(q, f'frame_{q:08X}')
            if w >> 26 == 3:
                dest = 0x80000000 | ((w & 0x3ffffff)<<2)
                if lo <= dest < hi:
                    starts.setdefault(dest, f'call_{dest:08X}')
        # Recover short leaf callbacks assigned directly to object +64.
        # Require LUI/ADDIU into A0 and an unmodified store in the branch
        # delay slot, plus a preceding return and a local JR RA.
        for pc, w in image.items():
            if (w != 0xaca40064 or image.get(pc-24,0)>>16 != 0x3c02
                    or image.get(pc-20,0)>>16 != 0x2444
                    or [image.get(pc-i) for i in (16,12,8,4)] !=
                    [0x8ca30000, 0, 0x30620010, 0x10400003]):
                continue
            target = ((image[pc-24] & 65535)<<16) + ((image[pc-20]&65535)^32768) - 32768
            require(lo <= target < hi and image[target-8] == 0x03e00008
                    and any(image[target+i] == 0x03e00008 for i in range(0,64,4)),
                    'unexpected object callback boundary')
            starts.setdefault(target, f'callback_{target:08X}')
        # Name/callback pairs precede the string data. Terminate at the
        # first non-pointer pair, never treating strings as function starts.
        for slot in range(a['MAIN'],lo,8):
            label, fn = image[slot], image[slot+4]
            if not (a['MAIN'] <= label < 0x80067000 and lo<=fn<hi and fn%4==0):
                break
            starts.setdefault(fn, f'factory_{fn:08X}')
        # VSyncCallback's argument is constructed in the JAL delay slot.
        vsync = next(q for q,n in starts.items() if n=='VSyncCallback')
        for pc in range(lo,hi,4):
            if image[pc] != (0x0c000000 | ((vsync>>2)&0x3ffffff)):
                continue
            arg = image[pc+4]
            if arg>>16==0x2484 and image[pc-4]==0x3c048001:
                callback = lo - (lo&65535) + (arg&65535)
                starts.setdefault(callback, f'vblank_{callback:08X}')
        require(0x80011d80 in starts, 'VBlank callback missing')
        # Startup ends in a tail jump, not JAL.
        main_pc = 0x80000000 | ((image[0x80011798] & 0x3ffffff)<<2)
        starts.setdefault(main_pc, 'boot_main')
    else:
        hi = next(reversed(image)) + 4
        entry = image[0x80100004]
        require(entry in image, f'{name} missing entry')
        starts.setdefault(entry, f'entry_{entry:08X}')
        if name == 'SHELL':
            # An inferred span can hide a second function after JR RA and
            # its delay slot. Only add directly called entries with a frame.
            for w in image.values():
                if w >> 26 != 3:
                    continue
                target = 0x80000000 | ((w & 0x3ffffff)<<2)
                if (image.get(target-8) == 0x03e00008
                        and image.get(target, 0) & 0xffff8000 == 0x27bd8000
                        and any(image.get(target+i, 0)>>16 == 0xafbf
                                for i in range(4, 64, 4))):
                    starts.setdefault(target, f'local_{target:08X}')
        elif name != 'LOAD':
            # Terrain headers contain a short entry stub followed by data.
            # A broad inferred span hides nested callees from DiscoverCalls.
            # Register local JALs explicitly after checking the linked target.
            for w in image.values():
                if w >> 26 != 3:
                    continue
                target = 0x80000000 | ((w & 0x3ffffff)<<2)
                if target in image and target not in starts:
                    require(image[target]>>16 == 0x27bd and image[target]&0x8000,
                            f'{name} unverified local callee {target:X}')
                    starts[target] = f'local_{target:08X}'

    # Some SDK patches are on subroutines discovered only from local JALs.
    for patch in patches:
        if patch["overlay"] == name:
            pc = int(patch["address"],16)
            if pc not in starts and (0x0c000000 | ((pc >> 2) & 0x3ffffff)) in image.values():
                starts[pc] = f"callee_{pc:08X}"
    ordered = sorted(starts)
    result = []
    for q,nxt in zip(ordered, ordered[1:]+[hi]):
        end = extent(image, q, stops.get(q,nxt))
        result.append(dict(address=f'0x{q:08X}', name=starts[q], size=end-q))
    for patch in patches:
        if patch['overlay']==name:
            pc = int(patch['address'],16)
            require(pc in starts and not control(image.get(pc-4,0)), f'bad patch {name} {pc:X}')
    return result


def overlay_stores(raw, image, name):
    """Match relocated LUI/ADDIU pairs published to heap objects."""
    pos = struct.unpack_from('<I',raw)[0]
    entries = set()
    while pos < len(raw):
        entry = struct.unpack_from('<I',raw,pos)[0]
        if entry == 0xffffffff:
            break
        entries.add(entry)
        pos += 8 if entry & 3 == 1 else 4
    for pc,word in image.items():
        # Pool setup embeds A0 on every child at +78. The main program
        # returns children to that list outside the arena memory wrapper.
        if name == 'OILFIELD' and word == 0x3c048010 and image.get(pc+4,0)>>16 == 0x2484:
            off = pc - 0x80100000
            pool = 0x80100000 + (image[pc+4] & 65535)
            if pool != max(image):
                continue
            require(off+1 in entries and off+6 in entries
                    and image[pc+20] == 0x24020080 and image[pc+24] == 0x24060012
                    and image[pc+28] == 0x240700a0 and image[pc+32] == 0x0c010506
                    and image[pc+36] == 0xafa20010, 'unverified Oil Fields pool setup')
            yield dict(overlay=name,address=f'{pc+8:08X}',mode='inline',
                       target='RecompOne.Runtime.Sdk.Rev1Overlay.ResolvePoolHead')
        if word != 0xae02005c or image.get(pc-8) != 0x3c028010:
            continue
        lo = image[pc-4]
        if lo>>16 != 0x2442:
            continue
        offset = pc - 0x80100000
        # Both halves must belong to the DLL relocation table. Require
        # a single retail box record followed by the terminator.
        shape = 0x80100000 + (lo & 65535)
        require(offset-8+1 in entries and offset-4+2 in entries
                and image[shape]==1 and image[shape+28]&65535==0,
                f'unverified {name} shape at {pc:X}')
        yield dict(overlay=name,address=f'{pc:08X}',mode='inline',
                   target='RecompOne.Runtime.Sdk.Rev1Overlay.ResolveCollisionShape')


def generate(cue):
    GEN.mkdir(parents=True,exist_ok=True)
    subprocess.run([sys.executable,str(HERE/'prepare_reference.py'),'--skip-dreamland',
                    '--cue',str(cue),'--output',str(GEN)],check=True)
    sys.argv = ['audit_rev1.py',str(cue),'--generated',str(GEN)]
    a = runpy.run_path(str(HERE/'audit_rev1.py'),run_name='__main__')
    cfg = a['cfg']
    gp = gp_offsets(a)
    for p in (0x168,0x6a4,0x6a8,0x6ac,0x6bc,0x7d0,0x7d4):
        require(p in gp, f'unresolved GP offset {p:X}')
    require(len(cfg['patches'])==96, 'upstream patch inventory changed')
    # The ground wedge and far panorama are separate from the object BSP.
    require(0x60c in gp and 0x6d8 in gp, 'missing display globals')
    for address, owner, scope in [('800290B4', 'Rev1Overlay', 'Ground'),
                                  ('800289D8', 'Rev1Overlay', 'TerrainLod'),
                                  ('80029750', 'Rev1Overlay', 'Sky')]:
        for mode, prefix in [('pre', 'Begin'), ('post', 'End')]:
            cfg['patches'].append(dict(overlay='main', address=address, mode=mode,
                target=f'RecompOne.Runtime.Sdk.{owner}.{prefix}{scope}'))
    # The Quest-only post-load poll calls the generic menu pad reader.
    # Give the outer wrapper a single host presentation per iteration.
    wait = [p for p in cfg['patches'] if p['overlay'] == 'main' and
            int(p['address'], 16) == 0x800126f0 and p['mode'] == 'pre']
    require(len(wait) == 1 and wait[0]['target'].endswith('.TraceMenuPad'),
            'unexpected Quest wait hook')
    wait[0]['target'] = 'RecompOne.Runtime.Sdk.V8Compat.PollQuestContinue'
    for patch in cfg['patches']:
        k,p = patch['overlay'],int(patch['address'],16)
        q,kind = a['candidate'](k,p)
        require(q and kind not in ('unknown','bracket','conflict'),f'unresolved {patch}')
        if kind in ('both','fingerprint'):
            long = a['long_hits'] if k=='main' else a['tables'][k][2]
            require(long.get(p,q-p)==q-p, f'fingerprint disagreement {p:X}')
        patch['address']=f'{q:08X}'
    # Stock PS1 lane. Do not write an N64 selector record into SHELL.
    cfg['patches'] = [p for p in cfg['patches'] if p['target'].split('.')[-1]
                      not in ('BeginNativeLocationSelector','EndNativeLocationSelector',
                              'FinishNativeLocationLaunch')]
    stores = []
    disc = a['DataTrack'](a['parse_cue'](cue)[0]['file'])
    try:
        for k in a['maps']:
            if k=='main':
                image = a['main']
            else:
                item = next(i for i in cfg['overlays'] if i['name']==k)
                entry = a['files'][item['file'].replace('\\','/').upper()]
                raw = bytearray(disc.read_extent(entry['lba'],entry['size']))
                a['reloc'](raw,a['DLL'])
                image = a['words'](raw[:struct.unpack_from('<I',raw)[0]],a['DLL'])
            if k in ('OILFIELD','CASNOCTY'):
                stores.extend(overlay_stores(raw,image,k))
            if k == 'SHELL':
                shell = image
            filename = 'SLUS_005.10' if k=='main' else k
            functions = make_map(a,k,image,cfg['patches'])
            dump(GEN/'function-maps'/f'{filename}.json',dict(functions=functions))
            print(k,len(functions))
    finally:
        disc.close()
    require(Counter(p['target'].split('.')[-1] for p in stores) ==
            Counter(ResolveCollisionShape=3, ResolvePoolHead=1), 'unexpected arena stores')
    cfg['patches'].extend(stores)
    dump(GEN/'v8.recompone.json',cfg)
    # Resolve runtime constants only in an isolated copy of the toolchain.
    # No global address substitution in shared code or other games.
    shutil.copytree(ROOT/'tools/recompone-reference',TOOLS,dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('obj','bin','.git'))
    shutil.copyfile(ROOT/'NuGet.Config',OUT/'NuGet.Config')
    sdk = TOOLS/'RecompOne.Runtime/sdk'
    shutil.copyfile(HERE/'Rev1Overlay.cs',sdk/'Rev1Overlay.cs')
    compiler = TOOLS/'RecompOne.Recompiler/Analysis/JumpTableAnalyzer.cs'
    # Find the unique call followed by the native Cross test and back edge.
    poll = int(wait[0]['address'], 16)
    jal = 0x0c000000 | ((poll >> 2) & 0x3ffffff)
    calls = [pc for pc,w in a['main'].items() if w == jal and
             [a['main'].get(pc+i) for i in (4,8,12,16,20)] ==
             [0, 0x8f820000 | gp[0x62c], 0, 0x30420040, 0x1040fffa]]
    require(len(calls) == 1, 'unverified Quest input loop')
    addresses = {0x800141ac: calls[0]+8}
    for p in (0x80024c70,0x80015980,0x8001170c,0x80011748,0x800451d4,
              0x80045190,0x800215b8,0x80018080,0x80018124,0x80018530,
              0x80025400,0x8002ca94,0x8002cce8,0x8003d1e8,0x8001be5c):
        addresses[p] = p+a['hits'][p]
    addresses.update({p:q for p,(q,_) in a['indirect'].items()})
    addresses.update({0x8005ed4c:a['address_pair'](0x80046180),
                      0x800568d4:a['address_pair'](0x80017208),
                      0x80065030:a['address_pair'](0x80050608)+10,
                      0x80110768:a['candidate']('SHELL',0x80110768)[0]})
    # Extract the card library's state and result pointers from the
    # matched wait routine rather than assuming a uniform SHELL shift.
    card = a['candidate']('SHELL',0x801100f4)[0]
    for old, index in ((0x80113438,0),(0x80113484,25),(0x80113480,32)):
        pc = card + index*4
        require(shell[pc] >> 26 == 15 and shell[pc+4] >> 26 == 9, 'card address')
        addresses[old] = (shell[pc]&65535)<<16 | (shell[pc+4]&65535)
    addresses[0x80116d98] = a['DLL'] + ((a['files']['SHELL/SHELL.DLL']['size']+7)&~7)
    addresses[0x800568d8]=addresses[0x800568d4]+4
    # Absolute SDK data and BSS anchors, checked against the pinned boot image.
    for p in (0x80065308,0x8006531c,0x8006531d):
        addresses[p]=p+0x1160
    for p in (0x80092220,0x800738a0,0x8006f6e0,0x8006f6f4,0x8006f6fc,0x8008f020,0x800911a0,
              0x80065b54,0x80065b55,0x80065b56,0x80065b08,0x80065b09,0x80065b0a,
              0x80065afc,0x80065b30,0x80065930,0x80065c04,0x80065be8):
        addresses[p]=p+0x11b0
    for p in (0x8001c0d8,0x8001cd04,0x8001cd60,0x8001cda0):
        q=p+addresses[0x8001be5c]-0x8001be5c
        w=a['main'][q]
        require(w==0x00200008 if p<0x8001cd60 else 0x8001bec0<=w<0x8001d400,'bad dispatch')
        addresses[p]=q
    dump(GEN/'profile.json',dict(gp={f'{p:X}':f'{q:X}' for p,q in sorted(gp.items())},
          addresses={f'{p:X}':f'{q:X}' for p,q in sorted(addresses.items())}))
    for file in (compiler,sdk/'Rev1Overlay.cs',sdk/'V8Compat.cs',sdk/'LibCd.cs',sdk/'V8ArenaRegistry.cs'):
        text=file.read_text(encoding='utf-8-sig')
        def change(m):
            p=int(m[2],16)
            q=(gp if m[1] else addresses).get(p,p)
            return m[1]+f'0x{q:X}u'
        text=re.sub(r'((?:c\.GP|gp) \+ |)0x([0-9A-Fa-f]+)u\b',change,text)
        file.write_text(text,encoding='utf8')
    print('Rev 1 staging complete',OUT)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cue',type=Path)
    generate(parser.parse_args().cue.resolve())
