# R28 point-shadow seam baseline (historical CLI evidence)

Real native R27 CLI on source checkout `9b6aebaf8e5c195afea3203ce166572433a1d08c`
was executed before the second workspace reset. The nine image/JSON/log files
were lost, so only the observed text results and exact scene generator are
recovered here. This is not a fresh run of the reconstructed test-only source.

| Case | RGB center (50,50) | RGB adjacent (51,50) |
|---|---:|---:|
| seam_open | 192 | 193 |
| seam_blocked | 192 | 193 |
| seam_unshadowed | 192 | 193 |
| away_open | 217 | 217 |
| away_blocked | 0 | 0 |
| floor_open | 237 | 237 |
| floor_blocked | 0 | 0 |
| spot_open | 192 | 193 |
| spot_blocked | 0 | 0 |

All three RGB channels equal, alpha 255. Actual CLI seam-blocked receipt said
the receiver was visible; the box at [2,2,0] was off-right with zero coverage,
and image checksum was `87b254b2fb9e2eec`. No camera obstruction: the
shadow-disabled scene, containing the same off-camera blocker, exactly
matches open in the sampled region. Normal-offset light leak on tilted
receiver, with ordinary horizontal overscan, away-from-seam, and spot
controls correctly occluded. Do not claim native GPU red, fixed-source
verification, or retained PNGs from this historical run.

Reproduce against an actual native CLI:
```sh
python3 docs/evidence/r28-point-shadow-seam-scenes.py /tmp/tria-shadow-seam
for case in seam_open seam_blocked seam_unshadowed away_open away_blocked floor_open floor_blocked spot_open spot_blocked; do
  tria render /tmp/tria-shadow-seam/$case.json /tmp/tria-shadow-seam/$case.png --size 101x101 --json
done
```

The tailored native regression also includes the mirrored -X cube seam,
a real light-view oracle showing the biased point leaves even the -Y
overscan, and actual full/downlevel GPU tests when an adapter is available.
No tolerance relaxation or broad cube filtering claim.
