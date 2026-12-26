# Off-center impulse reliability

`RigidBody::apply_impulse_at_point(impulse, world_point)` applies an
instantaneous world-space impulse. Its linear change is impulse times
inverse mass; its angular change is the current represented world inverse
inertia times the cross product of the relative lever and the impulse.

Ordinary finite f32 operations retain their original order. The method
stages both final velocity vectors before changing the body. A nonfinite
intermediate can be recovered with widened f64 operations on the
represented inputs. In particular, form the relative lever from the
original promoted world coordinates, then the cross product, represented
world inverse inertia response and final angular sum before narrowing. A
torque component rounded to zero by f32 but with a nonzero widened residual
also uses that angular recovery. If the ordinary linear result is finite,
it stays unchanged by angular recovery, and conversely the ordinary
angular result stays unchanged when only linear recovery is needed.

For example, with a unit-half-extent box of mass 3 and identity rotation,
the inverse inertia is 1/2 on each axis. A lever (8192, 8191, 0) and an
impulse (8193, 8192, 0) have represented z-torque 1 because
8192²−8191×8193=1. Rounding the two f32 products first loses that torque.
The widened residual recovers angular z=1/2. A finite world-point pair
separated by 2^128 can also yield a finite angular response when its
impulse is sufficiently small. A rotation-locked body with zero inverse
inertia can accept the finite linear change without multiplying zero by
an overflowing f32 torque.

The operation commits both finite represented velocity results and wakes
the body only on success. Invalid nonfinite inputs or used state, zero
inverse mass, or an unrepresentable final velocity leave the body
unchanged, including linear/angular velocities and its sleeping state.
A valid finite zero impulse still follows the existing wake policy.

This applies only to the public off-center instantaneous impulse method.
It does not change center impulses, force/torque accumulation, the body
constructors, the contact/joint solver, inertia geometry or integration.
Widened represented arithmetic is not a general exact real-number
guarantee for arbitrarily ill-conditioned inputs or arbitrary public
field edits.
