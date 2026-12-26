# Raw world-radius picking

`Frame::pick_raw_ray(ray, RawRayPickSettings::new(radius, near, far).unwrap())`
is an additive native one-off geometric query for unstyled indexed LineList
and PointList draws retained in a validated frame. Radius, near and far are
finite world-unit values, with a nonnegative radius and a closed forward
interval. Zero radius and near equal to far are valid.

The method computes a closest pair per source primitive and accepts it if
its separation is at most the radius. It returns original draw and node,
segment ordinal and endpoint indices or point occurrence and vertex index,
source position after the represented CPU morph/skin and affine model
transform, original UV (linearly interpolated on a line), segment fraction,
ray distance and separation. Equal minimum separations within one line
prefer the earlier ray distance, then lower source fraction; across source
primitives, the smallest ray distance wins, then retained draw/index order.
It is not a swept capsule entry query.

```rust
use tria::prelude::*;

let ray = Ray::new(Vec3::ZERO, Vec3::Z).unwrap();
let settings = RawRayPickSettings::new(0.125, 0.0, 10.0).unwrap();
let frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
assert!(frame.pick_raw_ray(ray, settings).unwrap().is_none());
```

Only active layers and draws retained by frame extraction participate;
extract without camera culling if retained off-camera geometry is required.
Alpha, occlusion, camera clipping and custom shader displacement are not
tested. Styled lines/sprites, triangles, shadow-only geometry, particles
and splats are excluded. Existing triangle and pixel picking APIs are
unchanged. The query uses a direct indexed scan and pose evaluation,
not an accelerated/prepared query. No performance or GPU parity is implied.

Both `@tria-rs/web` and `@tria-rs/web/gpu` expose the same native query
through `engine.pickRawRay(ray, { radius, near, far })`. The ray takes an
explicit finite world origin and nonzero direction (or `engine.camera.ray`
from the active perspective or orthographic camera). The bridge extracts
retained draws without camera culling and does not draw or advance frame
history. It returns `null` or an owned `RawRayPickResult` with the original
point occurrence or ordered line endpoints, ray distance, separation,
posed source position and UV. All bounds must be finite Float32-representable
values. No new prepared acceleration, screen coverage, or GPU visibility
behavior is implied.

The numerical calculation widens represented world positions and the
original represented ray in f64. Closed segment endpoints are evaluated
and returned directly, without reconstructing a small endpoint from a
large delta. It uses cross products for perpendicular
distance rather than reconstructing a normalized-ray residual. An exactly
certified interior crossing can recover a zero residual for a rational
segment fraction that is not representable in binary. The certificate
requires exact intermediate differences/products and proves the cross
component ratios; uncertain operations fall back to ordinary finite
arithmetic. This does not inflate the radius or promise correctly rounded
intersections for every extreme coordinate/cancellation configuration.
