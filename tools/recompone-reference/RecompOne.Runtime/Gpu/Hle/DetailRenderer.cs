using System.Numerics;
using V = System.Numerics.Vector3;
using Finish = RecompOne.Runtime.Hle.DetailMesh.Finish;

namespace RecompOne.Runtime.Hle;

// Only observe guest draws. Never change RT, SZ, ordering tables or guest RAM.
internal static class DetailRenderer
{
    internal static readonly bool EnvironmentEnabled =
        Environment.GetEnvironmentVariable("RECOMPONE_OIL_2026") == "1";
    internal static readonly bool VehicleEnabled =
        Environment.GetEnvironmentVariable("RECOMPONE_CLYDE_2026") == "1";
    internal static readonly bool Enabled = EnvironmentEnabled || VehicleEnabled;
    internal static readonly bool Lighting =
        Environment.GetEnvironmentVariable("RECOMPONE_LIGHTS_2026") == "1";
    static bool loggedLights;
    static readonly HashSet<int> loggedProps = [];
    static readonly Dictionary<int,DetailMesh> Models = [];
    internal static int ContactRevision { get; private set; }

    // Mesh poses and lighting belong to the ordering table that recorded them.
    // Keep the normal single-frame path for renderers without queued terrain.
    sealed class Frame
    {
        internal readonly Dictionary<uint,Draw> Packets = [];
        internal readonly HashSet<uint> Owners = [];
        internal readonly Vector4[] Lamps = new Vector4[4], Contacts = new Vector4[16];
        internal Vector4 WorldX, WorldZ;
        internal Matrix4x4 ViewToCar;
        internal int GroundProfile;
        internal int LampCount, ContactCount, Tick = -1;
        internal bool OilActive, NeedsCamera;
        internal float NearestCar;
        internal Draw? Pending;
    }

    static readonly Frame[] frames = [new(),new()];
    static Frame building = frames[0], current = frames[0];
    static bool queued;

    internal static void BeginTable(uint bank)
    {
        if (!Enabled) return;
        building = current = frames[bank];
        Clear();
    }

    internal static void SelectTable(int bank)
    {
        if (!Enabled) return;
        queued = bank >= 0;
        current = queued ? frames[bank] : building;
        ContactRevision++;
    }

    internal static int GroundProfile => current.GroundProfile;
    internal static bool OilActive { get => current.OilActive; private set => current.OilActive=value; }
    internal static Vector4 WorldX { get => current.WorldX; set => current.WorldX=value; }
    internal static Vector4 WorldZ { get => current.WorldZ; set => current.WorldZ=value; }
    internal static bool NeedsCamera { get => current.NeedsCamera; set => current.NeedsCamera=value; }
    internal static Vector4[] Lamps => current.Lamps;
    internal static Vector4[] Contacts => current.Contacts;
    internal static int LampCount { get => current.LampCount; private set => current.LampCount=value; }
    internal static int ContactCount { get => current.ContactCount; private set => current.ContactCount=value; }
    internal static Matrix4x4 ViewToCar { get => current.ViewToCar; private set => current.ViewToCar=value; }
    static float nearestCar { get => current.NearestCar; set => current.NearestCar=value; }
    static Dictionary<uint,Draw> Packets => current.Packets;
    static HashSet<uint> Owners => current.Owners;
    static int tick { get => current.Tick; set => current.Tick=value; }
    static Draw? pending { get => current.Pending; set => current.Pending=value; }
    static int logged;

    internal static int Identify(ulong hash) => hash switch {
        // Sheila, COMMON bank 2. Leave broken panels and attachments native.
        0x31293c32b88e2ebd when DetailMesh.Phase4 => 30,
        0xb04dfde3f1fb9372 when DetailMesh.Phase4 => 31,
        0x42918ebda00c72cf when DetailMesh.Phase4 => 32,
        0x96e5cbde58d3be7b => 3, 0x190a29759cae7ea9 => 8,
        0xfd838b9b87bd6e5f => 10, 0xad70f63a5241b2d5 => 12,
        0x2279a16fe46912bd => 100, 0xba452f1dbf4b6c05 => 101,
        0x8287ffc63cf4a68d => 102, 0xdd9767d021131d29 => 103,
        0x22f3ba66838868f9 => 104, 0xbbdae826c4c9ba65 => 105,
        0x70551ec1ae865155 => 106, 0x8f75951a1b83e9a5 => 107,
        0x61cff92e345b589d => 108, 0x45c2381a11b99175 => 109,
        _ => -1 // Native damaged, weapon, effect and unknown meshes.
    };

    sealed class Draw(int group,uint owner,V[] source)
    {
        internal readonly int Group=group;
        internal readonly uint Owner=owner;
        internal readonly V[] Source=source;
        internal Matrix4x4 Pose;
        internal V Lens;
        internal float Scale;
        internal int Samples;
        internal bool Invalid, Sent;
    }

    internal static void Clear()
    {
        Packets.Clear(); Owners.Clear(); pending=null; tick=-1;
        OilActive=false;
        current.GroundProfile=0;
        ContactCount=LampCount=0;
        ViewToCar=default;
        nearestCar=float.PositiveInfinity;
        ContactRevision++;
    }

    internal static void Begin(int group,uint owner,V[] source)
    {
        if(tick!=GpuHle.DebugGameplayTick) {
            Clear();
            tick=GpuHle.DebugGameplayTick;
            OilActive=EnvironmentEnabled && GpuHle.GameplayActive &&
                Dispatch.Dispatcher.ActiveNames.Contains("OILFIELD", StringComparer.OrdinalIgnoreCase);
            if(Lighting && GpuHle.GameplayActive) {
                var names=Dispatch.Dispatcher.ActiveNames;
                current.GroundProfile=names.Contains("SKIRESRT", StringComparer.OrdinalIgnoreCase) ? 2 :
                    names.Contains("SANDFACT", StringComparer.OrdinalIgnoreCase) ? 3 : 1;
            }
            NeedsCamera=OilActive || (Lighting && GpuHle.GameplayActive);
        }
        pending=group<0 ? null : new Draw(group,owner,source);
        if(group is 3 or 8 or 10 or 30 or 31 or 32) Owners.Add(owner);
    }

    internal static void Observe(int x,int y,int z,short[] r,int[] t,int ox,int oy,ushort h,float scale)
    {
        if(pending is not {} d || d.Invalid || !d.Source.Contains(new V(x,y,z))) return;
        Matrix4x4 pose=new(
            r[0]/4096f,r[3]/4096f,r[6]/4096f,0,
            r[1]/4096f,r[4]/4096f,r[7]/4096f,0,
            r[2]/4096f,r[5]/4096f,r[8]/4096f,0,
            t[0],t[1],t[2],1);
        V lens=new(ox/65536f,oy/65536f,h);
        if(d.Samples++!=0 && (pose!=d.Pose || lens!=d.Lens || scale!=d.Scale))
            d.Invalid=true;
        d.Pose=pose; d.Lens=lens; d.Scale=scale;
    }

    internal static void End(uint start,uint end)
    {
        Draw? d=pending;
        pending=null;
        if(start==0 || end<=start || end-start>65536) return;
        if(d is null && Packets.Count==0) return;
        if(Lighting && d is { Samples:>=3, Invalid:false } && d.Pose.M43>1) {
            // Select the closest intact nose, using its own local lamp axes.
            var carPose=d.Pose;
            if(d.Group==30) {
                // The buggy uses 9 fractional bits and the lamp shader
                // expects +/-51, -14, +171 in 8-bit Clydesdale coordinates.
                carPose.Translation*=.5f;
                carPose=Matrix4x4.CreateTranslation(0,9,-45)*carPose;
            }
            float distance=carPose.Translation.LengthSquared();
            if(d.Group is 3 or 30 && distance<nearestCar && Matrix4x4.Invert(carPose,out var inverse)) {
                ViewToCar=inverse;
                nearestCar=distance;
                ContactRevision++;
            }
            if(OilActive && d.Group is 241 or 231) {
                V bulb=d.Group==241 ? new(401,674,0) : new(0,-25,124);
                V centre=V.Transform(bulb,d.Pose);
                int index=LampCount;
                if(index==Lamps.Length) {
                    index=0;
                    for(int i=1;i<Lamps.Length;i++)
                        if(Lamps[i].Z>Lamps[index].Z) index=i;
                }
                if(LampCount<Lamps.Length || Lamps[index].Z>centre.Z) {
                    Lamps[index]=new(centre,d.Group==241 ? 790 : 460);
                    LampCount=Math.Min(LampCount+1,Lamps.Length);
                    ContactRevision++;
                }
            }
        }
        if(OilActive && d is { Samples:>=3, Invalid:false }) {
            (float y,float radius) = d.Group switch {
                8 => (31,138), 31 => (112,111), 214 => (821,315), 215 or 223 => (0,99),
                231 => (148,192), 241 => (880,370), 249 => (0,124),
                360 => (1286,185), _ => (0,0)
            };
            V foot=V.Transform(new V(0,y,0),d.Pose);
            if(d.Group==31) foot*=.5f;
            if(radius>0 && foot.Z>0) {
                int index=ContactCount;
                if(index==Contacts.Length) {
                    index=0;
                    for(int i=1;i<Contacts.Length;i++)
                        if(Contacts[i].Z>Contacts[index].Z) index=i;
                }
                if(ContactCount<Contacts.Length || Contacts[index].Z>foot.Z) {
                    Contacts[index]=new Vector4(foot,radius);
                    ContactCount=Math.Min(ContactCount+1,Contacts.Length);
                    ContactRevision++;
                }
            }
        }
        for(uint offset=0;offset<end-start;offset+=4) {
            uint key=(start+offset)&0x1fffff;
            if(d is {Samples:>=3,Invalid:false} && d.Lens.Z>0 && d.Scale>0)
                Packets[key]=d;
            else Packets.Remove(key);
        }
    }

    static readonly V Sun=V.Normalize(new V(-.52f,-.79f,-.32f));
    internal static V Shade(Finish f,V position,V normal)
    {
        V eye=V.Normalize(-position);
        if(V.Dot(eye,normal)<0) normal=-normal;
        V reflection=V.Reflect(-eye,normal);
        float sky=Math.Clamp(.5f-reflection.Y*4,0,1);
        V env=V.Lerp(new V(44,28,20),new V(85,151,207),sky)
            + new V(165,140,105)*MathF.Exp(-MathF.Abs(reflection.Y)*14);
        // Analytic sky and soft studio strips for the clear coat.
        float band=reflection.X+.31f*reflection.Y+.24f*reflection.Z;
        float strip=MathF.Exp(-MathF.Abs(band-.52f)*23)+.6f*MathF.Exp(-MathF.Abs(band+.71f)*40);
        env+=new V(130,167,190)*strip;
        float gloss=MathF.Pow(MathF.Max(0,V.Dot(reflection,Sun)),42);
        float edge=MathF.Pow(1-Math.Clamp(V.Dot(eye,normal),0,1),4);
        float light=.46f+.64f*MathF.Max(0,V.Dot(normal,Sun));
        if(Lighting && GpuHle.GameplayActive) {
            V x=new(WorldX.X,WorldX.Y,WorldX.Z), z=new(WorldZ.X,WorldZ.Y,WorldZ.Z);
            V down=V.Cross(z,x);
            if(down.LengthSquared() is >.8f and <1.2f) {
                // Approximate a horizon and sun in world coordinates so highlights
                // move across the curved panels when the camera turns.
                V sun=V.Normalize(-.61f*x-(OilActive ? .28f : .86f)*down+.74f*z);
                float height=-V.Dot(reflection,down);
                float horizon=MathF.Exp(-MathF.Abs(height)*9);
                float alignment=MathF.Max(0,V.Dot(reflection,sun));
                V ground=OilActive ? new(86,43,23) : new(57,62,67);
                V skyColor=OilActive ? new(79,58,111) : new(70,142,218);
                V tint=OilActive ? new(255,123,42) : new(186,221,255);
                env=V.Lerp(ground,skyColor,Math.Clamp(.5f+height*5,0,1))
                    +tint*(horizon*(.56f+alignment)+1.65f*MathF.Pow(alignment,14))
                    +new V(96,118,145)*strip;
                gloss=MathF.Pow(alignment,64);
                light=.44f+.74f*MathF.Max(0,V.Dot(normal,sun))+.18f*MathF.Max(0,-V.Dot(normal,down));
                if(f==Finish.Glass) {
                    float azimuth=V.Dot(reflection,x)+.48f*V.Dot(reflection,z);
                    float cloud=.60f+.14f*MathF.Sin(azimuth*7)+.06f*MathF.Sin(azimuth*17);
                    float streak=MathF.Exp(-MathF.Abs(height-cloud)*18);
                    return new V(4,9,17)+env*(.44f+.44f*edge)+tint*(.42f*streak)+new V(240*gloss);
                }
                if(f==Finish.Paint) return new V(4,83,132)*light+env*(.38f+.58f*edge)+new V(250*gloss);
                if(f==Finish.Lamp) return new V(255,251,219);
                if(f==Finish.Red) return new V(255,47,26);
                if(f==Finish.Beacon) return new V(255,72+55*MathF.Cos(tick*.09f),14);
            }
        }
        return f switch {
            Finish.Tangerine => new V(239,104,9)*light+env*(.13f+.37f*edge)+new V(215*gloss),
            Finish.Gold => new V(202,123,39)*light+env*.22f+new V(75,60,30)*gloss,
            Finish.Ivory => new V(228,213,181)*light+env*.13f,
            Finish.Graphite => new V(32,34,40)*light+env*.07f,
            Finish.Steel => new V(62,67,74)*light+env*.12f,
            Finish.Oxide => new V(176,61,25)*light+env*.07f,
            Finish.Yellow => new V(246,169,41)*light,
            Finish.Rock => new V(133,76,43)*light,
            Finish.Sand => new V(209,147,86)*light,
            Finish.Sage => new V(156,158,76)*light,
            Finish.Pine => new V(76,96,48)*light,
            Finish.Bark => new V(119,74,39)*light,
            Finish.Concrete => new V(145,133,108)*light,
            Finish.Beacon => new V(255,63,18),
            Finish.Paint => new V(6,84,113)*light+env*(.24f+.43f*edge)+new V(205*gloss),
            Finish.Glass => new V(3,6,10)+env*(.22f+.5f*edge)+new V(66,90,106)*strip+new V(195*gloss),
            Finish.Chrome => env*.94f+new V(24+220*gloss),
            Finish.Alloy => new V(145,151,156)*light+env*.28f,
            Finish.Rubber => new V(30,32,37)*light+new V(edge*10),
            Finish.Lamp => new V(255,234,181),
            Finish.TailLed => new V(255,164,113),
            Finish.Red => new V(212,19,14)*light+new V(42,0,0),
            Finish.Amber => new V(255,120,9),
            Finish.Stripe => new V(203,48,20)*light,
            Finish.Leather => new V(83,49,31)*light,
            _ => new V(12,14,18)*light
        };
    }

    internal static HleVertex Project(DetailMesh.Point p,Matrix4x4 pose,V lens,float scale,bool rear=false)
    {
        V v=V.Transform(p.Position,pose)*scale;
        V n=V.Normalize(V.TransformNormal(p.Normal,pose));
        V rgb=V.Clamp(Shade(p.Surface,v,n),V.Zero,new V(255));
        if(Lighting && rear && p.Position.Z < -135 && p.Position.Z > -179 && p.Surface is Finish.Chrome or Finish.Paint or Finish.Black) {
            V delta=new(MathF.Abs(p.Position.X)-52,p.Position.Y+17,p.Position.Z+161);
            rgb=V.Min(new V(255),rgb+new V(172,15,4)*MathF.Exp(-delta.LengthSquared()/540));
        }
        return new HleVertex {
            X=lens.X+lens.Z*v.X/v.Z,Y=lens.Y+lens.Z*v.Y/v.Z,
            ViewX=v.X,ViewY=v.Y,ViewZ=v.Z,Z=v.Z,PerspectiveW=v.Z,
            ProjectionCenterX=lens.X,ProjectionCenterY=lens.Y,ProjectionScale=lens.Z,
            R=(byte)rgb.X,G=(byte)rgb.Y,B=(byte)rgb.Z,
            HasGteZ=true,HasCoherentGteZ=true,HasProjectiveW=true,HasViewSpace=true
        };
    }

    internal static bool Submit(IGpuBackend backend,PrimFlags flags,in HleVertex anchor)
    {
        // A queued Rev 1 table is consumed two heartbeats after its build.
        // The anchor and ownership checks still apply to every part.
        int age=GpuHle.DebugGameplayTick-tick;
        if(!GpuHle.GameplayActive || age < 0 || age > (queued ? 2 : 1) ||
            !Packets.TryGetValue(flags.PacketAddress&0x1fffff,out var d) ||
            d.Invalid) return false;
        bool scenery=d.Group>=200;
        if(scenery ? (!OilActive || flags.Vehicle) : (!flags.Vehicle || !Owners.Contains(d.Owner)))
            return false;
        if(d.Sent) return true;
        // Require actual correspondence before replacing any part of this draw.
        bool match=false;
        if(anchor.HasViewSpace) {
            V v=new(anchor.ViewX,anchor.ViewY,anchor.ViewZ);
            foreach(V source in d.Source)
                if(V.DistanceSquared(v,V.Transform(source,d.Pose)*d.Scale)<.01f) {
                    match=true; break;
                }
        }
        if(!match || MathF.Abs(d.Pose.GetDeterminant())<.01f) {
            d.Invalid=true; return false;
        }
        if(!Models.TryGetValue(d.Group,out var model)) Models[d.Group]=model=new DetailMesh(d.Group);
        var points=model.Points;
        var buffer=System.Buffers.ArrayPool<HleVertex>.Shared.Rent(points.Count);
        try {
            // Normalize the native 10-bit wheels, 9-bit buggy and 8-bit wagon
            // only after checking the anchor in its original coordinate system.
            float sceneScale=d.Group switch {
                >=100 and <110 => .25f, 30 or 31 or 32 => .5f, _ => 1f
            };
            // The packet anchor includes the active VRAM draw offset.
            // Raw GTE projection centres refer to the unshifted viewport.
            V viewport=new(anchor.ProjectionCenterX,anchor.ProjectionCenterY,d.Lens.Z);
            for(int i=0;i<points.Count;i++) {
                buffer[i]=Project(points[i],d.Pose,viewport,sceneScale,d.Group==10);
                if(buffer[i].ViewZ<=1 || !float.IsFinite(buffer[i].X+buffer[i].Y)) {
                    d.Invalid=true; return false;
                }
            }
            var material=new PrimFlags {Vehicle=!scenery,MeshReplacement=true,Gouraud=true,Material=HleMaterialKind.Opaque,
                OtIndex=flags.OtIndex,PacketAddress=flags.PacketAddress};
            var indices=model.Indices;
            for(int i=0;i<indices.Count;i+=3)
                backend.DrawTri(buffer[indices[i]],buffer[indices[i+1]],buffer[indices[i+2]],material);
            d.Sent=true;
            if(Lighting && !loggedLights && d.Group==3 && ViewToCar.M44!=0) {
                Console.Error.WriteLine($"[Lights2026] nose={d.Pose.Translation} lamps={LampCount} tick={tick}");
                loggedLights=true;
            }
            if(scenery && loggedProps.Add(d.Group))
                Console.Error.WriteLine($"[Oil2026] group={d.Group-200} triangles={indices.Count/3} tick={tick}");
            if(!scenery && logged++<32)
                Console.Error.WriteLine($"[{(d.Group is 30 or 31 or 32 ? "Sheila2026" : "Clyde2026")}] group={d.Group} triangles={indices.Count/3} tick={tick}");
            return true;
        } finally { System.Buffers.ArrayPool<HleVertex>.Shared.Return(buffer); }
    }
}
