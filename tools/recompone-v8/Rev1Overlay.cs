using RecompOne.Runtime.Context;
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
}
