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

    public static void BeginTerrainLod(CpuContext c, IMemory m)
    {
        if (!wideGround) return;
        lastLod = c.A0 == 2;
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
