using RecompOne.Runtime.Memory;

namespace RecompOne.Runtime.Sdk;

// The two Rev 1 ordering tables can both be live. Widescreen terrain
// borrows both G3 banks, so a physical address alone cannot identify the
// frame. Keep each table's packets and their exact GTE projections together.
internal sealed class GroundPackets
{
    const int WordsPerFace = 7;
    const int MaxFaces = 2304;
    readonly uint[] words = new uint[MaxFaces * WordsPerFace];
    readonly PreciseGteVertexData[] vertices = new PreciseGteVertexData[MaxFaces * 3];
    uint start, length, table;

    static GroundPackets? first, second, active;
    // One bit per aligned word of retail RAM. Only the count pass builds
    // repairs. Both passes consume the same links without writing guest RAM.
    static readonly uint[] seen = new uint[MemoryMap.RetailRamSize / 128];
    static readonly Dictionary<uint,uint> redirects = new();
    static uint expectedBucket;

    internal static void BeginWalk()
    {
        if (active == null) return;
        Array.Clear(seen);
        redirects.Clear();
        expectedBucket = active.table;
    }

    internal static uint CheckLink(uint address, uint header)
    {
        if (active == null) return header;
        seen[address >> 7] |= 1u << (int)(address >> 2);
        // Quest inserts zero-word marker packets outside the table too.
        // Only an actual bucket advances the expected reverse chain.
        if (address == expectedBucket)
            expectedBucket = address == active.table - 0x3ffc ? 0xffffff : address - 4;
        uint next = header & 0xffffff;
        if (next == expectedBucket) return header;
        // A queued Rev 1 table is a reverse chain of 4096 contiguous tags.
        // A cycle or premature terminator must not replay a million packets.
        if (next < MemoryMap.RetailRamSize && (next & 3) == 0 &&
            (seen[next >> 7] & (1u << (int)(next >> 2))) == 0 &&
            active.table - next >= 0x4000)
            return header;
        uint repaired = (header & 0xff000000) | expectedBucket;
        if (redirects.Count < 4 && !redirects.ContainsKey(address))
            Console.Error.WriteLine($"[TerrainRecovery] tick={Hle.GpuHle.DebugGameplayTick} packet={address:X} next={next:X} resume={expectedBucket:X}");
        redirects[address] = repaired;
        return repaired;
    }

    internal static uint Header(IMemory memory, uint address) =>
        active != null && redirects.Count != 0 && redirects.TryGetValue(address, out uint repaired)
            ? repaired : Read(memory, address);

    internal static bool Pending(uint bank) => (bank == 0 ? first : second) is { length: > 0 };

    internal static void Reset()
    {
        active = null;
        Hle.DetailRenderer.SelectTable(-1);
        if (first != null) first.length = 0;
        if (second != null) second.length = 0;
    }

    internal static void Save(IMemory memory, uint bank, uint tableHead, uint ground, uint bytes)
    {
        if (bank > 1 || bytes > MaxFaces * 28 || bytes % 28 != 0)
            throw new InvalidDataException("Invalid ground packet range");
        var slot = bank == 0 ? first ??= new() : second ??= new();
        slot.table = MemoryMap.ToPhysical(tableHead);
        slot.start = MemoryMap.ToPhysical(ground);
        slot.length = bytes;
        for (uint i = 0, v = 0; i < bytes / 4; i += WordsPerFace) {
            for (uint j = i; j < i + WordsPerFace; j++)
                slot.words[j] = memory.ReadU32(ground + 4 * j);
            for (uint j = i + 2; j < i + WordsPerFace; j += 2)
                memory.TryGetPreciseGteVertex(ground + 4 * j, slot.words[j], out slot.vertices[v++]);
        }
    }

    internal static void Select(uint head)
    {
        active = first?.table == head && first.length != 0 ? first :
                 second?.table == head && second.length != 0 ? second : null;
        if (active != null) Hle.DetailRenderer.SelectTable(active == first ? 0 : 1);
    }

    internal static void Finish()
    {
        if (active != null) {
            active.length = 0;
            Hle.DetailRenderer.SelectTable(-1);
        }
        active = null;
    }

    internal static uint Read(IMemory memory, uint address)
    {
        if (active is { } slot && address - slot.start < slot.length)
            return slot.words[(address - slot.start) / 4];
        return memory.ReadU32(address);
    }

    internal static bool TryVertex(IMemory memory, uint address, uint packed, out PreciseGteVertexData vertex)
    {
        if (active is not { } slot || address - slot.start >= slot.length)
            return memory.TryGetPreciseGteVertex(address, packed, out vertex);
        uint word = (address - slot.start) / 4;
        uint index = word % WordsPerFace;
        vertex = index is 2 or 4 or 6
            ? slot.vertices[word / WordsPerFace * 3 + index / 2 - 1] : default;
        return vertex.Valid && vertex.PackedScreenPosition == packed;
    }
}
