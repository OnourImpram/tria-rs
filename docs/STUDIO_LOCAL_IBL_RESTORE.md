# Studio local HDR lighting

In Studio, loading a valid local HDR environment for lighting records the two
independent original native lighting options on the first successful load.
Subsequent successful local HDR loads replace only the active local environment;
a malformed file does not change the current or saved original lighting.

The environment panel persistently reports the actual native local HDR dimensions
and exposes a restore control only for the active local source. Restoring the
original lighting uses the current finite IBL intensity and restores both saved
options, including their absence. This camera-independent operation does not
record a scene edit, change the selected node, or clear undo/redo history. A
camera reset is not a lighting restore. The button is keyboard-accessible and
does not become an extra tab stop while inactive or busy. This is a Studio
interaction contract, not a new public Web SDK lighting API or a scene export
format change.
