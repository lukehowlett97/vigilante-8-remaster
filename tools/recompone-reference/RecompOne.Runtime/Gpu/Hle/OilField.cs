using System.Numerics;
using V = System.Numerics.Vector3;

namespace RecompOne.Runtime.Hle;

internal sealed partial class DetailMesh
{
    // Group numbers in TERRAIN/OILFIELD.EXP bank 0. Different native LODs
    // share the same silhouette and pivot, including the two plant billboards.
    internal static int OilGroup(ulong hash) => hash switch {
        0xAE628000B40ED37B => 214,
        0xCC0595EAE7BCD154 or 0xF6EA62CB92135875 => 215,
        0x6CF241CEEE2F9D10 or 0xFBBA3011617CB715 => 223,
        0x849B0D54C40D2E37 => 231,
        0xCA71A7C7D47F4CDF => 232,
        0x76E6A8EB816545BD or 0xB8A3E09EAEABD55D => 241,
        0x9B0077C74E73AC21 or 0xE6546AEDFFE85EFC => 249,
        0xE777FAEB23DEEE9D => 360,
        _ => -1
    };

    const Finish Steel=Finish.Steel, Rust=Finish.Oxide, Yellow=Finish.Yellow;

    // Closed tapered strut. Use a polygonal cross section for rolled steel,
    // a square section for the angle irons on the tower.
    void Strut(Finish f, V a, V b, float r, float end, int sides=4)
    {
        V w=V.Normalize(b-a);
        V u=V.Normalize(V.Cross(w,MathF.Abs(w.Y)>.9f?X:Y)), v=V.Cross(w,u);
        V At(int i) {
            float t=(i+.5f)*Tau/sides;
            return u*MathF.Cos(t)+v*MathF.Sin(t);
        }
        for(int i=0;i<sides;i++) {
            V s=At(i), t=At(i+1);
            Quad(f,a+s*r,a+t*r,b+t*end,b+s*end);
            // One triangle at each cap per sector.
            corners.Add(new(a,-w,f)); corners.Add(new(a+t*r,-w,f)); corners.Add(new(a+s*r,-w,f));
            corners.Add(new(b,w,f)); corners.Add(new(b+s*end,w,f)); corners.Add(new(b+t*end,w,f));
        }
    }

    void Pipe(Finish f,V a,V b,float radius,int sides=6) => Strut(f,a,b,radius,radius,sides);

    void Rock(V p,float radius,int seed)
    {
        V Corner(int i,float h) {
            float a=Tau*(i%6)/6+seed;
            float r=radius*(1+.17f*MathF.Sin(a*3+seed))*(1-.47f*h);
            return p+new V(r*MathF.Cos(a)+h*radius*.19f,
                radius*(.1f-h*(.8f+.14f*MathF.Cos(a))),r*.73f*MathF.Sin(a));
        }
        for(int i=0;i<6;i++) {
            Quad(i%3==0?Finish.Sand:Finish.Rock,Corner(i,0),Corner(i+1,0),Corner(i+1,1),Corner(i,1));
            V a=Corner(i,1), b=Corner(i+1,1), c=p-Y*radius*.89f;
            V n=V.Normalize(V.Cross(b-a,c-a));
            corners.Add(new(a,n,Finish.Sand));
            corners.Add(new(b,n,Finish.Sand));
            corners.Add(new(c,n,Finish.Sand));
        }
    }

    void Rosette(V p,float size,int leaves)
    {
        for(int i=0;i<leaves;i++) {
            float a=i*2.39996f;
            V dir=new(MathF.Sin(a),0,MathF.Cos(a));
            V across=V.Cross(dir,Y)*size*.105f;
            float h=(float)i/leaves;
            V tip=p+size*(dir*(1-h*.76f)-Y*(.18f+h));
            V mid=V.Lerp(p,tip,.46f)-dir*size*.09f;
            Quad(i%3==0?Finish.Sage:Finish.Pine,p,mid+across,tip,mid-across);
        }
    }

    void Joshua(float height)
    {
        var fork=new V(8,-height*.48f,0);
        Strut(Finish.Bark,V.Zero,fork,20,12,7);
        for(int i=0;i<4;i++) {
            float a=i*2.4f;
            V branch=fork+new V(MathF.Cos(a)*height*.23f,-height*.16f,MathF.Sin(a)*height*.2f);
            V crown=branch+new V(i-2,-height*(.25f-i*.04f),5);
            Strut(Finish.Bark,fork,branch,13,10);
            Strut(Finish.Bark,branch,crown,11,8);
            Rosette(crown,height*.18f,19);
        }
        for(int i=0;i<8;i++) {
            float a=i*2.4f;
            V p=new(MathF.Cos(a)*(41+11*i),0,MathF.Sin(a)*(45+9*i));
            if(i%2==0) Rosette(p,29+i*2,13);
            else Rock(p,10+i*2,i);
        }
    }

    void Derrick()
    {
        // The rig base is below the object pivot, at local Y = 882.
        V Leg(int i,int level) {
            float r=193-151*MathF.Sqrt(level/8f);
            return new V((i%4<2?-1:1)*r,882-214*level,((i+1)%4<2?-1:1)*r);
        }
        for(int k=0;k<8;k++) for(int i=0;i<4;i++) {
            V a=Leg(i,k), b=Leg(i+1,k), c=Leg(i,k+1), d=Leg(i+1,k+1);
            Pipe(k>=6?Rust:Steel,a,c,16,4);
            Pipe(Steel,c,d,10,4);
            Pipe(k%2==0?Yellow:Rust,a,d,7,4);
            Pipe(Steel,b,c,6,4);
        }
        Pipe(Alloy,new(0,875,0),new(0,-890,0),16);
        Box(Steel,new(0,-836,0),new(144,18,144));
        Box(Finish.Beacon,new(0,-893,0),new(32,32,32));
        Box(Finish.Concrete,new(401,863,0),new(478,38,316));
        Box(Rust,new(401,726,0),new(456,238,300));
        Box(Steel,new(401,603,0),new(485,18,328));
        for(int s=-1;s<=1;s+=2) {
            for(int i=0;i<9;i++) Box(Steel,new(188+i*52,725,s*152),new(6,230,7));
            for(int i=0;i<4;i++) Box(Finish.Lamp,new(252+i*90,674,s*157),new(62,38,5));
        }
    }

    void OilField(int group)
    {
        switch(group) {
            case 15: Joshua(259); break;
            case 23: Joshua(192); break;
            case 31:
                Box(Finish.Concrete,new(0,138,0),new(244,27,472));
                Box(Steel,new(0,64,124),new(190,134,175));
                for(int s=-1;s<=1;s+=2) {
                    V top=new(s*18,-291,-176);
                    Pipe(Rust,new(s*106,134,-232),top,18,4);
                    Pipe(Rust,new(s*106,134,31),top,18,4);
                    Pipe(Yellow,new(s*68,-49,-210),new(s*68,-49,-66),9,4);
                    for(int i=0;i<6;i++) Box(Alloy,new(s*96,33,64+i*20),new(3,49,8));
                }
                Pipe(Alloy,new(-48,-290,-176),new(48,-290,-176),19,10);
                break;
            case 32:
                // Independently animated walking beam. Keep the original two end pivots.
                Box(Steel,new(0,-20,18),new(42,38,580));
                foreach(int y in new[]{-43,3}) Box(Yellow,new(0,y,18),new(58,9,584));
                Pipe(Rust,new(-43,-13,0),new(43,-13,0),29,12);
                Box(Rust,new(0,-2,299),new(63,71,66));
                for(int i=-2;i<=2;i++) {
                    float angle=i*.22f;
                    Box(Yellow,new(0,13+i*54,-304+8*i*i),new(59,60,39),angle);
                }
                break;
            case 41: Derrick(); break;
            case 49:
                Pipe(Rust,new(0,-128,-507),new(0,-128,253),52,16);
                foreach(int z in new[]{-506,-345,-60,249}) {
                    Pipe(Steel,new(0,-128,z-8),new(0,-128,z+8),61,16);
                    if(z is -506 or 249) {
                        Box(Finish.Concrete,new(0,-22,z),new(176,44,99));
                        foreach(int s in new[]{-1,1}) Box(Yellow,new(s*70,-119,z),new(17,172,52));
                    }
                }
                break;
            case 14:
            case 160:
                float bottom=group==14?821:1286;
                float radius=group==14?266:142;
                Strut(Steel,new(0,bottom,0),new(0,-681,0),radius,radius*.88f,18);
                for(int j=0;j<5;j++) {
                    float y=-631+j*340;
                    Pipe(j%2==0?Rust:Alloy,new(0,y,0),new(0,y+38,0),radius*1.04f,18);
                }
                Pipe(Rust,new(0,-680,0),new(0,-742,0),radius*.94f,18);
                for(int i=0;i<10;i++) {
                    float a=i*Tau/10;
                    V dir=new(MathF.Sin(a),0,MathF.Cos(a));
                    Pipe(Yellow,dir*radius-Y*690,dir*radius-Y*769,8,4);
                }
                Pipe(Steel,new(-30,-710,0),new(-30,-814,0),10);
                Box(Finish.Beacon,new(-30,-820,0),new(30,30,30));
                break;
            default: throw new ArgumentOutOfRangeException(nameof(group));
        }
    }
}
