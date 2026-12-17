"""Instrument a local generated Rev 1 build only. Recompile to remove."""
from pathlib import Path
import re

root = Path(__file__).resolve().parents[2]/'build-rev1/reference/generated/recompiled'
for path in root.glob('*.cs'):
    text = path.read_text(encoding='utf8')
    if 'Rev1Watch.Hit(' in text or 'L80' not in text:
        continue
    text = re.sub(r'(L(80[0-9A-F]{6}): ;)',r'\1 Rev1Watch.Hit(0x\2u,c.RA);',text)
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
