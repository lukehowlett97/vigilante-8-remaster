using RecompOne.Runtime.Hle;
using System.Numerics;
using System.Text.Json;
using System.Reflection;
using V = System.Numerics.Vector3;

Environment.SetEnvironmentVariable("RECOMPONE_RALLY_2026","1");
var models = new List<object>();

void Model(string name, params (string Part, int Group, float Scale, V Offset)[] parts)
{
    var meshes = new List<object>();
    foreach(var part in parts)
    {
        var mesh = new DetailMesh(part.Group);
        if(mesh.Indices.Count==0 || mesh.Indices.Count%3!=0)
            throw new InvalidDataException(part.Part);
        var data = new List<float>();
        foreach(int index in mesh.Indices)
        {
            var v = mesh.Points[index];
            var p = v.Position*part.Scale + part.Offset;
            var n = v.Normal;
            if(!float.IsFinite(p.LengthSquared()+n.LengthSquared()) || MathF.Abs(n.Length()-1)>.001f)
                throw new InvalidDataException($"Invalid vertex in {part.Part}");
            data.AddRange([p.X,p.Y,p.Z,n.X,n.Y,n.Z,(int)v.Surface]);
        }
        var bytes = new byte[data.Count*sizeof(float)];
        Buffer.BlockCopy(data.ToArray(),0,bytes,0,bytes.Length);
        meshes.Add(new {name=part.Part,group=part.Group,data=bytes});
        Console.WriteLine($"{name} / {part.Part}  {mesh.Indices.Count/3:N0} triangles");
    }
    models.Add(new {name,meshes});
}

// Same local pivots as ClydeContract. Group transforms remain independent.
foreach(bool buggy in new[]{false,true})
{
    V body=buggy ? new V(0,-12757,143)/256 : new V(0,-7711,-5095)/256;
    float scale=buggy?.5f:1;
    V Wheel(int side,bool front) => buggy ?
        new V(side*14461,front?-4732:-5834,front?26239:-16428)/256 :
        new V(side<0?-18973:19008,-2583,front?24785:-25010)/256;
    Model(buggy?"Sheila · Buggy":"Clyde · Clydesdale",
        ("Front",buggy?30:3,scale,body),("Cabin",buggy?31:8,scale,body),
        ("Rear",buggy?32:10,scale,body),
        ("Front left",buggy?100:105,.25f,Wheel(-1,true)),
        ("Front right",buggy?100:105,.25f,Wheel(1,true)),
        ("Rear left",buggy?106:105,.25f,Wheel(-1,false)),
        ("Rear right",buggy?106:105,.25f,Wheel(1,false)));
}
foreach(int id in new[]{14,15,23,31,32,41,49,160})
    Model($"Oil Fields · {id}",("Structure",200+id,1,V.Zero));

using var template = new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("viewer.html")!);
string output=Path.GetFullPath(args.Length>0?args[0]:"studio.html");
Directory.CreateDirectory(Path.GetDirectoryName(output)!);
File.WriteAllText(output,template.ReadToEnd().Replace("__DATA__",JsonSerializer.Serialize(
    new {models,materials=Enum.GetNames<DetailMesh.Finish>()})));
Console.WriteLine(output);

// The isolated model generator needs only the tail-light geometry switch.
namespace RecompOne.Runtime.Hle
{
    internal static class DetailRenderer { internal static readonly bool Lighting=true; }
}
