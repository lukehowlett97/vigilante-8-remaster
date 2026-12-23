using V = System.Numerics.Vector3;

namespace RecompOne.Runtime.Hle;

internal sealed partial class DetailMesh
{
    internal static readonly bool Phase4 =
        Environment.GetEnvironmentVariable("RECOMPONE_RALLY_2026") == "1";
    const Finish Gold=Finish.Gold, Ivory=Finish.Ivory, Graphite=Finish.Graphite;

    // All dimensions follow the caller's local axle. Both road faces are
    // built because the guest can mirror wheels or reuse a shared mesh.
    void RallyWheel(V p,V axle,float radius,float width,bool spare)
    {
        float h=width*.5f;
        Ring(Rubber,p,axle,.965f*radius,.965f*radius,-.82f*h,.82f*h,40);
        for(int i=0;i<32;i++) {
            float a=Tau*i/32;
            V r=Y*MathF.Cos(a)+V.Cross(axle,Y)*MathF.Sin(a);
            V d=V.Cross(axle,r)*radius;
            V crown=p+r*radius;
            foreach(int s in new[]{-1,1}) {
                V q=crown+axle*(s*h*.82f)-d*.045f;
                V inner=crown+axle*(s*h*.035f);
                Quad(Graphite,inner-d*.072f,inner+d*.072f,q+d*.072f,q-d*.072f,r,r);
                Quad(Black,q-d*.072f,q+d*.072f,q+d*.072f-r*radius*.06f,q-d*.072f-r*radius*.06f);
            }
        }
        foreach(int s in new[]{-1,1}) {
            if(spare && s>0) continue;
            V side=axle*s;
            void Band(Finish f,float r0,float r1,float z0,float z1,int n=32) =>
                Ring(f,p,side,radius*r0,radius*r1,h*z0,h*z1,n);
            Band(Rubber,.965f,.92f,.82f,.96f);
            Band(Graphite,.92f,.83f,.96f,1);
            Band(Rubber,.83f,.58f,1,1);
            Band(Ivory,.795f,.822f,1.007f,1.007f);
            Band(Graphite,.58f,.54f,1,1.03f);
            Band(Chrome,.54f,.49f,1.03f,1.03f);
            Band(Gold,.49f,.46f,1.03f,.89f);
            Band(Black,.005f,.46f,.88f,.88f);
            Band(Finish.Steel,.20f,.39f,.9f,.9f,24);
            Band(Gold,.20f,.16f,1,1.09f,20);
            Band(Graphite,.005f,.16f,1.09f,1.09f,20);
            Band(Chrome,.005f,.085f,1.11f,1.11f,12);
            for(int i=0;i<6;i++) {
                float a=Tau*i/6;
                V r=Y*MathF.Cos(a)+V.Cross(side,Y)*MathF.Sin(a);
                V t=V.Cross(side,r)*radius;
                V root=p+side*h*1.065f+r*radius*.16f;
                V tip=p+side*h*.98f+r*radius*.49f;
                foreach(int fork in new[]{-1,1}) {
                    V w=t*fork;
                    Quad(Gold,root,root+w*.059f,tip+w*.142f,tip+w*.084f);
                    Quad(Alloy,root+w*.059f,root+w*.072f,tip+w*.155f,tip+w*.142f);
                }
                Ring(Chrome,p+r*radius*.126f,side,.001f,radius*.022f,h*1.115f,h*1.115f,6);
            }
        }
    }

    void Fender(int s,float z)
    {
        V At(float a,float r,float x)=>new(x*s,27-MathF.Sin(a)*r,z+MathF.Cos(a)*r);
        for(int i=0;i<24;i++) {
            float a=.28f+i*(MathF.PI-.56f)/24,b=.28f+(i+1)*(MathF.PI-.56f)/24;
            Quad(Graphite,At(a,39,86),At(a,44,85),At(b,44,85),At(b,39,86));
            Quad(Graphite,At(a,44,85),At(a,46,70),At(b,46,70),At(b,44,85));
            Quad(Black,At(a,39,86),At(a,39,75),At(b,39,75),At(b,39,86));
            if(i%4==1)
                Ring(Alloy,At(a,41.5f,86),s*X,.01f,1,0,0,6);
        }
    }

    void Crown(float start,float end)
    {
        V Roof(float x,float z)=>new(53*x,-84+5*x*x,z);
        V N(float x)=>V.Normalize(new V(.19f*x,-1,0));
        for(int i=-6;i<6;i++) {
            float a=i/6f,b=(i+1)/6f;
            Quad(Ivory,Roof(a,start),Roof(a,end),Roof(b,end),Roof(b,start),N(a),N(b));
            foreach(float z in new[]{start,end})
                Quad(Ivory,Roof(a,z),Roof(b,z),new(53*b,-76,z),new(53*a,-76,z));
        }
        foreach(int s in new[]{-1,1})
            Box(Ivory,new(52*s,-78,(start+end)/2),new(3,4,end-start));
    }

    void Spot(V p,float r)
    {
        Ring(Graphite,p,Z,r,r,-r*.65f,0,16);
        Ring(Black,p,-Z,.01f,r,r*.65f,r*.65f,16);
        Ring(Chrome,p,Z,r*.82f,r,0,0,16);
        Ring(Finish.Lamp,p,Z,.01f,r*.82f,0,0,16);
        Box(Graphite,p+Z,new(1,1.75f*r,.7f));
        Box(Graphite,p+Z,new(1.75f*r,1,.7f));
    }

    void RallyFront()
    {
        Box(Graphite,new(0,-44,123),new(46,7,47),.05f);
        Box(Black,new(0,-44,147),new(40,5,2));
        Box(Chrome,new(0,-47,147),new(44,1,2));
        Box(Graphite,new(0,20,168),new(110,9,18));
        for(int i=-3;i<=3;i++) Box(Black,new(i*12,20,178),new(7,5,1));
        foreach(int s in new[]{-1,1}) {
            Spot(new(s*18,-10,189),10);
            Box(Gold,new(s*65,-33,167),new(8,2,8));
            for(int i=0;i<4;i++) Box(Black,new(s*49,-39,109+i*6),new(11,2,3));
        }
    }

    void RallyRear()
    {
        // Rack and louvres belong to the tail panel so damage removes them.
        foreach(float z in new[]{-121,-68,-9}) {
            Box(Graphite,new(0,-88,z),new(100,3,5));
            foreach(int s in new[]{-1,1}) Box(Black,new(41*s,-85,z),new(6,6,6));
        }
        foreach(int s in new[]{-1,1}) {
            Box(Graphite,new(48*s,-91,-65),new(4,6,121));
            Box(Gold,new(50*s,-92,-65),new(1,1.5f,117));
            // Reserve the outer lanes for the original weapon mounts.
            Spot(new(10*s,-96,-4),8);
            V p=new(s*53,22,-176);
            Ring(Chrome,p,-Z,5,5,-21,0,16);
            Ring(Alloy,p,-Z,3.8f,5,0,0,16);
            Ring(Black,p,-Z,.01f,3.8f,-.5f,-.5f,16);
            Box(Graphite,new(s*43,13,-168),new(7,17,8));
            Box(Finish.Red,new(s*43,20,-173),new(5,3,3));
            Box(Graphite,new(s*56,-7,-162),new(24,2,5));
        }
        Box(Graphite,new(0,-80,-141),new(110,4,14));
        for(int i=0;i<4;i++) {
            float z=-143-4*i;
            Box(Graphite,new(0,-70+8*i,z),new(105+5*i,2,9),.18f);
        }
        Box(Black,new(-24,-3,-161),new(24,7,1));
        // A raised, two-loop badge on the rear plate.
        foreach(int y in new[]{-4,-2})
            Ring(Ivory,new(-24,y,-162),-Z,.62f,1.44f,0,0,8);
        foreach(int s in new[]{-1,1})
            Box(Gold,new(-24+s*6,-3,-162),new(6,.75f,.5f));
    }
}
