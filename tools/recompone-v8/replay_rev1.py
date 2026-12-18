"""Run isolated Rev 1 Windows diagnostics. Each invocation uses a fresh output directory."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
INPUT = HERE / 'input-scripts'


def fixture(mode):
    if mode == 'versus':
        return (INPUT / 'oilfield_rev1_versus.txt').read_text()
    if mode == 'passcodes':
        prefix = (INPUT / 'dual_cheat_victory_smoke.txt').read_text().split('[gameplay]')[0]
        return prefix + '[gameplay]\n[result_screen]\n320+2=CROSS\n'
    if mode == 'stock':
        return (INPUT / 'oilfield_rev1_return.txt').read_text()
    text = (INPUT / 'oilfield_physics_smoke.txt').read_text()
    if mode == 'clyde':
        marker = '[choose_player]\n5+2=CROSS'
        if text.count(marker) != 1:
            raise ValueError('Expected one original player choice')
        text = text.replace(marker, '[choose_player]\n5+2=RIGHT\n25+2=CROSS')
    return text


def run(args):
    exe, out = args.exe.resolve(strict=True), args.output.resolve()
    cue = args.cue.resolve(strict=True)
    visual = args.mode in ('tiles', 'clyde')
    if args.pack and not visual:
        raise ValueError('Use a pack only in tiles or clyde mode')
    if args.pack and not (args.pack / 'manifest.json').is_file():
        raise FileNotFoundError(args.pack / 'manifest.json')
    out.mkdir(parents=True, exist_ok=False)
    (out / '.gitignore').write_text('*\n')
    for pattern in (exe.name, '*.dll', '*.runtimeconfig.json', '*.deps.json'):
        for path in exe.parent.glob(pattern):
            shutil.copyfile(path, out / path.name)
    (out / 'input.txt').write_text(fixture(args.mode), encoding='ascii')
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith('RECOMPONE_')}
    options = dict(INPUT_FILE=out / 'input.txt', WINDOW_VISIBLE=0, DISABLE_LIVE_INPUT=1,
                   VALIDATE_HEAP=1, TRACE_REV1_POOL=1, TRACE_RESULTS=1,
                   STATE_TRACE_PATH=out / 'states.jsonl', DISPLAY_PROBE_INTERVAL=120)
    if args.seed is not None:
        options['DETERMINISTIC_GAME_RNG_SEED'] = args.seed
    if visual:
        options.update(GRAPHICS_PRESET='Enhanced', TRACE_VEHICLE=1,
                       TEXTURE_PACK_DIR=args.pack.resolve() if args.pack else out / 'empty',
                       TRACE_VEHICLE_TEXTURE_REPLACEMENTS=1, TRACE_MENU_TEXT=1,
                       SCRIPT_EXIT_AFTER_POLLS=args.polls or (1380 if args.mode == 'clyde' else 1850),
                       GAMEPLAY_CAPTURE_DELAY_POLLS=300, PRESENTATION_CAPTURE=1,
                       CAPTURE_DIR=out)
    else:
        options.update(ORIGINAL_RENDERER_ORACLE=1, GRAPHICS_PRESET='Original',
                       V8_VICTORY_AUTOPILOT=1, TRACE_WEAPONS=1)
        if args.fast:
            options['UNTHROTTLED'] = 1
        if args.mode == 'versus':
            options.update(FORCE_PAD2_CONNECTED=1, TARGET_TWO_PLAYER_MODE='VERSUS',
                           TARGET_LOCATION='Oil Fields', TRACE_MENU_TEXT=1)
    env.update({'RECOMPONE_' + k: str(v) for k, v in options.items()})
    log = out / 'game.log'
    with log.open('wb') as stream:
        with subprocess.Popen([str(out / exe.name), str(cue)], cwd=out, env=env,
                              stdout=stream, stderr=subprocess.STDOUT) as host:
            try:
                deadline = time.monotonic() + args.seconds
                with log.open('rb') as reader:
                    result = False
                    previous = b''
                    while host.poll() is None:
                        chunk = previous + reader.read()
                        previous = chunk[-64:]
                        if b'[V8Result]' in chunk:
                            result = True
                        if result and b'[CDDA] play LBA=109500 ' in chunk:
                            time.sleep(3)
                            if host.poll() not in (None, 0):
                                return host.returncode
                            print('Menu music after result. Verify outcome and capture in', out)
                            return 0
                        if time.monotonic() >= deadline:
                            print('Time limit reached. No completed result certified.', out)
                            return 2
                        time.sleep(0.5)
                print('Process exited with', host.returncode, 'Review', log)
                return host.returncode
            finally:
                if host.poll() is None:
                    host.kill()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ('exe', 'cue', 'output'):
        parser.add_argument(item, type=Path)
    parser.add_argument('mode', choices=('tiles', 'clyde', 'versus', 'stock', 'passcodes'))
    parser.add_argument('--pack', type=Path)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--polls', type=int)
    parser.add_argument('--seconds', type=int, default=360)
    parser.add_argument('--fast', action='store_true', help='Unthrottled autopilot stress test')
    raise SystemExit(run(parser.parse_args()))
