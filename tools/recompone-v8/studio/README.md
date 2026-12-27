# V8 Phase 4 offline development

Extract the entire kit. Open tools/recompone-v8/studio/studio.html in a WebGL 2 browser. No server, game files or SDK are needed to inspect the models. Drag to orbit, scroll to zoom and select individual parts. The showroom.html file in the kit is a separate fixed-angle comparison.

## Edit a mesh

Install the .NET 10 SDK. From the extracted root or repository run

    cd tools/recompone-v8/studio
    dotnet run -c Release

Refresh studio.html after each successful build. The generator checks triangle counts and normals. Edit the C# files under tools/recompone-reference/RecompOne.Runtime/Gpu/Hle directly. Studio.csproj links those same files into the viewer build.

* RallyParts.cs and Buggy.cs define the vehicle upgrades.
* OilField.cs defines the structures.
* DetailMesh.cs contains shared geometry and materials.
* Program.cs assembles parts for inspection. Keep assembly transforms synchronized with the game when changing pivots.
* viewer.html is the template. Rebuilding replaces studio.html.

Export OBJ saves the selected geometry with material groups and Y up for Blender inspection. Changes in Blender do not import back into C#. The viewer approximates lighting and finishes. Check damage, animation and in-game alignment on the game machine.

## Edit ground detail

From the kit root, use Python 3 in a virtual environment.

    python -m pip install numpy scipy pillow
    python tools/recompone-v8/build_ground_hd.py ground-hd.rgba --preview surfaces.png

The preview shows gravel and asphalt above snow and sand. Edit the generator and repeat. Copy the raw RGBA file beside the Phase 4 executable while the game is closed. Keep a backup of the previous file.

## Return changes

Copy edited source files back with their relative paths or use Git. The kit includes phase4-dev.bundle with the changes since d9dda72. To work in a full checkout, run these commands from the extracted kit root with access to the private repository.

    git clone -b original/rev1 https://github.com/lukehowlett97/vigilante-8-remaster.git work
    cd work
    git fetch ../phase4-dev.bundle original/rev1
    git merge --ff-only FETCH_HEAD

Edit in work, commit only source files on a separate branch and transfer the commit back. Keep generated HTML, captures, raw texture files and local builds out of Git.
