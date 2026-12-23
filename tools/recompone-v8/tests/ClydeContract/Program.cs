using RecompOne.Runtime;
using RecompOne.Runtime.Memory;
using RecompOne.Runtime.Context;
using RecompOne.Runtime.Sdk;
using RecompOne.Runtime.Hle;
using System.Numerics;
using V=System.Numerics.Vector3;

static void Check(bool ok,string text)
{
    if(!ok) throw new Exception(text);
}

Environment.SetEnvironmentVariable("RECOMPONE_CLYDE_2026","1");
Environment.SetEnvironmentVariable("RECOMPONE_LIGHTS_2026","1");
// Triangle ABC is bordered by three separate faces. Projected pixels
// alone cannot distinguish a neighbouring slope with a different depth.
{
    var ground = new RecompOne.Runtime.Enhanced.EnhancedGlBackend.GroundBoundary();
    HleVertex At(float x,float z) => new() { ViewX=x, ViewZ=z, HasViewSpace=true };
    var a=At(0,4096); var b=At(256,4096); var c=At(0,4352);
    void Border(bool coarse, HleVertex third) {
        ground.Add(a,b,At(0,3840),coarse);
        ground.Add(b,c,At(256,4352),false);
        ground.Add(a,third,At(-256,4096),false);
    }
    Border(true,c);
    ground.FindHoles();
    Check(ground.Holes.Count==1,"one transition gap");
    ground.Clear();
    Border(true,c);
    ground.Add(a,b,c,true);
    ground.FindHoles();
    Check(ground.Holes.Count==0,"intact terrain");
    ground.Clear();
    Border(true,At(0,4353));
    ground.FindHoles();
    Check(ground.Holes.Count==0,"unrelated edges");
    ground.Clear();
    Border(false,c);
    ground.FindHoles();
    Check(ground.Holes.Count==0,"textured-only boundary");
    Console.WriteLine("Ground boundary checks passed.");
}
// Two display lists write the same physical terrain address. Even an
// identical packed XY can have a different high-precision projection.
{
    var memory=new PSMemory();
    const uint face=0x933d0, packed=0x007800a0;
    for(uint bank=0;bank<2;bank++) {
        memory.WriteU32(face,0x06000000u+bank);
        memory.WritePreciseGteVertex(face+8,new PreciseGteVertexData(
            packed,500,500,bank,0,500,160,120,160,120,256));
        GroundPackets.Save(memory,bank,0x8006b64cu+bank*0x4400,0x80000000u+face,28);
    }
    GroundPackets.Select(0x6b64c);
    Check(GroundPackets.Read(memory,face)==0x06000000,"queued ground link");
    Check(GroundPackets.TryVertex(memory,face+8,packed,out var v) && v.ViewX==0,"queued projection");
    Check(!GroundPackets.TryVertex(memory,face+8,packed+1,out _),"mismatched projection");
    Check(memory.ReadU32(face)==0x06000001,"guest RAM unchanged");
    GroundPackets.BeginWalk();
    Check(GroundPackets.CheckLink(0x6b64c,face)==face,"packet accepted");
    Check(GroundPackets.CheckLink(face,0x06000000|face)==0x0606b648,"break terrain cycle");
    Check(GroundPackets.Header(memory,face)==0x0606b648,"same repaired link at draw");
    Check(GroundPackets.CheckLink(0x6b648,0x6b644)==0x6b644,"next bucket");
    GroundPackets.BeginWalk();
    Check(GroundPackets.CheckLink(0x6b64c,0xa3150)==0xa3150,"Quest marker");
    Check(GroundPackets.CheckLink(0xa3150,0x6b648)==0x6b648,"marker returns to table");
    Check(GroundPackets.CheckLink(0x6b648,0x6b648)==0x6b644,"self-linked bucket");
    GroundPackets.Finish();
    Check(!GroundPackets.Pending(0) && GroundPackets.Pending(1),"independent retirement");
    GroundPackets.Select(0x6fa4c);
    Check(GroundPackets.TryVertex(memory,face+8,packed,out v) && v.ViewX==1,"second projection");
    GroundPackets.Reset();
    Check(!GroundPackets.Pending(1),"terrain scene reset");
    Console.WriteLine("Queued terrain checks passed.");
}
var sink=new Sink();
GpuHle.GameplayActive=true;
GpuHle.DebugGameplayTick=45;
short[] rotation=[4096,0,0,0,4096,0,0,0,4096];
int[] translation=[0,0,800];
V[] samples=[new(64,-36,73),new(71,-22,171),new(65,-33,162)];
void Register(int group,uint owner,uint address)
{
    DetailRenderer.Begin(group,owner,samples);
    foreach(V p in samples)
        DetailRenderer.Observe((int)p.X,(int)p.Y,(int)p.Z,rotation,translation,160<<16,120<<16,256,1);
    DetailRenderer.End(address,address+256);
}
var anchor=new HleVertex{HasViewSpace=true,ProjectionCenterX=672,ProjectionCenterY=376,ViewX=64,ViewY=-36,ViewZ=873};
var flags=new PrimFlags{PacketAddress=0x4000,Vehicle=true,OtIndex=64};
Check(DetailRenderer.Identify(0x96e5cbde58d3be7b)==3,"front");
foreach(ulong hash in new ulong[]{0,0x185593e753c31622,0xae0f2ffb8029fbfe,0x8fb3b5c463350581,0x516e8ccf2063b356})
    Check(DetailRenderer.Identify(hash)<0,"native damaged panel");
Register(3,123,0x80004000);
Check(V.Transform(new V(51,-14,971),DetailRenderer.ViewToCar)==new V(51,-14,171),"lamp transform");
Check(DetailRenderer.Submit(sink,flags,anchor),"draw");
Check(sink.Center==(672f,376f),"VRAM draw offset");
int count=sink.Count;
Check(count>200 && DetailRenderer.Submit(sink,flags,anchor) && count==sink.Count,"once per part");
Register(101,456,0x4000);
Check(!DetailRenderer.Submit(sink,flags,anchor),"other vehicle");
Register(101,123,0x4000);
Check(DetailRenderer.Submit(sink,flags,anchor),"attached wheel");
Register(8,123,0x4000);
Check(!DetailRenderer.Submit(sink,flags,new HleVertex()),"missing projection");
Register(10,123,0x4000);
GpuHle.DebugGameplayTick++;
Check(DetailRenderer.Submit(sink,flags,anchor),"heartbeat precedes previous table submission");
Register(10,123,0x5000);
Check(!DetailRenderer.Submit(sink,flags,anchor),"retired ordering table");
Check(DetailRenderer.ViewToCar==default,"retired lights");
GpuHle.DebugGameplayTick+=2;
flags.PacketAddress=0x5000;
Check(!DetailRenderer.Submit(sink,flags,anchor),"stale");
flags.PacketAddress=0x4000;
Register(10,123,0x4000);
Register(-1,123,0x4000);
Check(!DetailRenderer.Submit(sink,flags,anchor),"recycled");
Register(10,123,0x4000);
GpuHle.ResetSceneTracking();
Check(!DetailRenderer.Submit(sink,flags,anchor),"scene reset");

if(args.Length==1) {
    using var file=new BinaryReader(File.OpenRead(args[0]));
    var ram=new PSMemory();
    var cpu=new CpuContext{A0=0x80010000,S0=0x80011000};
    ram.WriteU8(cpu.S0+4,2);
    ram.WriteU32(cpu.A0+8,0x80012000);
    ram.WriteU32(cpu.A0+0x1c,0x80004000);
    ram.WriteU16(cpu.A0+2,256);
    GpuHle.GameplayActive=true;
    GpuHle.DebugGameplayTick=99;
    Gte.WriteControl(24,160<<16);
    Gte.WriteControl(25,120<<16);
    Gte.WriteControl(26,256);
    // 90 degree rotation about the axle, with suspension translation.
    Gte.WriteControl(0,4096);
    Gte.WriteControl(1,0);
    Gte.WriteControl(2,0xf0000000);
    Gte.WriteControl(3,0x10000000);
    Gte.WriteControl(4,0);
    int tested=0;
    while(file.BaseStream.Position<file.BaseStream.Length) {
        int id=file.ReadInt32(), n=file.ReadInt32();
        byte[] data=file.ReadBytes(8*n);
        data.CopyTo(ram.RamBuffer,0x12000);
        ram.WriteU32(cpu.A0+4,(uint)n);
        int depth=id>=100?3200:id is 30 or 31 or 32?1600:800;
        Gte.WriteControl(6,8);
        Gte.WriteControl(7,(uint)depth);
        byte[] original=ram.Ram.ToArray();
        V8Compat.TraceMeshRenderPre(cpu,ram);
        for(int i=0;i<6;i++) Gte.Write(i,BitConverter.ToUInt32(data,i*4));
        Gte.Execute(0x4A280030);
        V8Compat.TraceMeshRenderPost(cpu,ram);
        var first=new HleVertex{HasViewSpace=true,ViewX=BitConverter.ToInt16(data,0),
            ViewY=8-BitConverter.ToInt16(data,4),ViewZ=depth+BitConverter.ToInt16(data,2)};
        bool replaced=DetailRenderer.Submit(sink,flags,first);
        Check(replaced==(id is 3 or 8 or 10 or 12 or >=100 || (DetailMesh.Phase4 && id is 30 or 31 or 32)),"disc group "+id);
        if(replaced) Check(sink.LastDepth is >500 and <1100,"scene depth "+id);
        Check(ram.Ram.SequenceEqual(original),"guest RAM changed");
        tested++;
    }
    Check(tested is 20 or 27,"incomplete fixture");
    Console.WriteLine($"Disc fixture passed for {tested} groups using native RTPT");
}

foreach(ulong hash in new ulong[]{0xbf7c0099f69c4021,0x80af86f0b06a8784,0xe3b6373aa9c64a6f,0xbd4bb7db988c037e})
    Check(DetailRenderer.Identify(hash)<0,"damaged buggy");
if(DetailMesh.Phase4) {
    GpuHle.GameplayActive=true;
    GpuHle.DebugGameplayTick++;
    Register(30,321,0x4000);
    Check(V.Transform(new V(51,-5,526),DetailRenderer.ViewToCar)==new V(51,-14,171),"buggy lamp transform");
    Check(DetailRenderer.Submit(sink,flags,anchor),"buggy front");
    Check(sink.LastDepth is >400 and <550,"buggy depth");
    Register(106,322,0x4000);
    Check(!DetailRenderer.Submit(sink,flags,anchor),"unrelated buggy wheel");
    Register(106,321,0x4000);
    Check(DetailRenderer.Submit(sink,flags,anchor),"buggy rear wheel");
}
Check(DetailRenderer.Identify(0x31293c32b88e2ebd)==(DetailMesh.Phase4?30:-1),"buggy gate");
var panels=new[]{3,8,10,12,30,31,32}.Concat(Enumerable.Range(100,10)).ToDictionary(i=>i,i=>new DetailMesh(i));
foreach(var (id,model) in panels) {
    Check(model.Indices.Count%3==0 && model.Points.Count>0 && model.Points.Count<model.Indices.Count,"triangles");
    foreach(var p in model.Points)
        Check(MathF.Abs(p.Normal.Length()-1)<.001f && float.IsFinite(p.Position.Length()),"unit normal "+id);
}
if(DetailMesh.Phase4) {
    foreach(int id in Enumerable.Range(100,10).Append(12)) {
        var wheel=panels[id];
        Check(wheel.Points.Any(p=>p.Surface==DetailMesh.Finish.Gold),"rim "+id);
        Check(wheel.Indices.Count/3<=2000,"wheel budget "+id);
    }
    Check(panels[10].Points.Any(p=>p.Surface==DetailMesh.Finish.Lamp),"rack lamps");
    Check(panels[3].Points.Any(p=>p.Position.Z>185),"front spots");
}
foreach(int id in new[]{214,215,223,231,232,241,249,360}) {
    var model=new DetailMesh(id);
    Check(model.Indices.Count>0 && model.Indices.Count%3==0,"scenery triangles "+id);
    foreach(int index in model.Indices) {
        var p=model.Points[index];
        Check(MathF.Abs(p.Normal.Length()-1)<.001f && float.IsFinite(p.Position.Length()),"scenery vertex "+id);
    }
}
Check(DetailMesh.OilGroup(0)==-1,"unknown scenery");
Console.WriteLine("Oil Fields contract passed for eight groups.");
// Offline fixture uses the bank 1 slot pivots. Wheel bank 13 group 5 matched the live run,
// the runtime follows whichever wheel the guest actually selects.
Export(false);
if(DetailMesh.Phase4) Export(true);

void Export(bool buggy)
{
    using var output=new BinaryWriter(File.Create(buggy?"sheila.bin":"clyde.bin"));
    int[] parts=buggy?[30,31,32,100,100,106,106]:[3,8,10,105,105,105,105];
    int vertices=parts.Sum(i=>panels[i].Indices.Count);
    Check(vertices/3<=16000,"fixture triangle budget");
    Console.WriteLine($"{(buggy?"Sheila":"Clyde")} contract passed. Fixture triangles={vertices/3}");
    output.Write(vertices);
    for(int frame=0;frame<36;frame++) {
        float angle=frame*MathF.Tau/36;
        var camera=Matrix4x4.CreateTranslation(0,42,0)*Matrix4x4.CreateRotationY(angle)*
            Matrix4x4.CreateRotationX(.22f)*Matrix4x4.CreateTranslation(0,0,645);
        for(int i=0;i<parts.Length;i++) {
            var local=Matrix4x4.CreateTranslation(0,-7711/256f,-5095/256f);

            if(i>=3) {
                float x=(i%2==1?-18973:19008)/256f,z=(i<5?24785:-25010)/256f;
                local=Matrix4x4.CreateScale(.25f)*Matrix4x4.CreateTranslation(x,(702-3285)/256f,z);
            }
            if(buggy) {
                // COMMON bank 2 slots 1,2,3,5,6 relative to root slot 0.
                local=Matrix4x4.CreateScale(.5f)*Matrix4x4.CreateTranslation(0,-12757/256f,143/256f);
                if(i>=3) {
                    float x=(i%2==1?-14461:14461)/256f;
                    local=Matrix4x4.CreateScale(.25f)*Matrix4x4.CreateTranslation(
                        x,(i<5?-4732:-5834)/256f,(i<5?26239:-16428)/256f);
                }
            }
            foreach(var index in panels[parts[i]].Indices) {
                var p=panels[parts[i]].Points[index];
                var v=DetailRenderer.Project(p,local*camera,new V(640,360,1750),1);
                Check(v.ViewZ>0 && float.IsFinite(v.X+v.Y),"projection");
                output.Write(v.X);output.Write(v.Y);output.Write(v.ViewZ);
                output.Write(v.R);output.Write(v.G);output.Write(v.B);output.Write((byte)255);
            }
        }
    }
}

sealed class Sink:IGpuBackend
{
    internal int Count;
    internal float LastDepth;
    internal (float,float) Center;
    public bool Ready=>true;
    public void DrawTri(in HleVertex a,in HleVertex b,in HleVertex c,in PrimFlags f)
    {
        if(!f.MeshReplacement || !f.Vehicle || !f.Gouraud || f.Textured || f.OtIndex!=64 || !a.HasViewSpace || !float.IsFinite(a.X+b.Y+c.Z))
            throw new Exception("invalid submission");
        Count++; Center=(a.ProjectionCenterX,a.ProjectionCenterY); LastDepth=a.ViewZ;
    }
    public void SetDrawEnv(in HleDrawEnv e)=>throw new NotSupportedException();
    public void DrawRect(in HleRect r,in PrimFlags f)=>throw new NotSupportedException();
    public void DrawLine(in HleVertex a,in HleVertex b,in PrimFlags f)=>throw new NotSupportedException();
    public void FillRect(int x,int y,int w,int h,ushort c)=>throw new NotSupportedException();
    public void CopyVram(int x,int y,int w,int h,int dx,int dy)=>throw new NotSupportedException();
    public void WriteVram(int x,int y,int w,int h,ReadOnlySpan<ushort> px)=>throw new NotSupportedException();
    public void ReadVram(int x,int y,int w,int h,Span<ushort> px)=>throw new NotSupportedException();
    public void Flush()=>throw new NotSupportedException();
    public void Present(in HleDispEnv disp)=>throw new NotSupportedException();
}
