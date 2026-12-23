using System.Numerics;
using V = System.Numerics.Vector3;

namespace RecompOne.Runtime.Hle;

// Local XOBF coordinates. +Z is the grille and Y increases downwards.
// The original game owns the pivots and switches each panel independently.
internal sealed partial class DetailMesh
{
    internal enum Finish { Paint, Glass, Chrome, Rubber, Alloy, Lamp, Amber, Red, Black, Stripe, Leather, Steel, Oxide, Yellow, Pine, Sage, Rock, Sand, Bark, Concrete, Beacon, TailLed, Gold, Ivory, Graphite, Tangerine }
    internal readonly record struct Point(V Position, V Normal, Finish Surface);
    readonly List<Point> corners = [];
    internal readonly List<Point> Points = [];
    internal readonly List<int> Indices = [];
    static readonly V X = V.UnitX, Y = V.UnitY, Z = V.UnitZ;
    const float Tau = MathF.Tau;
    const Finish Paint=Finish.Paint, Glass=Finish.Glass, Chrome=Finish.Chrome,
        Black=Finish.Black, Rubber=Finish.Rubber, Alloy=Finish.Alloy;

    void Quad(Finish f, V a, V b, V c, V d, V? first=null, V? last=null)
    {
        V n = V.Normalize(V.Cross(b-a, d-a));
        Point p = new(a,first??n,f), q = new(b,first??n,f),
              r = new(c,last??n,f), s = new(d,last??n,f);
        corners.Add(p); corners.Add(q); corners.Add(r);
        corners.Add(p); corners.Add(r); corners.Add(s);
    }

    void Box(Finish f, V center, V size, float angle=0)
    {
        var rot = Matrix4x4.CreateRotationX(angle);
        V x=X*size.X/2, y=V.TransformNormal(Y*size.Y/2,rot), z=V.TransformNormal(Z*size.Z/2,rot);
        void Face(V a,V b,V c) {
            V p=center+c;
            Quad(f,p-a-b,p+a-b,p+a+b,p-a+b);
            p=center-c;
            Quad(f,p-a+b,p+a+b,p+a-b,p-a-b);
        }
        Face(x,y,z); Face(y,z,x); Face(z,x,y);
    }

    // Revolve a profile about a local axle. Rounded shoulders use smooth radial normals.
    void Ring(Finish f,V center,V axis,float r,float outer,float lo,float hi,int count=32)
    {
        V u=Y, v=V.Cross(axis,Y);
        V Dir(float a)=>u*MathF.Cos(a)+v*MathF.Sin(a);
        for(int i=0;i<count;i++) {
            V a=Dir(Tau*i/count), b=Dir(Tau*(i+1)/count);
            V m=center+axis*lo, n=center+axis*hi;
            if (lo==hi)
                Quad(f,m+a*r,m+a*outer,n+b*outer,n+b*r);
            else {
                V Normal(V t)=>V.Normalize(t*(hi-lo)+axis*(r-outer));
                Quad(f,m+a*r,n+a*outer,n+b*outer,m+b*r,Normal(a),Normal(b));
            }
        }
    }

    void Wheel(V p,V axle,float radius,float width,bool spare)
    {
        if (Phase4) {
            RallyWheel(p,axle,radius,width,spare);
            return;
        }
        float h=width/2;
        Ring(Rubber,p,axle,.96f*radius,.96f*radius,-h*.81f,h*.81f);
        for(int i=0;i<36;i++) {
            float a=i*Tau/36;
            V t=Y*MathF.Cos(a)+V.Cross(axle,Y)*MathF.Sin(a);
            V b=V.Cross(axle,t)*radius*.064f;
            V q=p+t*radius;
            Quad(Rubber,q-b-axle*h*.8f,q+b-axle*h*.8f,q+b+axle*h*.8f,q-b+axle*h*.8f);
            Quad(Black,q-b-axle*h*.8f,q-b+axle*h*.8f,q-b+axle*h*.8f-t*radius*.055f,q-b-axle*h*.8f-t*radius*.055f);
        }
        foreach(int s in new[]{-1,1}) {
            if(spare && s==1) continue;
            V side=axle*s;
            Ring(Rubber,p,side,radius*.96f,radius*.86f,h*.81f,h);
            Ring(Rubber,p,side,radius*.56f,radius*.86f,h,h);
            Ring(Chrome,p,side,radius*.49f,radius*.56f,h,h);
            Ring(Black,p,side,.01f,radius*.49f,h*.83f,h*.83f);
            Ring(Chrome,p,side,.01f,radius*.17f,h*1.08f,h*1.08f,16);
            Ring(Black,p,side,.01f,radius*.09f,h*1.09f,h*1.09f,12);
            Ring(Alloy,p,side,radius*.76f,radius*.776f,h*1.01f,h*1.01f);
            Ring(Chrome,p,side,radius*.41f,radius*.49f,h*.83f,h);
            Ring(Black,p,side,radius*.56f,radius*.62f,h,h*1.05f);
            for(int i=0;i<8;i++) {
                float a=Tau*i/8;
                V d=Y*MathF.Cos(a)+V.Cross(side,Y)*MathF.Sin(a);
                V w=V.Cross(side,d)*radius*.055f;
                V start=p+side*h*1.08f+d*radius*.14f,end=p+side*h+d*radius*.5f;
                Quad(Alloy,start-w,start+w,end+w*.62f,end-w*.62f);
                Quad(Chrome,start-w+side*.1f,start-w*.6f+side*.1f,end-w*.22f+side*.1f,end-w*.62f+side*.1f);
                Ring(Black,p+d*radius*.125f,side,.001f,radius*.025f,h*1.10f,h*1.10f,6);
            }
        }
    }

    // Curved, tinted panes with smoothly changing normals across the glass.
    void Pane(V a,V b,V c,V d)
    {
        V n=V.Normalize(V.Cross(b-a,d-a));
        if(V.Dot(n,(a+b+c+d)/4+Y*38)<0) n=-n;
        V u=V.Normalize(b-a),v=V.Normalize(d-a);
        Point At(float x,float y)
        {
            V p=V.Lerp(V.Lerp(a,b,x),V.Lerp(d,c,x),y);
            float bulge=16*x*(1-x)*y*(1-y);
            return new(p+n*bulge,V.Normalize(n+u*((x-.5f)*.24f)+v*((y-.5f)*.21f)),Glass);
        }
        for(int i=0;i<14;i++) for(int j=0;j<6;j++) {
            Point p=At(i/14f,j/6f),q=At((i+1)/14f,j/6f);
            Point r=At((i+1)/14f,(j+1)/6f),t=At(i/14f,(j+1)/6f);
            corners.Add(p); corners.Add(q); corners.Add(r);
            corners.Add(p); corners.Add(r); corners.Add(t);
        }
    }

    void Body(float a,float b)
    {
        (float x,float y)[] profile=[(0,-38),(52,-38),(62,-37),(68,-33),
            (71,-25),(72,-12),(69,5),(65,14),(57,18),(0,18)];
        foreach(int s in new[]{-1,1}) {
            V At(int i,float z)=>new(profile[i].x*s,profile[i].y,z);
            V Normal(int i) {
                V d=At(Math.Min(i+1,profile.Length-1),0)-At(Math.Max(i-1,0),0);
                return V.Normalize(V.Cross(d,Z))*s;
            }
            for(int i=1;i<profile.Length;i++)
                Quad(Paint,At(i-1,a),At(i-1,b),At(i,b),At(i,a),Normal(i-1),Normal(i));
            void Trim(Finish f,float x,float y,float h) =>
                Box(f,new(x*s,y,(a+b)/2),new(2,h,b-a));
            Trim(Chrome,71,-26,1.6f);
            Trim(Chrome,73,-21,.7f);
            Trim(Finish.Stripe,72,-17,6);
            if (Phase4) {
                Trim(Finish.Gold,73,-13,1.8f);
                Trim(Finish.Ivory,73,-11,1.3f);
            }
            Trim(Chrome,70,4,2);
            Trim(Black,66,14,4);
        }
    }

    void Cabin(float a,float b)
    {
        if (Phase4) Crown(a,b);
        else Box(Paint,new(0,-78,(a+b)/2),new(102,4,b-a));
        foreach(int s in new[]{-1,1}) {
            void Side(Finish f,float start,float end,float offset) {
                V top=new((51+offset)*s,-77,0),bottom=new((65+offset)*s,-37,0);
                Quad(f,top+Z*start,top+Z*end,bottom+Z*end,bottom+Z*start);
            }
            Pane(new(51*s,-77,a),new(51*s,-77,b),new(65*s,-37,b),new(65*s,-37,a));
            if(a<0) {
                Side(Black,-48,-43,2);
                Side(Chrome,-46,-45,2.3f);
                for(int i=0;i<4;i++)
                    Side(Alloy,-128+4*i,-127+4*i,2);
            }
            Side(Paint,a,a+4,1);
            Side(Paint,b-4,b,1);
            Box(Chrome,new(s*52,-77,(a+b)/2),new(2,2,b-a));
            Box(Chrome,new(s*65,-37,(a+b)/2),new(2,2,b-a));
        }
    }

    void Arch(float z)
    {
        foreach(int s in new[]{-1,1}) {
            if (Phase4) Fender(s,z);
            V At(float angle,float r,float x)=>new(x*s,27-MathF.Sin(angle)*r,z+MathF.Cos(angle)*r);
            for(int i=0;i<18;i++) {
                float a=.26f+i*(MathF.PI-.52f)/18,b=.26f+(i+1)*(MathF.PI-.52f)/18;
                Quad(Black,At(a,37,76),At(a,40,76),At(b,40,76),At(b,37,76));
                Quad(Black,At(a,1,73),At(a,38,73),At(b,38,73),At(b,1,73));
                Quad(Paint,At(a,40,76),At(a,42,69),At(b,42,69),At(b,40,76));
            }
        }
    }

    void Nose()
    {
        if (Phase4) RallyFront();
        Body(82,164); Arch(117);
        Pane(new(-51,-77,44),new(51,-77,44),new(65,-37,82),new(-65,-37,82));
        Box(Paint,new(0,-39,122),new(104,3,82));
        Box(Paint,new(0,-34,163),new(126,9,4));
        Box(Chrome,new(0,-12,165),new(139,40,5));
        Box(Black,new(0,-12,168),new(132,34,3));
        Box(Chrome,new(0,13,172),new(146,10,13));
        for(int i=-5;i<=5;i++) Box(Alloy,new(i*6,-11,170),new(2,27,2));
        foreach(int s in new[]{-1,1}) {
            Quad(Paint,new(48*s,-78,44),new(54*s,-78,44),new(68*s,-37,83),new(62*s,-37,83));
            Quad(Glass,new(51*s,-76,44),new(65*s,-37,82),new(65*s,-37,44),new(52*s,-73,44));
            Box(Finish.Stripe,new(13*s,-41,123),new(15,1,76));
            Box(Black,new(33*s,-7,181),new(5,50,9));
            Box(Finish.Amber,new(55*s,2,171),new(19,4,2));
            foreach(int x in new[]{43,59}) {
                V p=new(s*x,-14,171);
                Ring(Chrome,p,Z,6,8,0,0,20);
                Ring(Finish.Lamp,p,Z,.01f,6,0,0,20);
            }
        }
        for(int i=0;i<6;i++)
            Box(Black,new(0,-41,87+i*2),new(74,1,1));
        Box(Chrome,new(0,-27,184),new(69,4,5));
    }

    void Door()
    {
        Body(-44,82); Cabin(0,44);
        foreach(int s in new[]{-1,1}) {
            foreach(int z in new[]{-43,73}) {
                Box(Black,new(s*73,-14,z),new(1,23,1));
                Box(Black,new(s*71,3,z),new(1,11,1));
            }
            Box(Chrome,new(s*73,-10,53),new(1,2,18));
            Box(Chrome,new(s*73,-7,55),new(1,1,14));
            Box(Chrome,new(s*73,-22,-18),new(2,3,13));
            Box(Chrome,new(s*70,-43,49),new(17,2,3));
            Box(Paint,new(s*80,-46,51),new(10,9,6));
            Box(Glass,new(s*80,-46,47),new(9,7,2));
            Box(Black,new(s*74,16,15),new(12,3,106));
            Box(Finish.Leather,new(s*29,-47,6),new(32,40,10),-.13f);
            Box(Finish.Leather,new(s*29,-68,3),new(21,11,8));
        }
    }

    void Tail()
    {
        if (Phase4) RallyRear();
        Body(-155,-44); Cabin(-136,0); Arch(-78);
        Pane(new(-51,-77,-136),new(51,-77,-136),new(65,-36,-155),new(-65,-36,-155));
        Box(Paint,new(0,-11,-155),new(137,53,4));
        Box(Chrome,new(0,13,-161),new(146,10,11));
        Box(Black,new(0,12,-168),new(141,3,3));
        Box(Finish.Stripe,new(0,-16,-158),new(136,7,2));
        Box(Chrome,new(0,-35,-158),new(129,2,2));
        Box(Black,new(-24,-3,-158),new(30,11,2));
        Box(Alloy,new(-24,-3,-160),new(25,8,2));
        Box(Black,new(0,-36,-159),new(110,2,2));
        Box(Finish.Red,new(0,-77,-138),new(32,3,3));
        foreach(int s in new[]{-1,1}) {
            Quad(Paint,new(s*52,-77,-136),new(s*46,-77,-136),new(s*57,-36,-156),new(s*66,-36,-156));
            Quad(Paint,new(51*s,-77,-136),new(65*s,-36,-155),new(65*s,-36,-136),new(52*s,-74,-136));
            Box(Chrome,new(s*41,-84,-62),new(2,2,136));
            foreach(int z in new[]{-123,-6}) Box(Black,new(s*41,-82,z),new(4,6,6));
            Box(Chrome,new(s*56,-17,-159),new(23,19,3));
            for(int i=0;i<3;i++) Box(i==2?Finish.Amber:Finish.Red,new(s*(49+i*7),-17,-161),new(6,16,2));
            if(DetailRenderer.Lighting) {
                // Recessed red lenses with bright horizontal light bars.
                foreach(int y in new[]{-22,-17,-12})
                    Box(Finish.TailLed,new(s*52,y,-162.4f),new(11,1.5f,1));
            }
            if (!Phase4) Box(Black,new(s*52,21,-162),new(10,6,15));
        }
    }

    internal DetailMesh(int group)
    {
        switch(group) {
            case >= 200: OilField(group-200); break;
            case 30: BuggyFront(); break;
            case 31: BuggyCockpit(); break;
            case 32: BuggyRear(); break;
            case 3: Nose(); break;
            case 8: Door(); break;
            case 10: Tail(); Wheel(new V(21,-29,-170),Z,26,17,true); break;
            case 12: Wheel(V.Zero,Z,26,17,true); break;
            case >=100 and <110:
                (int r,int w)[] sizes=[(89,88),(103,78),(165,120),(165,256),(149,108),
                    (146,150),(108,148),(90,116),(120,146),(182,347)];
                var size=sizes[group-100];
                Wheel(group==109 ? -56.5f*X : V.Zero,X,size.r,size.w,false);
                break;
            default: throw new ArgumentOutOfRangeException(nameof(group));
        }
        // Project and light a shared corner only once. Preserve hard normals
        // and material boundaries even where two surfaces touch.
        var unique = new Dictionary<Point,int>();
        foreach(var point in corners) {
            if(!unique.TryGetValue(point,out int index)) {
                index=Points.Count;
                unique.Add(point,index);
                Points.Add(point);
            }
            Indices.Add(index);
        }
        corners.Clear();
        corners.TrimExcess();
    }
}
