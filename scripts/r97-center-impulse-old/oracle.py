#!/usr/bin/env python3
"""Exact independently frozen R97 represented binary32 and Fraction oracle; emits test-only fixture."""
import struct,math,json,hashlib,sys
from fractions import Fraction as F
NAN=0x7fc00000;INF=0x7f800000;NZ=0x80000000;H=0x7f000000
W=lambda x:struct.unpack('>f',struct.pack('>I',x))[0]
def finite(x):return x&0x7f800000!=INF
def q(x):return F(W(x))
def power(e):return F(2**e)if e>=0 else F(1,2**-e)
def near(n,d):
    z,r=divmod(n,d)
    return z+int(2*r>d or(2*r==d and z%2==1))
def round32(x,zero=0):
    if x==0:return zero
    sign=NZ if x<0 else 0;x=abs(x)
    e=x.numerator.bit_length()-x.denominator.bit_length()
    if x<power(e):e-=1
    if e<-126:
        y=x/power(-149);return sign|near(y.numerator,y.denominator)
    if e>127:return sign|INF
    y=x/power(e-23);n=near(y.numerator,y.denominator)
    if n==2**24:e+=1;n//=2
    if e>127:return sign|INF
    return sign|((e+127)<<23)|(n-(1<<23))
def nan(x):return x&0x7fffffff>INF
def inf(x):return x&0x7fffffff==INF
def zero(x):return x&0x7fffffff==0
def mul(a,b):
    sign=(a^b)&NZ
    if nan(a)or nan(b)or(inf(a)and zero(b))or(inf(b)and zero(a)):return NAN
    if inf(a)or inf(b):return sign|INF
    return round32(q(a)*q(b),sign)
def add(a,b):
    if nan(a)or nan(b)or(inf(a)and inf(b)and a!=b):return NAN
    if inf(a):return a
    if inf(b):return b
    return round32(q(a)+q(b),NZ if a==b==NZ else 0)
def state(v,s=True,t=0x3f400000):return {'velocity':v,'sleeping':s,'timer':t}
def legacy(before,i,m):
    if not nan(m)and W(m)>0 and all(map(finite,i)):
        return state([add(v,mul(j,m))for v,j in zip(before['velocity'],i)],False,0)
    return before
def required(before,i,m):
    if not finite(m)or W(m)<=0 or not all(map(finite,i+before['velocity'])):return before,'deny',[]
    old=legacy(before,i,m);out=old['velocity'][:];cert=[]
    for k,(v,j)in enumerate(zip(before['velocity'],i)):
        if finite(out[k]):continue
        # Independent exact real dyadic sum, separately certified as a single f64.
        x=q(v)+q(j)*q(m);representable=F(float(x))==x;rounded=round32(x)
        cert.append({'lane':k,'exactNumerator':str(x.numerator),'exactDenominator':str(x.denominator),'roundedBinary32':rounded,'singleF64Exact':representable})
        if not representable or not finite(rounded):return before,'deny',cert
        out[k]=rounded
    return state(out,False,0),('recover'if cert else'ordinary'),cert
def mass_info(mass):
    if mass==0:return 0,0
    m=q(mass)
    inv=round32(1/m)
    moment=mul(round32(m/3),0x40000000)
    return inv,round32(1/q(moment))
cases=[]
def row(name,group,v,i,mass=0x3f000000,m=None,role='Dynamic',sleep=True,timer=0x3f400000,unrelated=False,policy=None,x=None):
    im,ii=mass_info(mass)
    if m is None:m=im
    before=state(v,sleep,timer);old=legacy(before,i,m);want,pol,cert=required(before,i,m)
    assert policy is None or pol==policy,(name,pol,policy)
    assert x is None or want['velocity'][0]==x,(name,want,x)
    assert (old!=want)==(group=='red'),(name,old,want,group)
    d=dict(name=name,group=group,role=role,constructor_mass=mass,constructor_inv_mass=im,inv_mass=m,inv_inertia=ii,unrelated_nonfinite=unrelated,impulse=i,before=before,legacy=old,required=want,policy=pol,certified=cert)
    cases.append(d)
# Four direct recoveries, with finite lost residual and signed-zero sibling controls.
for n,v,j,x in [
    ('recover_plus',0xff000000,H,H),
    ('recover_minus',H,0xff000000,0xff000000),
    ('max_plus',0xf3800000,H,0x7f7fffff),
    ('max_minus',0x73800000,0xff000000,0xff7fffff),
]:
    row(n,'red',[v,0x3f800000,NZ],[j,0x32800000,NZ],policy='recover',x=x)
# Real overflow, two exact near-midpoint tails that the narrow single-f64
# certificate properly denies, and invalid touched public state.
for n,v,j,ms in [
    ('midpoint_plus',0xf3000000,H,0x3f000000),
    ('midpoint_minus',0x73000000,0xff000000,0x3f000000),
    ('uncertified_plus',0x80000001,0x7f780000,0x3f780000),
    ('uncertified_minus',1,0xff780000,0x3f780000),
    ('product_overflow',0,H,0x3f000000),
    ('sum_overflow',H,H,0x3f800000),
]:
    row(n,'red',[v,0x3f800000,NZ],[j,0x3f000000,NZ],mass=ms,policy='deny',x=v)
row('invalid_inverse_mass','red',[0x3f000000,0x3f800000,NZ],[0x3f800000,0x3f000000,NZ],m=INF,policy='deny')
row('invalid_prior_linear','red',[INF,0x3f800000,NZ],[0x3e800000,0x3f000000,NZ],policy='deny')
# Retained finite semantics, including signed zeros, lost finite residual and zero wake.
row('ordinary','ordinary',[0x3f000000,0xbf800000,0x40000000],[0x3e800000,0x3f000000,0xbf800000],policy='ordinary')
row('signed_zero','ordinary',[NZ,0,NZ],[NZ,NZ,0],policy='ordinary')
row('rounded_lost','ordinary',[0x3f800000,0xbf800000,NZ],[0x32800000,0xb2800000,NZ],policy='ordinary')
row('subnormal','ordinary',[1,NZ|1,0],[1,NZ|1,NZ],mass=0x3f800000,policy='ordinary')
row('zero_wakes','ordinary',[0x3f800000,0xc0000000,NZ],[0,0,NZ],policy='ordinary')
row('awake_timer','ordinary',[0,0,0],[0x3e800000,0x3f000000,0x3f400000],sleep=False,timer=0x3e000000,policy='ordinary')
# Retained untouched role/input and unrelated public bits.
for role in ('Fixed','Kinematic'):
    row(role.lower(),'roles',[0x3f000000,0xbf800000,NZ],[H,0x3f800000,NZ],mass=0,role=role,policy='deny')
row('negative_mass_field','roles',[0x3f800000,0,NZ],[0x3f800000,0x3f000000,NZ],m=0xbf800000,policy='deny')
row('nan_mass_field','roles',[0x3f800000,0,NZ],[0x3f800000,0x3f000000,NZ],m=NAN,policy='deny')
row('nan_impulse','roles',[0x3f800000,0,NZ],[NAN,0x3f000000,NZ],policy='deny')
row('inf_impulse','roles',[0x3f800000,0,NZ],[INF,0x3f000000,NZ],policy='deny')
row('unrelated_invalid_public_bits','roles',[0,0,NZ],[0x3e800000,0x3f000000,NZ],unrelated=True,policy='ordinary')
row('sensor','roles',[0,0,NZ],[0x3e800000,0x3f000000,NZ],role='Sensor',policy='ordinary')
assert len(cases)==26 and [sum(c['group']==g for c in cases)for g in ('red','ordinary','roles')]==[12,6,8]
assert q(0x7f780000)*q(0x3f842108)==power(128)-power(103)
assert cases[6]['certified'][0]['roundedBinary32']==0x7f7fffff and not cases[6]['certified'][0]['singleF64Exact']
assert cases[7]['certified'][0]['roundedBinary32']==0xff7fffff and not cases[7]['certified'][0]['singleF64Exact']
def hx(x):return '0x%08x'%x
def vec(v):return '['+', '.join(map(hx,v))+']'
def boolean(x):return str(x).lower()
def rs_state(d):return 'State { velocity: '+vec(d['velocity'])+', sleeping: '+boolean(d['sleeping'])+', timer: '+hx(d['timer'])+' }'
def row_rs(c):
    return '''    Case {
        name: "%s",
        role: Role::%s,
        constructor_mass: %s,
        constructor_inv_mass: %s,
        inv_mass: %s,
        inv_inertia: %s,
        unrelated_nonfinite: %s,
        impulse: %s,
        before: %s,
        legacy: %s,
        required: %s,
    },'''%(c['name'],c['role'],hx(c['constructor_mass']),hx(c['constructor_inv_mass']),hx(c['inv_mass']),hx(c['inv_inertia']),boolean(c['unrelated_nonfinite']),vec(c['impulse']),rs_state(c['before']),rs_state(c['legacy']),rs_state(c['required']))
def expected_other(c):
    # Exact ordered raw values authored in body(); every unrelated field is included.
    return [INF if c['unrelated_nonfinite']else 0x3f800000,0xc0000000,0x40400000,0x3f000000,0xbf000000,0x3f000000,0xbf000000,0xbe000000,NAN if c['unrelated_nonfinite']else 0x3e800000,NZ,0x3f000000,0xbe800000,NZ,0xbf000000,0x3f400000,0x3e000000,c['inv_mass'],*[c['inv_inertia']]*3,0x3e000000,0x3e800000,int(c['role']=='Kinematic'),int(c['role']=='Sensor'),0x3f800000,0x3f800000,0x3f800000,0x3e800000,0x3f000000]
for c in cases:c['unrelatedWords']=expected_other(c)
oracle={'schema':'tria-r97-center-impulse-frozen-independent-dyadic-rows-v1','cases':cases,'targetOldRuntime':{'namedRed':13,'namedHealthy':3,'rawCaseRows':26,'worldRawRows':2,'totalRaw':28},'targetCorrectedRuntime':{'namedPassed':16,'rawCaseRows':26,'worldRawRows':3,'totalRaw':29},'midpointFactor':{'impulse':0x7f780000,'inv_mass':0x3f842108,'mass':0x3f780000,'exactProduct':'2^128 - 2^103'},'world':{'rejectedOldState':state([INF,0,0],False,0),'rejectedRequiredState':state([0,0,0]),'ordinaryImpulse':[0x3e800000,0x3f000000,0x3f400000],'ordinaryVelocity':[0x3f000000,0x3f800000,0x3fc00000],'ordinaryPositionAfter':[0x3f900000,0x40100000,0x40580000]}}
HEADER=r"""//! R97 center impulse transaction and certified finite recovery.
//! Frozen independent represented binary32 inputs, literal legacy order, and
//! exact dyadic policy. No general integration or other-engine parity claim.
use tria_math::{Quat, Vec3};
use tria_physics::{BodyId, ColliderShape, PhysicsWorld, RigidBody};

const NAN: u32 = 0x7fc0_0000;
const INF: u32 = 0x7f80_0000;
const NEG_ZERO: u32 = 0x8000_0000;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Role {
    Dynamic,
    Fixed,
    Kinematic,
    Sensor,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct State {
    velocity: [u32; 3],
    sleeping: bool,
    timer: u32,
}

#[derive(Clone, Copy, Debug)]
struct Case {
    name: &'static str,
    role: Role,
    constructor_mass: u32,
    constructor_inv_mass: u32,
    inv_mass: u32,
    inv_inertia: u32,
    unrelated_nonfinite: bool,
    impulse: [u32; 3],
    before: State,
    legacy: State,
    required: State,
}

const CASES: &[Case] = &[
    // BEGIN FROZEN R97 CASES
"""
BODY=r"""    // END FROZEN R97 CASES
];

fn vec(words: [u32; 3]) -> Vec3 {
    Vec3::from_array(words.map(f32::from_bits))
}

fn raw_words(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}

fn observed_word(x: f32) -> u32 {
    if x.is_nan() { NAN } else { x.to_bits() }
}

fn state(b: &RigidBody) -> State {
    State {
        velocity: b.velocity.to_array().map(observed_word),
        sleeping: b.is_sleeping,
        timer: observed_word(b.sleep_timer),
    }
}

// All public fields other than the touched velocity/sleep/timer, with literal
// raw bits even for deliberately unrelated authored nonfinite words.
fn untouched(b: &RigidBody) -> Vec<u32> {
    let ColliderShape::Box { half_extents } = b.shape else {
        panic!("unexpected changed shape");
    };
    let q = b.rotation;
    let mut out = Vec::with_capacity(29);
    out.extend(raw_words(b.position));
    out.extend([q.w, q.x, q.y, q.z].map(f32::to_bits));
    for v in [b.angular_velocity, b.force, b.torque] {
        out.extend(raw_words(v));
    }
    out.push(b.inv_mass.to_bits());
    out.extend(raw_words(b.inv_inertia_local));
    out.extend([b.linear_damping, b.angular_damping].map(f32::to_bits));
    out.extend([u32::from(b.is_kinematic), u32::from(b.is_sensor)]);
    out.extend(raw_words(half_extents));
    out.extend([b.material.restitution, b.material.friction].map(f32::to_bits));
    out
}

fn expected_untouched(c: &Case) -> Vec<u32> {
    let mut out = vec![
        if c.unrelated_nonfinite { INF } else { 0x3f80_0000 },
        0xc000_0000,
        0x4040_0000,
        0x3f00_0000,
        0xbf00_0000,
        0x3f00_0000,
        0xbf00_0000,
        0xbe00_0000,
        if c.unrelated_nonfinite { NAN } else { 0x3e80_0000 },
        NEG_ZERO,
        0x3f00_0000,
        0xbe80_0000,
        NEG_ZERO,
        0xbf00_0000,
        0x3f40_0000,
        0x3e00_0000,
        c.inv_mass,
    ];
    out.extend([c.inv_inertia; 3]);
    out.extend([
        0x3e00_0000,
        0x3e80_0000,
        u32::from(c.role == Role::Kinematic),
        u32::from(c.role == Role::Sensor),
        0x3f80_0000,
        0x3f80_0000,
        0x3f80_0000,
        0x3e80_0000,
        0x3f00_0000,
    ]);
    out
}

fn body(c: &Case) -> RigidBody {
    let mut b = RigidBody::try_dynamic(
        Vec3::new(1.0, -2.0, 3.0),
        ColliderShape::Box { half_extents: Vec3::ONE },
        f32::from_bits(c.constructor_mass),
    )
    .unwrap();
    assert_eq!(b.inv_mass.to_bits(), c.constructor_inv_mass);
    assert_eq!(raw_words(b.inv_inertia_local), [c.inv_inertia; 3]);
    b.inv_mass = f32::from_bits(c.inv_mass);
    b.rotation = Quat::new(0.5, -0.5, 0.5, -0.5);
    b.velocity = vec(c.before.velocity);
    b.angular_velocity = Vec3::new(-0.125, 0.25, -0.0);
    b.force = Vec3::new(0.5, -0.25, -0.0);
    b.torque = Vec3::new(-0.5, 0.75, 0.125);
    b.linear_damping = 0.125;
    b.angular_damping = 0.25;
    b.material.restitution = 0.25;
    b.material.friction = 0.5;
    b.is_sleeping = c.before.sleeping;
    b.sleep_timer = f32::from_bits(c.before.timer);
    b.is_kinematic = c.role == Role::Kinematic;
    b.is_sensor = c.role == Role::Sensor;
    if c.unrelated_nonfinite {
        b.position.x = f32::INFINITY;
        b.angular_velocity.y = f32::from_bits(NAN);
    }
    b
}

// Exact old public operation order, independent of the implementation under
// test. The separate dyadic oracle verifies all frozen expected words.
fn legacy(mut b: RigidBody, impulse: Vec3) -> RigidBody {
    if b.inv_mass > 0.0 && impulse.is_finite() {
        b.velocity += impulse * b.inv_mass;
        b.is_sleeping = false;
        b.sleep_timer = 0.0;
    }
    b
}

fn check(c: &Case) {
    let before = body(c);
    let other_before = untouched(&before);
    assert_eq!(other_before, expected_untouched(c), "authored unrelated {}", c.name);
    assert_eq!(state(&before), c.before, "authored touched {}", c.name);
    assert_eq!(raw_words(before.velocity), c.before.velocity);
    let old = legacy(before, vec(c.impulse));
    assert_eq!(state(&old), c.legacy, "frozen legacy {}", c.name);
    assert_eq!(untouched(&old), other_before);
    let mut after = before;
    after.apply_impulse(vec(c.impulse));
    let actual = state(&after);
    let other_after = untouched(&after);
    assert_eq!(other_after, other_before, "unrelated changed {}", c.name);
    println!(
        "R97_IMPULSE_ROW case={} role={:?} constructor_mass={} constructor_inv_mass={} inv_mass={} impulse={:?} before={:?} legacy={:?} actual={:?} required={:?} other_before={:?} other_after={:?}",
        c.name,
        c.role,
        c.constructor_mass,
        c.constructor_inv_mass,
        c.inv_mass,
        c.impulse,
        c.before,
        c.legacy,
        actual,
        c.required,
        other_before,
        other_after,
    );
    assert_eq!(actual, c.required, "R97_IMPULSE_REQUIRED {}", c.name);
    // No normalization of zero signs or accepted finite siblings; rejected
    // authored bits remain literal, not merely equivalent float values.
    assert_eq!(raw_words(after.velocity), c.required.velocity);
    assert_eq!(after.sleep_timer.to_bits(), c.required.timer);
}

fn case(name: &str) -> &Case {
    CASES.iter().find(|c| c.name == name).unwrap()
}

fn world_body() -> RigidBody {
    let mut b = RigidBody::try_dynamic(
        Vec3::new(1.0, 2.0, 3.0),
        ColliderShape::Box { half_extents: Vec3::ONE },
        0.5,
    )
    .unwrap();
    b.linear_damping = 0.0;
    b.angular_damping = 0.0;
    b.is_sleeping = true;
    b.sleep_timer = 0.75;
    b
}

fn isolated_world(b: RigidBody) -> PhysicsWorld {
    let mut world = PhysicsWorld::new(Vec3::ZERO);
    world.sleep_enabled = false;
    assert_eq!(world.add_body(b), BodyId(0));
    world
}

fn no_contacts(w: &PhysicsWorld) {
    assert_eq!(w.bodies().len(), 1);
    assert!(w.last_contacts().is_empty() && w.trigger_overlaps().is_empty());
}

#[test]
fn r97_impulse_rejected_world() {
    let original = world_body();
    let impulse = vec([0x7f00_0000, 0, 0]);
    let old = legacy(original, impulse);
    let old_expected = State { velocity: [INF, 0, 0], sleeping: false, timer: 0 };
    let required = State { velocity: [0; 3], sleeping: true, timer: 0x3f40_0000 };
    assert_eq!(state(&original), required);
    assert_eq!(state(&old), old_expected);
    assert_eq!(untouched(&old), untouched(&original));
    let mut world = isolated_world(original);
    world.body_mut(BodyId(0)).unwrap().apply_impulse(impulse);
    let actual = *world.body(BodyId(0)).unwrap();
    println!(
        "R97_IMPULSE_WORLD_BEFORE case=rejected_step impulse={:?} before={:?} legacy={:?} actual={:?} required={:?} other_before={:?} other_after={:?}",
        raw_words(impulse),
        state(&original),
        state(&old),
        state(&actual),
        required,
        untouched(&original),
        untouched(&actual),
    );
    assert_eq!(untouched(&actual), untouched(&original));
    assert_eq!(state(&actual), required, "R97_IMPULSE_REQUIRED rejected_world");
    // Old failure stops before stepping a nonfinite legacy result. The
    // corrected path must retain the exact sleeper and no contacts.
    let mut control = isolated_world(original);
    world.step(0.25);
    control.step(0.25);
    no_contacts(&world);
    no_contacts(&control);
    let after = world.body(BodyId(0)).unwrap();
    let expected = control.body(BodyId(0)).unwrap();
    assert_eq!(state(after), required);
    assert_eq!(raw_words(after.velocity), [0; 3]);
    assert_eq!(state(after), state(expected));
    assert_eq!(untouched(after), untouched(expected));
    assert_eq!(untouched(after), untouched(&original));
    println!(
        "R97_IMPULSE_WORLD_AFTER case=rejected_step state={:?} other={:?} contacts=0 triggers=0 control_exact=true",
        state(after),
        untouched(after),
    );
}

#[test]
fn r97_impulse_retained_ordinary() {
    for name in [
        "ordinary",
        "signed_zero",
        "rounded_lost",
        "subnormal",
        "zero_wakes",
        "awake_timer",
    ] {
        check(case(name));
    }
}

#[test]
fn r97_impulse_retained_roles() {
    for name in [
        "fixed",
        "kinematic",
        "negative_mass_field",
        "nan_mass_field",
        "nan_impulse",
        "inf_impulse",
        "unrelated_invalid_public_bits",
        "sensor",
    ] {
        check(case(name));
    }
}

#[test]
fn r97_impulse_retained_world_ordinary() {
    let original = world_body();
    let impulse = Vec3::new(0.25, 0.5, 0.75);
    let expected_velocity = [0x3f00_0000, 0x3f80_0000, 0x3fc0_0000];
    let expected_position = [0x3f90_0000, 0x4010_0000, 0x4058_0000];
    let required = State { velocity: expected_velocity, sleeping: false, timer: 0 };
    let old = legacy(original, impulse);
    assert_eq!(state(&old), required);
    let mut point = original;
    point.apply_impulse_at_point(impulse, original.position);
    assert_eq!(state(&point), required);
    assert_eq!(raw_words(point.velocity), expected_velocity);
    assert_eq!(untouched(&point), untouched(&original));

    let mut world = isolated_world(original);
    world.body_mut(BodyId(0)).unwrap().apply_impulse(impulse);
    let actual = world.body(BodyId(0)).unwrap();
    assert_eq!(state(actual), required);
    assert_eq!(raw_words(actual.velocity), expected_velocity);
    assert_eq!(untouched(actual), untouched(&original));

    let mut manual = original;
    manual.velocity = vec(expected_velocity);
    manual.is_sleeping = false;
    manual.sleep_timer = 0.0;
    let mut control = isolated_world(manual);
    world.step(0.25);
    control.step(0.25);
    no_contacts(&world);
    no_contacts(&control);
    let after = world.body(BodyId(0)).unwrap();
    let expected = control.body(BodyId(0)).unwrap();
    assert_eq!(state(after), required);
    assert_eq!(raw_words(after.position), expected_position);
    assert_eq!(state(after), state(expected));
    assert_eq!(untouched(after), untouched(expected));
    assert_eq!(raw_words(after.angular_velocity), [0; 3]);
    println!(
        "R97_IMPULSE_WORLD_ORDINARY case=ordinary_step impulse={:?} velocity={:?} position={:?} point={:?} state={:?} other={:?} contacts=0 triggers=0 control_exact=true",
        raw_words(impulse),
        raw_words(after.velocity),
        raw_words(after.position),
        state(&point),
        state(after),
        untouched(after),
    );
}
"""
tests="\n".join('\n#[test]\nfn r97_impulse_'+c['name']+'() {\n    check(case("'+c['name']+'"));\n}\n'for c in cases if c['group']=='red')
source=HEADER+"\n".join(map(row_rs,cases))+"\n"+BODY+tests
assert source.count("#[test]")==16
print(json.dumps({'source':source,'oracle':oracle},sort_keys=True,separators=(',',':')))
