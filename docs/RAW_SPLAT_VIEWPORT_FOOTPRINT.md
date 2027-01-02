# Raw Gaussian splat viewport admission

The CPU raw renderer, GPU raw orthographic/identity fallback, and perspective
EWA projector retain the existing center guard band for centers at or within
`abs(ndc.x/y) <= 1.3`. Outside that band, the existing maximum radius first
bounds possible coverage; a finite projected footprint that intersects the
viewport may enter the existing sorted render stream. The original radius cap,
near/far and opacity checks, depth sorting, perspective grazing Jacobian clamp,
and projected-conic route remain unchanged. The CPU uses its represented pixel
centers and the GPU paths use the existing quad's normalized offset.
A touching bound is conservative and need not produce a fragment.

The targeted regression uses four centers just outside the viewport and
independently authored projected reference ellipses. CPU comparisons cover
the complete RGBA8/depth buffer at three worker settings. The EWA check uses a
dyadic perspective matrix and analytic covariance; GPU preparation compares
actual 48-byte packed rows, exactly for the isotropic fallback and with a
small coefficient tolerance for EWA. Disjoint, low-opacity, depth-rejected,
legacy guard-band, stable depth and tie-order controls stay in scope.
This is a bounded viewport-admission contract, not a claim of identical CPU
and GPU raster output, hardware performance, universal offscreen support, or
new Gaussian shader behavior.
