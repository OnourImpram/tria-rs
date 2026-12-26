# Authored uniform clip retiming

The native `tria_animation::Clip::retimed(time_scale)` method creates a new
clip on the same original targets. Use it to bake a different duration into
an independent authored clip, rather than multiplying the playback clock
every time the clip is sampled.

```rust
// The existing clip is retained; slow_copy has twice the authored duration.
let slow_copy = clip.retimed(2.0)?;
let fast_copy = clip.retimed(0.5)?;
```

The factor multiplies seconds, not animation speed. All key times and the
explicit clip duration are multiplied by the same positive finite factor,
including an extended hold beyond the last key. The clip name, track order,
target IDs, interpolation and raw value-key components are preserved. A
factor of one returns a bit-exact independent copy.

Cubic Hermite tangents represent derivatives per second. Their incoming and
outgoing components are divided by the time scale, including endpoint
derivatives not consumed by the current clip interval. Multiplying both
time interval and derivative by inverse factors preserves the continuous
Hermite shape mathematically; changing timestamps alone does not. Quaternion
key values remain the original stored components, rather than normalizing
them a second time. The existing sample method still normalizes cubic
quaternion results.

Conversions are performed in widened arithmetic and stored as the existing
`f32` representation. Nonfinite or nonpositive time factors, unrepresentable
overflow, nonzero times or derivatives that underflow to zero, and collapsed
strictly increasing key times are rejected. Errors are reported through
existing `AnimationError` time/key-time/key-value categories. Represented
rounding can change the curve; closely spaced key times may incur a large
relative interval error even without collapsing. Exact preservation or a
universal error bound is not asserted for arbitrary represented timelines.
There is no partial mutation of the original clip.

This is native authored uniform retiming for translation, rotation and
scale tracks. It is not nonuniform time warping, interpolation conversion,
resampling, automatic retargeting, a scene update, external morph/skin
retiming, or a Web SDK change. The caller owns any separately synchronized
channels.

## Reproduction

```sh
cargo test --locked -p tria-animation --test r66_clip_retime_legacy -- --nocapture --test-threads=1
cargo test --locked -p tria-animation --test r66_clip_retime_desired -- --nocapture --test-threads=1
cargo test --locked --release -p tria-animation --test r66_clip_retime_legacy -- --nocapture --test-threads=1
cargo test --locked --release -p tria-animation --test r66_clip_retime_desired -- --nocapture --test-threads=1
```

The separate legacy fixture verifies the old direct and manually retimed
public paths against independent step, linear and Hermite samples and
rotation bases. The new fixture checks the same analytic shapes, raw key
and scaled derivative components, playback holds and wraps, local scene
application, immutable source and invalid-domain rejection. The old
missing-method baseline is a separate additive API gap, not an assertion
that the previous sampling contract was broken.
