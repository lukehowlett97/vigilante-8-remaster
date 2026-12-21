using RecompOne.Runtime.Context;
using RecompOne.Runtime.Hle;
using RecompOne.Runtime.Config;
using RecompOne.Runtime.Dispatch;
using RecompOne.Runtime.Memory;

namespace RecompOne.Runtime.Sdk;

public static class Rev1Overlay
{
    // The main callback recycles particles via their saved pool address.
    public static void ResolvePoolHead(CpuContext c, IMemory m)
    {
        uint address = Dispatcher.ResolveLinkedAddress(m, c.A0);
        if (Environment.GetEnvironmentVariable("RECOMPONE_TRACE_REV1_POOL") == "1")
            Console.WriteLine($"[Rev1Pool] linked={c.A0:X8} actual={address:X8}");
        c.A0 = address;
    }

    // The following SW publishes the arena shape on a heap object. Main
    // consumes this pointer without the overlay's RelocatedMemory wrapper.
    public static void ResolveCollisionShape(CpuContext c, IMemory m)
    {
        uint address = Dispatcher.ResolveLinkedAddress(m, c.V0);
        if (Dispatcher.UnwrapMemory(m).ReadU16(address) != 1)
            throw new InvalidDataException($"Invalid relocated box at {address:X8}");
        c.V0 = address;
    }

    // FUN_800251fc initializes two adjacent banks of 1152 G3 packets.
    // Use both banks for wide ground, then save the result by ordering
    // table before the next frame can overwrite its packet links.
    const uint GroundBase = 0x80092220u;
    const uint GroundCursor = 0x1F800014u;
    const uint BankBytes = 1152 * 28;
    static bool wideGround, lastLod, reportedSpill;
    static uint bankOffset;

    public static void BeginGround(CpuContext c, IMemory m)
    {
        wideGround = ConfigManager.View.HighResolution3D && GpuHle.GameplayActive &&
            GpuHle.WideAspect > GpuHle.BaseAspect + 0.001f &&
            m.ReadU32(c.GP + 0x10u) == 0;
        if (wideGround) V8Compat.BeginWideObjectFrustum(c, m);
    }

    static int leftRange, rightRange;
    static bool extended;
    static uint savedDqa, savedDqb;
    static readonly bool traceDistance = Environment.GetEnvironmentVariable("RECOMPONE_TRACE_DISTANCE") == "1";

    // FUN_800290d8 passes the previous edge then the outer edge in A1.
    // Rebuild only the last two corners from the unrounded camera rays.
    // Keep the native outward alignment to eight cells at LOD 2.
    static bool ExtendGround(CpuContext c, IMemory m)
    {
        if (!ConfigManager.View.Phase3Distance || !ConfigManager.View.ExtendedDrawDistance ||
            c.A1 != c.SP + 0x20 || m.ReadU32(GroundCursor) > GroundBase + BankBytes)
            return false;

        // Keep each corner on its own ray. A diagonal view can reach
        // the GTE signed coordinate limit before the opposite corner.
        int ExtendCorner(uint side)
        {
            uint ray = c.SP + 0x10 + side * 8;
            int x = (short)m.ReadU16(ray), z = (short)m.ReadU16(ray + 4);
            int originX = (int)c.S6, originZ = (int)c.S5;
            int biasX = (side == 0 ? z < 0 : z > 0) ? 8 : 0;
            int biasZ = (side == 0 ? x > 0 : x < 0) ? 8 : 0;
            uint corner = c.A1 + 8 + side * 4;
            for (int range = 96; range > 80; range--)
            {
                int endX = (originX + x * range / 80 + biasX) & ~7;
                int endZ = (originZ + z * range / 80 + biasZ) & ~7;
                if (endX < 8 || endZ < 8 || endX > 2040 || endZ > 2040 ||
                    Math.Abs(endX - originX) > 120 || Math.Abs(endZ - originZ) > 120)
                    continue;
                m.WriteU16(corner, (ushort)endX);
                m.WriteU16(corner + 2, (ushort)endZ);
                return range;
            }
            return 80;
        }

        leftRange = ExtendCorner(0);
        rightRange = ExtendCorner(1);
        int far = (leftRange + rightRange + 1) / 2;
        if (far == 80) return false;
        // Native depth cue is affine in 1/z. Keep near at 40 cells and
        // scale both coefficients by (far / (far - 40)) / (80 / 40).
        savedDqa = Gte.ReadControl(27);
        savedDqb = Gte.ReadControl(28);
        Gte.WriteControl(27, unchecked((uint)((short)savedDqa * far / (2 * (far - 40)))));
        Gte.WriteControl(28, (uint)((long)savedDqb * far / (2 * (far - 40))));
        return true;
    }

    public static void BeginTerrainLod(CpuContext c, IMemory m)
    {
        if (!wideGround) return;
        lastLod = c.A0 == 2;
        extended = lastLod && ExtendGround(c, m);
        if (lastLod && ConfigManager.View.Phase3Distance)
        {
            // G3 submission writes table + 0x100 + 4*(OTZ >> 1).
            // Reserve the head at 0x3ffc for sky. Limit only the sorting
            // index, leaving the projected vertices and depth intact.
            Gte.GroundOtzClamps = 0;
            Gte.GroundOtzLimit = ((0x3FF8 - 0x100) / 4) * 2 + 1;
        }
        if (c.A0 != 0) return;
        uint bank = m.ReadU32(c.GP + 0x4u);
        bankOffset = bank * BankBytes;
        if (bank > 1 || m.ReadU32(GroundCursor) != GroundBase + bankOffset)
            throw new InvalidDataException("Unexpected Rev 1 terrain packet layout");
        // On entry to widescreen a native list from the loading screen
        // may still own the other bank. FUN_800119c0 spaces OTs by 0x4400.
        if (!GroundPackets.Pending(1 - bank))
        {
            uint head = m.ReadU32(c.GP + 0x60Cu) + 0x3FFCu;
            uint previous = bank == 1 ? head - 0x4400u : head + 0x4400u;
            GroundPackets.Save(m, 1 - bank, previous, GroundBase + (1 - bank) * BankBytes, BankBytes);
        }
        m.WriteU32(GroundCursor, GroundBase);
    }

    public static void EndTerrainLod(CpuContext c, IMemory m)
    {
        if (!wideGround) return;
        if (lastLod) Gte.GroundOtzLimit = ushort.MaxValue;
        if (extended)
        {
            Gte.WriteControl(27, savedDqa);
            Gte.WriteControl(28, savedDqb);
        }
        uint cursor = m.ReadU32(GroundCursor);
        uint used = cursor - GroundBase;
        if (used > 2 * BankBytes || used % 28 != 0)
            throw new InvalidDataException($"Invalid terrain packet cursor {cursor:X8}");
        if (used > BankBytes && !reportedSpill)
        {
            reportedSpill = true;
            Console.Error.WriteLine($"[Rev1Terrain] using both banks, {used / 28}/2304 G3 packets");
        }
        // FUN_800290d8 subtracts the original bank base for its statistics.
        if (lastLod)
        {
            uint head = m.ReadU32(c.GP + 0x60Cu) + 0x3FFCu;
            if (traceDistance)
                Console.Error.WriteLine($"[GroundDistance] cells={(extended ? leftRange : 80)} packets={used / 28} right={(extended ? rightRange : 80)} clamps={Gte.GroundOtzClamps}");
            GroundPackets.Save(m, bankOffset / BankBytes, head, GroundBase, used);
            DetailRenderer.BeginTable(bankOffset / BankBytes);
            m.WriteU32(GroundCursor, cursor + bankOffset);
        }
    }

    public static void EndGround(CpuContext c, IMemory m)
    {
        if (wideGround) V8Compat.EndWideObjectFrustum(c, m);
        wideGround = false;
    }

    // FUN_80029750 prepends two panorama packets and a backdrop to the far
    // ordering table bucket. Tag only this invocation's new packet chain.
    static uint skyBucket, previousHead;

    public static void BeginSky(CpuContext c, IMemory m)
    {
        skyBucket = 0;
        if (!ConfigManager.View.HighResolution3D || !GpuHle.GameplayActive ||
            GpuHle.WideAspect <= GpuHle.BaseAspect + 0.001f)
            return;
        m = Dispatcher.UnwrapMemory(m);
        skyBucket = m.ReadU32(c.GP + 0x60Cu) + 0x3FFCu;
        previousHead = m.ReadU32(skyBucket) & 0xFFFFFFu;
    }

    public static void EndSky(CpuContext c, IMemory m)
    {
        if (skyBucket == 0) return;
        m = Dispatcher.UnwrapMemory(m);
        uint packet = m.ReadU32(skyBucket) & 0xFFFFFFu;
        skyBucket = 0;
        for (int i = 0; i < 3 && packet != previousHead; i++)
        {
            if (packet >= 0x200000u || (packet & 3) != 0) break;
            uint address = packet | 0x80000000u;
            uint tag = m.ReadU32(address);
            GpuHle.RegisterSkyPacketRange(address, address + ((tag >> 24) + 1u) * 4u);
            packet = tag & 0xFFFFFFu;
        }
    }
}
