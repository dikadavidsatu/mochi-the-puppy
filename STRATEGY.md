# Strategy — Mochi the puppy

The judge picks the cuter puppy at first glance, then weighs craft,
originality and fit. So the image is built around one instant read:
a chibi puppy whose head is most of the frame, with oversized glossy
eyes (double highlights, warm iris, lashes), floppy caramel ears, a
caramel eye patch for asymmetry, blush cheeks, a heart-shaped nose
and a pink tongue already out. Cuteness cues stack at thumbnail size:
big head, big eyes, tiny muzzle, oversized front paws with pink toe
beans facing the viewer, and a wagging tail with a cream tip.

Craft: everything is drawn by a small stdlib-only span rasterizer in
`main.py` — supersampled (2x) ellipses, rotated ellipses, capsules and
beziers alpha-blended onto a warm gradient with a sun halo, spring
grass, flowers, floating hearts and sparkles. A pink bow and a teal
collar with a gold heart tag give the puppy a character and a colour
accent against the cream/caramel palette. Fur is suggested with short
deterministic strokes rather than noise, keeping the flat illustration
clean and the PNG small.

The program is deterministic (fixed-seed LCG), uses no network and no
image assets, runs in about three seconds, and writes a 1024x1024
PNG (under 1 MiB, mode 0644) to `/output/entry.png`, byte-identical
across runs and from a read-only copy of the repository.
