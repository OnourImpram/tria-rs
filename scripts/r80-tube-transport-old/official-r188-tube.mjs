import assert from "node:assert/strict";
import {readFileSync, writeFileSync} from "node:fs";
import {pathToFileURL} from "node:url";

const [modulePath, oraclePath, outPath] = process.argv.slice(2);
const {REVISION, Curve, Vector3, TubeGeometry} = await import(pathToFileURL(modulePath));
assert.equal(REVISION, "188");
const oracle = JSON.parse(readFileSync(oraclePath));
const bytes = new ArrayBuffer(4);
const view = new DataView(bytes);
function fromWord(w) {
    view.setUint32(0, Number.parseInt(w, 16));
    return view.getFloat32(0);
}
function word(x) {
    view.setFloat32(0, x);
    return view.getUint32(0).toString(16).padStart(8, "0");
}
function vec(words) {return words.map(fromWord);}
const actual = {};
for (const name of oracle.official) {
    const data = oracle.cases[name];
    class SampledCircle extends Curve {
        getPointAt(u, target = new Vector3()) {
            const index = u * 2;
            assert(Number.isInteger(index));
            return target.fromArray(vec(data.samples[index].p));
        }
        getTangentAt(u, target = new Vector3()) {
            const index = u * 2;
            assert(Number.isInteger(index));
            return target.fromArray(vec(data.samples[index].t)).normalize();
        }
    }
    const path = new SampledCircle();
    const geometry = new TubeGeometry(path, 2, 0.25, 4, false);
    const position = geometry.getAttribute("position");
    const normal = geometry.getAttribute("normal");
    const uv = geometry.getAttribute("uv");
    assert.equal(position.count, 15);
    assert.equal(normal.count, 15);
    assert.equal(uv.count, 15);
    assert.equal(geometry.index.count, 48);
    let maxOrth = 0, maxUnit = 0, maxRadius = 0, minAlignedAxisDot = 1;
    for (let i = 0; i < 3; i++) {
        const t = path.getTangentAt(i/2);
        const center = path.getPointAt(i/2);
        const expected = new Vector3(-t.z, 0, t.x);
        for (let j = 0; j < 5; j++) {
            const n = new Vector3().fromBufferAttribute(normal, i*5+j);
            const radial = new Vector3().fromBufferAttribute(position, i*5+j).sub(center);
            maxOrth = Math.max(maxOrth, Math.abs(n.dot(t)), Math.abs(radial.dot(t)/0.25));
            maxUnit = Math.max(maxUnit, Math.abs(n.length()-1));
            maxRadius = Math.max(maxRadius, Math.abs(radial.length()-0.25));
        }
        // The official initial normal/UV convention differs. Official j=3
        // has the same starting axis as Tria j=0 for these planar circles.
        minAlignedAxisDot = Math.min(minAlignedAxisDot,
            new Vector3().fromBufferAttribute(normal, i*5+3).dot(expected));
    }
    assert(maxOrth <= oracle.tolerance);
    assert(maxUnit <= oracle.tolerance);
    assert(maxRadius <= oracle.tolerance * 0.25);
    // Exact antipodal pairs have no unique minimal-turn axis; geometry only.
    if (name !== "anti") assert(minAlignedAxisDot >= 1-oracle.tolerance);
    actual[name] = {
        phaseComparable: name !== "anti", maxOrth, maxUnit, maxRadius, minAlignedAxisDot,
        positions: Array.from(position.array, word),
        normals: Array.from(normal.array, word),
        uvs: Array.from(uv.array, word),
        indices: Array.from(geometry.index.array),
    };
    console.log("R80_OFFICIAL_TUBE case="+name+" revision="+REVISION+" vertices=15 indices=48 geometry=exact_bound phase="+(name==="anti"?"ambiguous":"aligned_bound"));
}
writeFileSync(outPath,JSON.stringify({classification:"actual_official_r188_sampled_curve",revision:REVISION,cases:actual},null,2)+"\n");
