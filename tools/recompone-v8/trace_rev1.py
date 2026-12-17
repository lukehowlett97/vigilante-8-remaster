"""Instrument a local generated Rev 1 build only. Recompile to remove."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[2]/'build-rev1/reference/generated/recompiled'
for path in root.glob('*.cs'):
    text = path.read_text(encoding='utf8')
    if 'Rev1Watch.Hit(' in text or 'L80' not in text:
        continue
    text = re.sub(r'(L(80[0-9A-F]{6}): ;)',r'\1 Rev1Watch.Hit(0x\2u,c.RA);',text)
    if path.name == 'main.cs':
        marker = 'L8001EB6C: ;'
        if text.count(marker) != 1:
            raise ValueError('Expected collision shape continuation')
        text = text.replace(marker, marker + '''
        if (c.V0 > 2u) {
            uint left = m.ReadU32(c.SP+0x38u), right = m.ReadU32(c.SP+0x3cu);
            throw new System.IO.InvalidDataException(
                $"invalid collision shape tag={c.V0:X} cursor={c.S1:X8} " +
                $"a={left:X8}/{m.ReadU32(left+0x64):X8} b={right:X8}/{m.ReadU32(right+0x64):X8} " +
                $"flags={m.ReadU32(right):X8} kind={m.ReadU8(right+4)} id={m.ReadU16(right+10)} " +
                $"shape={m.ReadU32(right+0x5c):X8} parent={m.ReadU32(right+0x3c):X8}");
        }''')
    path.write_text(text,encoding='utf8')
(root/'Rev1Watch.cs').write_text('''namespace Recompiled;
internal static class Rev1Watch {
    [System.ThreadStatic] static int count;
    public static void Hit(uint pc, uint ra) {
        if ((++count & 0x3fffff)==0)
            Console.Error.WriteLine($"[PC] {pc:X8} ra={ra:X8}");
    }
}
''',encoding='utf8')
