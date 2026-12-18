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
