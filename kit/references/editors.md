# The same look by hand

The After Effects and CapCut parts come from two tutorials that were transcribed and read. The Premiere and DaVinci parts are adapted from the same method using standard tools and were not tested here.

## After Effects

Source: Vane Motion, a rebuild of a MagnatesMedia intro (youtube.com/watch?v=6aOGHi-ctWg).

1. Import the PSD as Composition, Editable Layer Styles. Turn every layer 3D.
2. 50 mm camera, parented to a 3D null. Animate the null, not the camera.
3. A second null above the first, so the vertical move and the push have separate keyframes. In the tutorial: Y from -650 with 80 % influence, then Z to about -2040 with 65 %.
4. Background layers at Z 1000. Foreground near Z -2700, scaled to about 60 %.
5. Three keyframes for a push: big move, then a small one (-3900, then -4000), so it brakes gradually. Continuous handles, 50 % influence.
6. CC RepeTile with Unfold where the plate runs out at the edges.
7. Rain: CC Rainfall on a 3D solid, 1000 drops, scene depth 2000, speed 5000, soft light.
8. An adjustment layer above the sky separates it from the 3D space below, so the sky does not need a huge scale.
9. Motion blur on for all visible layers.

`engine/export_ae.py` writes a script that builds the comps, 3D layers, camera and keyframes from a scene file. File > Scripts > Run Script File. It has not been run in a real copy of After Effects yet.

One take by hand: put every scene into ONE comp, 1200 to 1800 px apart on X, with one wall and one floor behind all of them. Animate only the camera null. Position keyframes at 50 / 50 influence, 1.4 to 1.9 s apart, separate dimensions, and start the next axis moving before the last one stops. In the Graph Editor (speed graph) the curve must be round hills that overlap. A spike or a flat zero is a jolt.

For a picture that becomes a painting: precompose the live shot, place the precomp in the set at the size where it fills the camera, and fade a painted still (Find Edges on Multiply plus a warm Tint is a start) over it while the camera pulls out. Not tested by hand here; the kit does it with `engine/wake.py`.

## CapCut Pro

Source: a CapCut parallax tutorial (youtube.com/watch?v=T8oJ1MG03XA). CapCut has no real camera, so depth is faked with scale.

1. Cut out every subject as PNG.
2. Put the backgrounds of two scenes side by side, select both, make a compound clip. One background move then travels between scenes.
3. Each PNG on its own track. Keyframe transform at the SAME start and end time on all of them.
4. Nearer layers grow more. Starting point: background 100 to 108 %, middle 100 to 118 %, front 100 to 160 % and leaving through the bottom of the frame.
5. Blur 4 to 5 on the front layer, 2 to 3 on the background.
6. Text track under the subject track, with glow.
7. Next scene's layers start before the last ones have left.
8. Ease with the curve editor on every keyframe pair.

The percentages in step 4 are a starting point from this kit, not from the tutorial.

## Premiere Pro

1. One track per layer, PNG with alpha, nested per scene.
2. Position and Scale keyframes, Ease In and Ease Out, then pull the velocity handles by hand. For depth use the scale ratios above.
3. Add the Transform effect in place of Motion when you want motion blur: untick Use Composition's Shutter Angle, set 180.
4. Gaussian Blur on the front and back layers. Tick Repeat Edge Pixels on the background only.
5. For real perspective, build the shot in After Effects and bring it in by Dynamic Link.

## DaVinci Resolve (Fusion)

1. One MediaIn per layer, each into an ImagePlane3D.
2. All planes into a Merge3D. Add Camera3D. Renderer3D after it.
3. Set each plane's Z in its Transform tab. Scale it up until it fills the frame again.
4. Animate only Camera3D. Edit the curves in the Spline page.
5. Motion blur is in the Settings tab of Renderer3D.
