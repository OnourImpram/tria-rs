# BlendTree1D finite distinct threshold intervals

Distinct finite authored thresholds must reach their authored key and
interpolate across their actual interval. If their represented binary32 span
is smaller than the previous minimum denominator, or subtraction overflows,
the ratio uses widened represented endpoints and is clamped before converting
to binary32. Ordinary intervals retain existing binary32 arithmetic; endpoint
holds, duplicates, invalid and nonfinite cases retain their prior contract.

The regression checks a close distinct midpoint and exact authored key, a wide
finite interval at three interior positions, and actual clip pose weights,
including ordinary, sorted, endpoint, duplicate, single, empty and invalid-clip
controls. It makes no performance or animation system-wide precision claim.
