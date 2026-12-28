// Apart, so that the other scenes do not load the code for splats.
import { GSplatComponentSystem, GSplatHandler } from 'playcanvas';
import { version, start as open } from './playcanvas.mjs';
export { version };
export const start = options => open(options, { systems: [GSplatComponentSystem], handlers: [GSplatHandler] });
