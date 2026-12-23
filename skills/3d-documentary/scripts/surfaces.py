"""Materials. mat('wall', 'plaster', '#7d8a86', wear=.6) and it looks like something that has been used.

Colours are what the eye would call the colour, as '#rrggbb' or (r, g, b) from 0 to 1.
Every kit shape carries a UV map measured in metres, so bricks are brick-sized everywhere."""
import bpy, os, math

NAMES = dict(white='#f2f0ea', black='#0c0c0d', grey='#7a7a78', gray='#7a7a78', red='#9a2320', green='#3f5f45', blue='#2d4a6b', yellow='#d9a92f', orange='#c8682a', brown='#5a3d28', cream='#d8d0ba', navy='#1c2536')
def rgb(c):
    if isinstance(c, str):
        c = NAMES.get(c.lower(), c).lstrip('#'); c = ''.join(q * 2 for q in c) if len(c) == 3 else c
        try: c = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        except ValueError: raise ValueError('"%s" is not a colour. Write it like "#8a1f1f"' % c)
    return tuple(((x + .055) / 1.055) ** 2.4 if x > .04045 else x / 12.92 for x in c[:3]) + (1.,)
def dim(c, k): return tuple(max(0, min(1, x * k)) for x in c[:3]) + (1.,)

class Nodes:
    """n('TexNoise', Scale=4, Vector=co) adds a node, wires or sets its inputs, returns its first output."""
    def __init__(s, tree): s.t = tree
    def node(s, typ, **kw):
        n = s.t.nodes.new(('' if typ.startswith(('Shader', 'Compositor', 'Node')) else 'ShaderNode') + typ)
        for k, v in kw.items():
            if k[0].islower(): setattr(n, k, v)
        for k, v in kw.items():
            if k[0].islower(): continue
            name = k.replace('_', ' '); so = n.inputs[int(k[1:])] if k[0] == 'I' and k[1:].isdigit() else n.inputs[name]
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, so)
            else: so.default_value = v
        return n
    def __call__(s, typ, out=0, **kw): return s.node(typ, **kw).outputs[out]
    def mix(s, f, a, b, mode='MIX'):
        n = s.t.nodes.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = mode; n.clamp_factor = True
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, n.inputs[i])
            else: n.inputs[i].default_value = v
        return n.outputs[2]
    def math(s, op, a, b=0., c=None, clamp=False):
        n = s.t.nodes.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b) if c is None else (a, b, c)):
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, n.inputs[i])
            else: n.inputs[i].default_value = v
        return n.outputs[0]
    def ramp(s, x, lo, hi, a=0., b=1.):
        return s('MapRange', Value=x, From_Min=lo, From_Max=hi, To_Min=a, To_Max=b, interpolation_type='SMOOTHSTEP')
    def noise(s, co, scale, detail=3., rough=.55, **k): return s('TexNoise', Vector=co, Scale=scale, Detail=detail, Roughness=rough, **k)
    def stretch(s, co, sc, rot=(0, 0, 0)): return s('Mapping', Vector=co, Scale=sc, Rotation=rot)

# kind: colour, roughness, metal, bump strength, bump size (per metre), mottling, extras
KINDS = dict(
    plaster=('#9a978c', .88, 0, .30, 26, .20, {}), concrete=('#83827d', .86, 0, .24, 34, .26, {}), brick=('#7a4334', .90, 0, .9, 40, .28, dict(pattern='brick')),
    paint=('#4d5d5a', .46, 0, .14, 60, .12, {}), steel=('#8d9092', .34, 1, .07, 90, .12, dict(brush=1)), iron=('#3c3b3a', .56, 1, .30, 46, .20, {}), rust=('#6b3a22', .92, .1, .60, 38, .45, {}),
    brass=('#b08a45', .30, 1, .05, 70, .16, {}), gold=('#d9a63f', .22, 1, .05, 40, .06, {}), copper=('#a8603f', .34, 1, .06, 60, .18, {}), chrome=('#d8dadb', .08, 1, .0, 60, .0, {}),
    wood=('#6b4a30', .52, 0, .22, 30, .22, dict(pattern='grain')), planks=('#5b4330', .60, 0, .40, 30, .26, dict(pattern='planks')), varnish=('#4a2a18', .26, 0, .08, 30, .20, dict(pattern='grain', coat=.6)),
    parquet=('#6d4a2e', .34, 0, .14, 30, .24, dict(pattern='planks', board=(.075, .45), coat=.35)),
    leather=('#2c1c14', .48, 0, .40, 150, .12, {}), cloth=('#4a4f57', .92, 0, .28, 520, .10, dict(weave=1, sheen=.25)), wool=('#2f3338', .96, 0, .28, 620, .14, dict(sheen=.35)), cotton=('#d6d1c4', .90, 0, .22, 320, .05, dict(weave=1, sheen=.12)),
    carpet=('#5a2f2c', 1., 0, .8, 240, .16, dict(sheen=.4)), paper=('#e0d8c3', .82, 0, .06, 70, .07, {}), card=('#b59a6e', .86, 0, .12, 80, .10, {}), plastic=('#2b2d2f', .40, 0, .04, 120, .04, {}), rubber=('#141414', .78, 0, .14, 90, .10, {}),
    asphalt=('#2e2e2f', .90, 0, .55, 110, .22, {}), earth=('#4a3a29', .98, 0, 1., 14, .40, {}), sand=('#b79a6c', .95, 0, .7, 22, .16, {}), snow=('#e6ecf2', .72, 0, .45, 9, .05, dict(sss=.15)), rock=('#5f5b55', .92, 0, 1.2, 5, .35, {}), grass=('#3d4a22', .95, 0, 1., 40, .40, {}),
    tile=('#cfd2cc', .18, 0, .5, 30, .06, dict(pattern='tile')), marble=('#d6d2c8', .16, 0, .02, 10, .05, dict(pattern='veins')), linoleum=('#6d6f63', .34, 0, .05, 20, .10, dict(pattern='tile', tile=.305, gap=.0015)),
    porcelain=('#e2dfd6', .44, 0, .03, 60, .02, dict(sss=.08)), skin=('#e2dfd6', .46, 0, .03, 60, .02, dict(sss=.10)), corrugated=('#7b8285', .48, .6, .12, 40, .22, dict(pattern='corrugated')))

def mat(name, kind='plaster', color=None, wear=.35, dirt=.35, rough=None, scale=1., **kw):
    """wear roughens and scuffs, dirt darkens the low and hidden parts. 0 to 1. scale enlarges the detail."""
    if kind == 'glass': return glass(name, color, **kw)
    if kind == 'water': return water(name, color, **kw)
    if kind == 'glow': return glow(name, color or '#ffd9a0', **kw)
    if kind not in KINDS: raise ValueError("There is no surface called '%s'. There are: %s, glass, water, glow" % (kind, ', '.join(KINDS)))
    base, ro, metal, bump, size, mott, ex = KINDS[kind]; ex = dict(ex, **kw); c = rgb(color or base); ro = ro if rough is None else rough
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t)
    ob = n('TexCoord', 3); uv = n('UVMap', uv_map='metres') if ex.get('pattern') else None
    s = 1. / scale; rnd = n('ObjectInfo', 5)
    co = n('VectorMath', operation='ADD', I0=ob, I1=n('CombineXYZ', X=n.math('MULTIPLY', rnd, 37.), Y=n.math('MULTIPLY', rnd, 91.), Z=n.math('MULTIPLY', rnd, 53.)))
    big = n.noise(co, 1.1 * s, 4); mid = n.noise(co, 7 * s, 5, .62); col = n.mix(n.ramp(big, .30, .72), dim(c, 1 - mott), dim(c, 1 + mott * .8)); col = n.mix(n.math('MULTIPLY', n.ramp(mid, .42, .75), .55 * mott + .08), col, dim(c, .55))
    h = n.noise(co, size * s, 6, .62); rf = n('MapRange', Value=mid, From_Min=.3, From_Max=.7, To_Min=max(.03, ro - .13 * (1 + wear)), To_Max=min(1, ro + .13)); height = h; bs = bump
    p = ex.get('pattern')
    if p == 'brick':
        b = n.node('TexBrick', Vector=uv, Color1=dim(c, 1.15), Color2=dim(c, .70), Mortar=rgb(ex.get('mortar', '#8a857a')), Scale=1., Mortar_Size=.009, Mortar_Smooth=.25, Bias=-.1, Brick_Width=.225, Row_Height=.075)
        col = n.mix(.62, col, b.outputs[0]); height = n.math('ADD', n.math('MULTIPLY', n.math('SUBTRACT', 1., b.outputs[1]), 1.2), n.math('MULTIPLY', h, .5))
    elif p in ('planks', 'tile'):
        w, l = ex.get('board', (.14, 2.4)) if p == 'planks' else (ex.get('tile', .15),) * 2
        b = n.node('TexBrick', Vector=uv, Color1=(1, 1, 1, 1), Color2=(0, 0, 0, 1), Mortar=(.5, .5, .5, 1), Scale=1., Mortar_Size=ex.get('gap', .0035 if p == 'planks' else .0025), Mortar_Smooth=.3, Brick_Width=l, Row_Height=w)
        if p == 'tile': b.offset = 0.
        else: b.offset = .37; b.offset_frequency = 2
        col = n.mix(n.math('MULTIPLY', b.outputs[0], .34 if p == 'planks' else .10), col, dim(c, .5)); gap = b.outputs[1]
        if p == 'planks': g = n.noise(n.stretch(uv, (1.4, 26, 1)), 3.2, 6, .65); col = n.mix(n.ramp(g, .40, .72, 0, .55), col, dim(c, .42)); height = n.math('ADD', n.math('MULTIPLY', g, .35), n.math('MULTIPLY', n.math('SUBTRACT', 1., gap), 1.4))
        else: height = n.math('ADD', n.math('MULTIPLY', n.math('SUBTRACT', 1., gap), 1.), n.math('MULTIPLY', big, .25))
        col = n.mix(gap, col, dim(c, .12) if p == 'planks' else rgb(ex.get('mortar', '#6d6a62')))
    elif p == 'grain':
        g = n.noise(n.stretch(uv, (1.6, 22, 1)), 3.4, 7, .66, Distortion=.35); col = n.mix(n.ramp(g, .36, .74, 0, .72), col, dim(c, .38)); height = g
    elif p == 'veins':
        d = n.noise(co, 1.7 * s, 8, .7, Distortion=1.6); col = n.mix(n.ramp(n.math('ABSOLUTE', n.math('SUBTRACT', d, .5)), .0, .045, .62, 0), col, dim(c, .28))
    elif p == 'corrugated':
        x = n('SeparateXYZ', 0, Vector=uv); height = n.math('ADD', n.math('MULTIPLY', n.math('SINE', n.math('MULTIPLY', x, 82.)), 2.2), n.math('MULTIPLY', h, .4)); bs = .55
    if ex.get('brush'): height = n.math('ADD', n.math('MULTIPLY', n.noise(n.stretch(co, (2, 2, 60)), 9, 3), .7), n.math('MULTIPLY', h, .3))
    if ex.get('weave'):      # the threads fade out where they get finer than the picture can show, or they ripple
        w = n.node('TexWave', Vector=co, Scale=210 * s, Distortion=1.2, Detail=2.); near = n('MapRange', Value=n('CameraData', 2), From_Min=.40 * scale, From_Max=1. * scale, To_Min=.5, To_Max=0.); height = n.math('ADD', n.math('MULTIPLY', w.outputs[1], near), n.math('MULTIPLY', h, .5))
    if wear > .02:   # scuffs and paint gone from high spots
        k = n.math('MULTIPLY', n.ramp(n.noise(co, 3.1 * s, 9, .72), .60 - .10 * wear, .66), .55 * wear); under = {'paint': dim(rgb('#8a8a86'), .9), 'plaster': dim(c, 1.35), 'brick': dim(c, 1.3), 'steel': dim(c, .5), 'iron': rgb('#6b4028'), 'corrugated': rgb('#6b4028')}.get(kind, dim(c, 1.3 if sum(c[:3]) < 1 else .75))
        col = n.mix(k, col, under); rf = n.math('ADD', rf, n.math('MULTIPLY', k, .25), clamp=True)
    if dirt > .02:   # grime gathers in patches and runs down
        st = n.noise(n.stretch(co, (5, 5, .5)), 1.6 * s, 6, .7); k = n.math('MULTIPLY', n.math('MULTIPLY', n.ramp(st, .44, .74), n.ramp(big, .25, .7)), .75 * dirt); col = n.mix(k, col, dim(rgb('#1c1711'), 1.)); rf = n.math('ADD', rf, n.math('MULTIPLY', k, .3), clamp=True)
    bn = n('Bump', Strength=min(1, bs * .75), Distance=.012 * scale if kind not in ('brick', 'planks', 'corrugated', 'rock', 'earth', 'tile') else (.05 if kind in ('rock', 'earth') else .02), Height=height)
    b = n.node('BsdfPrincipled', Base_Color=col, Roughness=rf, Metallic=metal, Normal=bn, Specular_IOR_Level=.5 if not ex.get('sheen') else .25)
    if ex.get('coat'): b.inputs['Coat Weight'].default_value = ex['coat']; b.inputs['Coat Roughness'].default_value = .12
    if ex.get('sheen'): b.inputs['Sheen Weight'].default_value = ex['sheen']; b.inputs['Sheen Roughness'].default_value = .5
    if ex.get('sss'): b.inputs['Subsurface Weight'].default_value = ex['sss']; b.inputs['Subsurface Scale'].default_value = .02; b.inputs['Subsurface Radius'].default_value = (1, .7, .5)
    if ex.get('glow'): b.inputs['Emission Color'].default_value = c; b.inputs['Emission Strength'].default_value = ex['glow']
    n.node('OutputMaterial', Surface=b.outputs[0]); m.diffuse_color = c; return m

def glow(name, color='#ffd9a0', power=8., **k):
    """A surface that gives light: bulbs, tubes, screens, windows at night."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t); n.node('OutputMaterial', Surface=n('Emission', Color=rgb(color), Strength=power)); m.diffuse_color = rgb(color); return m
def glass(name, color=None, rough=.02, dusty=.15, mirror=.35, **k):
    """Window glass that costs little to render: a reflection over a clear pane. mirror=1 reflects as much as real glass, which can cover what is behind it."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t); c = rgb(color or '#f2f6f5'); co = n('TexCoord', 3)
    fr = n.math('MINIMUM', n.math('MULTIPLY', n('Fresnel', IOR=1.45), mirror), .12 + .88 * max(0., mirror - .35) / .65); a = n('MixShader', I0=fr, I1=n('BsdfTransparent', Color=c), I2=n('BsdfGlossy', Color=(1, 1, 1, 1), Roughness=rough))
    if dusty: a = n('MixShader', I0=n.ramp(n.noise(co, 3, 7, .7), .45, .8, .0, dusty), I1=a, I2=n('BsdfDiffuse', Color=rgb('#b9b6aa')))
    n.node('OutputMaterial', Surface=a); m.diffuse_color = (*c[:3], .3); m['pane'] = 1; return m
def water(name, color=None, waves=1., scale=1., **k):
    """Open water, dark and moving. The waves drift on their own through the film."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t); co = n('TexCoord', 3); w = n.node('Value'); d = w.outputs[0].driver_add('default_value').driver; d.expression = 'frame/24'
    mv = n('CombineXYZ', X=n.math('MULTIPLY', w.outputs[0], .35), Y=n.math('MULTIPLY', w.outputs[0], .22), Z=n.math('MULTIPLY', w.outputs[0], .30)); c2 = n('VectorMath', operation='ADD', I0=co, I1=mv)
    h = n.math('ADD', n.math('MULTIPLY', n.noise(n.stretch(c2, (1, .55, 1)), .42 / scale, 5, .55), 1.), n.math('MULTIPLY', n.noise(c2, 2.4 / scale, 6, .6), .28))
    b = n('BsdfPrincipled', Base_Color=rgb(color or '#08161a'), Roughness=.09, IOR=1.33, Specular_IOR_Level=.6, Normal=n('Bump', Strength=.8, Distance=.55 * waves, Height=h)); n.node('OutputMaterial', Surface=b); m.diffuse_color = rgb(color or '#08161a'); return m
def hair(name, color='#2a1c14', rough=.32, **k):
    """Strands of hair, for fur()."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t); b = n.node('BsdfHairPrincipled'); b.parametrization = 'COLOR'; r = n.node('HairInfo').outputs['Random']; c = rgb(color); t.links.new(n.mix(r, dim(c, .55), dim(c, 1.5)), b.inputs['Color'])
    for a, v in (('Roughness', rough), ('Radial Roughness', .45), ('Coat', .15)):
        if a in b.inputs: b.inputs[a].default_value = v
    n.node('OutputMaterial', Surface=b.outputs[0]); m.diffuse_color = c; return m
def combed(name, color='#2a1c14', **k):
    """Hair as one combed surface: fine grooves along the way it lies. Needs the 'comb' attribute that Person's hair has. For real strands use fur()."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t); co = n('Attribute', 1, attribute_name='comb'); c = rgb(color)
    a, b, d = (n.noise(n.stretch(co, (q, q, w)), 1., 2., .5) for q, w in ((14, .8), (44, 1.6), (105, 2.6))); h = n.math('ADD', n.math('MULTIPLY', a, .50), n.math('ADD', n.math('MULTIPLY', b, .32), n.math('MULTIPLY', d, .18)))
    n.node('OutputMaterial', Surface=n('BsdfPrincipled', Base_Color=n.mix(n.ramp(h, .36, .64), dim(c, .40), dim(c, 1.75)), Roughness=n.ramp(b, .3, .7, .36, .60), Specular_IOR_Level=.45, Normal=n('Bump', Strength=.85, Distance=.0030, Height=h))); m.diffuse_color = c; return m
def picture(name, path, glow=0., rough=.6, fit=False):
    """An image on a surface, for screens, papers, signs. Uses the first UV map, 0 to 1 across the face."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); n = Nodes(t); im = n('TexImage', image=bpy.data.images.load(os.path.abspath(path), check_existing=True), Vector=n('UVMap', uv_map='face'))
    b = n.node('BsdfPrincipled', Base_Color=im if not glow else (0, 0, 0, 1), Roughness=rough)
    if glow: t.links.new(im, b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = glow
    n.node('OutputMaterial', Surface=b.outputs[0]); return m
