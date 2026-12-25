# Separate incumbent light rollback precision observation

Not introduced or changed by R24. No production action requested.

Actual frozen R23 emitted CPU and GPU-capable modules at 2fcedfb:
create an unbound spot with direction [0.161, 0.97, 1.18],
position [0,0,0], color [1,1,1], intensity 1, range 4,
innerAngle 0.2, outerAngle 0.45. Save exportSceneJson().
Call updateSpot(id, { color: [0,1,0], castShadow: { near: 0 } }).
It rejects, and color/shadow state are restored, but the stored
normalized direction changes in the next export:

  before [0.10481937,0.63152045,0.76824135]
  after  [0.10481938,0.6315205,0.7682414]

Both actual modules reproduce. This is the existing R5 rollback's
call to validating and normalizing set_light on already normalized
f32 values. It is not evidence of a visible pixel difference.
R24 deliberately preserves this existing rollback path; a future
exact native transactional light edit may address the precision
corner separately if justified.
