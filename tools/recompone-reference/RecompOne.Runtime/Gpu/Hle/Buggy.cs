using V = System.Numerics.Vector3;

namespace RecompOne.Runtime.Hle;

// Sheila's three separately damageable groups share one local origin.
// Use rolled sheet sections for the body and an exposed tubular subframe.
internal sealed partial class DetailMesh
{
    const Finish Orange=Finish.Tangerine;

    void BuggyShell(params (float z,float w,float top,float bottom)[] sections)
    {
        foreach(int sign in new[]{-1,1}) {
            V[] Slice((float z,float w,float top,float bottom) t)
            {
                V At(float x,float y)=>new(x*sign,y,t.z);
                return [At(0,t.top),At(15,t.top),At(22,t.top),At(t.w*.75f,t.top+2),
                    At(t.w*.93f,t.top+6),At(t.w,t.top+14),At(t.w,t.bottom-9),
                    At(t.w-6,t.bottom),At(0,t.bottom)];
            }
            var a=Slice(sections[0]);
            foreach(var section in sections.AsSpan(1)) {
                var b=Slice(section);
                for(int j=1;j<a.Length;j++) {
                    Finish f=j switch {1=>Graphite,2=>Ivory,8=>Black,_=>Orange};
                    Quad(f,a[j-1],b[j-1],b[j],a[j]);
                }
                a=b;
            }
        }
    }

    // Fixed wishbones sit inside the tyre sidewalls so steering and wheel
    // travel stay entirely on the independent wheel transforms.
    void Wishbone(int sign,float z,float y)
    {
        V hub=new(96*sign,y,z);
        foreach(int s in new[]{-1,1})
            Pipe(Steel,new(43*sign,y-13,z+s*36),hub,5);
        Pipe(Chrome,new(58*sign,0,z-16),hub,4);
        for(int i=0;i<6;i++) {
            V a=V.Lerp(new(58*sign,0,z-16),hub,.17f+.095f*i);
            Pipe(Finish.Stripe,a,a+new V(sign,2,0),7);
        }
    }

    void BuggyFront()
    {
        BuggyShell((82,94,-48,46),(125,87,-46,49),(192,73,-34,53),(253,62,-17,54));
        Box(Orange,new(0,17,253),new(117,61,6));
        Box(Black,new(0,26,257),new(99,25,4));
        for(int i=-3;i<=3;i++) Box(Alloy,new(i*12,26,260),new(3,20,2));
        Pipe(Chrome,new(-74,47,270),new(74,47,270),4);
        foreach(int s in new[]{-1,1}) {
            Pipe(Chrome,new(s*71,47,270),new(s*89,29,204),4);
            Pipe(Black,new(s*48,47,270),new(s*48,44,240),5);
            Wishbone(s,204,64);
            for(int i=0;i<8;i++) {
                float a=i/8f, b=(i+1)/8f;
                V Guard(float t,float x)=>new(x*s,8+12*(2*t-1)*(2*t-1),145+t*111);
                Quad(Orange,Guard(a,89),Guard(a,136),Guard(b,136),Guard(b,89));
                Quad(Graphite,Guard(a,136),Guard(a,136)+Y*5,Guard(b,136)+Y*5,Guard(b,136));
            }
            // Raised headlamp pods and short swept front guards.
            Pipe(Orange,new(s*70,0,155),new(s*101,-9,229),16,12);
            Spot(new(s*101,-10,252),17);
            Pipe(Graphite,new(s*100,-10,219),new(s*101,-10,244),17,12);
            Box(Finish.Amber,new(s*101,10,244),new(21,5,5));
            Pipe(Chrome,new(s*85,13,135),new(s*105,30,195),5);
            Box(Graphite,new(s*43,-42,147),new(24,5,32),-.14f);
            for(int i=0;i<4;i++) Box(Alloy,new(s*43,-46+i,136+i*7),new(21,2,2));
        }
    }

    void BuggyCockpit()
    {
        BuggyShell((-71,94,-47,42),(0,99,-43,45),(82,94,-48,46));
        Pane(new(-60,-102,84),new(60,-102,84),new(90,-45,111),new(-90,-45,111));
        Pipe(Graphite,new(-90,-46,110),new(90,-46,110),4);
        Box(Graphite,new(0,-113,16),new(134,9,136),-.125f);
        Box(Orange,new(0,-118,16),new(122,3,136),-.125f);
        Box(Black,new(0,-120,16),new(29,3,136),-.125f);
        foreach(int s in new[]{-1,1}) {
            V aft=new(66*s,-118,-49), front=new(60*s,-102,84);
            Pane(aft,front,new(90*s,-45,110),new(91*s,-45,-68));
            Pipe(Graphite,aft,front,5);
            Pipe(Orange,front,new(90*s,-45,110),5);
            Pipe(Graphite,aft,new(94*s,-40,-70),7);
            Pipe(Chrome,new(94*s,-43,-68),new(94*s,-43,93),3);
            Pipe(Black,new(92*s,-42,63),new(111*s,-55,62),3);
            Box(Graphite,new(114*s,-57,62),new(17,13,7));
            Box(Glass,new(114*s,-57,58),new(14,10,1));
            Pipe(Chrome,new(98*s,35,86),new(114*s,39,56),4);
            Pipe(Chrome,new(114*s,39,56),new(114*s,39,-44),4);
            Pipe(Chrome,new(114*s,39,-44),new(91*s,35,-59),4);
            Box(Graphite,new(99*s,-12,4),new(3,18,100));
            for(int i=0;i<5;i++) Box(Orange,new(101*s,-12,17-i*12),new(4,22,5),.34f);
        }
    }

    void BuggyRear()
    {
        BuggyShell((-208,110,-56,0),(-169,122,-68,-5),(-110,116,-61,-3),(-71,94,-47,42));
        Pane(new(-66,-117,-48),new(66,-117,-48),new(90,-59,-123),new(-90,-59,-123));
        Box(Graphite,new(0,-119,-56),new(148,7,41));
        Box(Orange,new(0,-121,-61),new(150,5,33));
        Box(Finish.Red,new(0,-118,-79),new(55,4,3));
        Box(Orange,new(0,-26,-207),new(218,47,6));
        Box(Graphite,new(0,-26,-211),new(204,34,4));
        Box(Black,new(0,15,-168),new(112,56,74));
        for(int i=0;i<6;i++) Box(Steel,new(0,1+i*7,-207),new(99,3,6));
        for(int i=0;i<5;i++) Box(Alloy,new(0,-38+i*6,-215),new(84,2,4));
        Box(Graphite,new(0,-25,-218),new(36,22,3));
        foreach(int y in new[]{-29,-21})
            Ring(Gold,new(0,y,-220),-Z,2.5f,5,0,0,12);
        Pipe(Chrome,new(-65,49,-221),new(65,49,-221),4);
        foreach(int s in new[]{-1,1}) {
            Wishbone(s,-129,54);
            Pipe(Graphite,new(s*68,-116,-49),new(s*91,-59,-133),6);
            Pipe(Orange,new(s*68,-116,-49),new(s*91,-46,-68),7);
            Pipe(Chrome,new(s*65,49,-221),new(s*94,0,-201),4);
            Pipe(Chrome,new(s*65,49,-221),new(s*48,-10,-220),4);
            Pipe(Chrome,new(s*51,32,-184),new(s*42,30,-243),8,12);
            V tip=new(s*42,30,-246);
            Ring(Chrome,tip,-Z,8,8,-11,0,16);
            Ring(Alloy,tip,-Z,6,8,0,0,16);
            Ring(Black,tip,-Z,.01f,6,-1,-1,16);
            foreach(int x in new[]{63,88}) {
                V p=new(x*s,-26,-216);
                Ring(Chrome,p,-Z,10,12,0,0,16);
                Ring(Finish.Red,p,-Z,6,10,0,0,16);
                Ring(x==88?Finish.Amber:Finish.TailLed,p,-Z,.01f,6,0,0,12);
            }
            Pipe(Graphite,new(s*79,-57,-182),new(s*79,-81,-190),4);
            Box(Orange,new(s*100,-82,-188),new(5,19,37),.13f);
        }
        Box(Graphite,new(0,-83,-189),new(202,6,28),.13f);
        Box(Ivory,new(0,-84,-203),new(195,3,2));
    }
}
