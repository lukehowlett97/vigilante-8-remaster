"""Validate a bounded Oil Fields reference replay from disk."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def check(ok, description):
    if not ok:
        raise SystemExit('FAIL ' + description)
    print('PASS ' + description)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('state', type=Path)
    parser.add_argument('--audio', type=Path)
    parser.add_argument('--physics', action='store_true')
    parser.add_argument('--combat', action='store_true')
    parser.add_argument('--return-to-menu', action='store_true')
    parser.add_argument('--versus-win', action='store_true')
    args = parser.parse_args()
    log = args.log.read_text(encoding='utf8', errors='replace')
    check(not re.search(r'\[Fatal\]|Unhandled exception|Stack overflow|heap corruption|unmapped call', log, re.I),
          'no fatal diagnostic')
    menu = 'two_player_mode' if args.versus_win else 'main_menu'
    check(f"stage '{menu}'" in log and 'loaded relocated overlay: OILFIELD' in log
          and "[Input] stage 'gameplay'" in log, 'menu to Oil Fields')
    check('appended native selector slot' not in log, 'stock arena selector')
    states = {}
    with args.state.open(encoding='utf-8-sig') as source:
        for line in source:
            if not line.endswith('\n'):
                continue  # bounded capture can end during a buffered write
            row = json.loads(line)
            if row['record'] == 'state':
                states[row['tick']] = row
    check(len(states) >= 600 and all(i in states for i in range(1,601)), '600 consecutive physics ticks')
    if args.versus_win:
        check(states[1]['matchMode'] == 3 and states[1]['splitScreen'] == 2
              and states[1]["p1"]["health"] > 0 and states[1]["p2"]["health"] > 0, 'two live players in split-screen Versus')
        outcome = re.search(r'\[V8Result\] tick=(\d+) mode=3 ', log)
        check(outcome and "start 'SOUNDS/VICTORY.XA'" in log, 'Versus result and victory sound')
        final = states.get(int(outcome[1]))
        check(final and final['p1']['health'] > 0 and final['p2']['health'] == 0,
              'player one survived and player two was defeated')
    else:
        check(states[1]['matchMode']==1 and states[1]['splitScreen']==0, 'single-player Arcade')
    if args.physics:
        for t,bits in ((240,0x4000),(360,0x4020),(480,0x8000)):
            check((states[t]['pad1'] ^ 65535) == bits, f'pad bits {bits:04X} at {t}')
        def speed(t):
            x, _, z = states[t]['p1']['velocity']
            return x*x + z*z
        check(speed(300)>speed(180) and speed(600)<speed(300), 'accelerated and slowed')
        check(states[300]['p1']['matrix'] != states[420]['p1']['matrix'], 'rotation changed during steering')
        check(re.search(r'\[V8Collision\].*phase=pre',log) and
              re.search(r'\[V8Collision\].*phase=post',log), 'collision callbacks before and after response')
    if args.combat:
        for event in ('spawn-post','register','hit-post','retire'):
            check(f'event={event}' in log, f'weapon {event}')
        for role in ('player','other'):
            check(re.search(rf'\[V8Damage\].*role={role} impulse=-[1-9]',log),f'damage to {role}')
    if args.audio:
        subprocess.run([sys.executable,str(Path(__file__).with_name('check_reference_audio.py')),
                        str(args.audio)],check=True)
    if args.return_to_menu:
        _, result, after = log.partition("[Input] stage 'result_screen'")
        check(result and "pulse at stage 'result_screen'" in after, 'result and scripted dismissal')
        # Cross returns directly to the player-count menu without visiting
        # PRESS START. The upstream stage recognizer remains in gameplay.
        # Require the upstream teardown markers and changing menu frames.
        check("p1=0x4000" in after and "reused resident SHELL.DLL" in after and
              "[LibCd] ReadN start LBA=1472 " in after and
              "[CDDA] play LBA=109500 " in after, 'stock title teardown markers')
        hashes = set(re.findall(r'framebuffer 640x480 nonzero=\d+ hash=(0x[0-9A-F]+)', after))
        check(len(hashes) >= 2, 'changing 640x480 menu frames after results')
    print(f'Observed {len(states)} distinct physics ticks. This check does not certify the entire session.')


if __name__ == '__main__':
    main()
