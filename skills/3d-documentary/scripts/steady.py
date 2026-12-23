"""Holding surfaces still. Every rendered frame comes with the true movement of each pixel, so the frames either side
can be laid exactly on top of it and averaged. That removes the crawling and flicker a clean single frame hides."""
import os, math
import numpy as np

def read_raw(path):
    import OpenImageIO as oiio
    i = oiio.ImageInput.open(path)
    if i is None: raise IOError(oiio.geterror())
    s = i.spec(); a = np.asarray(i.read_image(0, 0, 0, s.nchannels, 'float'), np.float32).reshape(s.height, s.width, s.nchannels); i.close(); return a, list(s.channelnames)
def read_picture(path): return read_raw(path)[0][:, :, :3]
def read_motion(path):
    """(to the previous frame, to the next frame, depth). x runs right, y runs down, in pixels."""
    import OpenImageIO as oiio
    i = oiio.ImageInput.open(path); C = {}; k = 0
    if i is None: raise IOError(oiio.geterror())
    while i.seek_subimage(k, 0):
        s = i.spec(); a = np.asarray(i.read_image(k, 0, 0, s.nchannels, 'float'), np.float32).reshape(s.height, s.width, s.nchannels)
        for j, n in enumerate(s.channelnames): C[n.lower()] = a[:, :, j]
        k += 1
    i.close(); g = lambda *w: next(v for n, v in C.items() if n.endswith(w)); return np.stack([g('motion.r', 'motion.x'), -g('motion.g', 'motion.y')], -1), np.stack([-g('motion.b', 'motion.z'), g('motion.a', 'motion.w')], -1), next(v for n, v in C.items() if 'depth' in n)
def sample(a, x, y):
    """Bilinear lookup. a is (h, w) or (h, w, c)."""
    h, w = a.shape[:2]; x = np.clip(x, 0, w - 1.001); y = np.clip(y, 0, h - 1.001); i = x.astype(np.int32); j = y.astype(np.int32); fx = (x - i).astype(np.float32); fy = (y - j).astype(np.float32); k = j * w + i; b = a.reshape(h * w, -1); fx = fx.reshape(-1, 1); fy = fy.reshape(-1, 1); k = k.ravel(); r = (b[k] * (1 - fx) + b[k + 1] * fx) * (1 - fy) + (b[k + w] * (1 - fx) + b[k + w + 1] * fx) * fy; return r.reshape(a.shape)
def soften(a, r=1):
    """Small box blur, for judging differences over a patch and not a single pixel."""
    p = np.pad(a, ((r + 1, r), (r + 1, r)), 'edge').cumsum(0).cumsum(1); n = 2 * r + 1; return (p[n:, n:] - p[:-n, n:] - p[n:, :-n] + p[:-n, :-n]) / (n * n)
_G = {}
def grid(h, w):
    if (h, w) not in _G: y, x = np.mgrid[0:h, 0:w].astype(np.float32); _G[h, w] = (x, y)
    return _G[h, w]
def corners(x, y, h, w):
    """Where to look up and how much of each of the four neighbours to take. Worked out once, used for every channel."""
    x = np.clip(x, 0, w - 1.001); y = np.clip(y, 0, h - 1.001); i = x.astype(np.int32); j = y.astype(np.int32); fx = (x - i).ravel()[:, None]; fy = (y - j).ravel()[:, None]; k = (j * w + i).ravel(); return k, (1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy
def pull(a, c, h, w):
    b = a.reshape(h * w, -1); k, p, q, r, s = c; o = np.take(b, k, 0); o *= p; t = np.take(b, k + 1, 0); t *= q; o += t; t = np.take(b, k + w, 0); t *= r; o += t; t = np.take(b, k + w + 1, 0); t *= s; o += t; return o.reshape(h, w, -1)
def lay_over(cur, frames, t, reach, lo=.020, hi=.055):
    """Average frame t with its neighbours, following the movement. frames: {f: (picture, back, ahead, depth)}."""
    C, vb, va, Z = frames[t]; h, w = Z.shape; X, Y = grid(h, w); acc = C.copy(); tot = np.ones((h, w), np.float32); tol = .04 * Z + .03
    for d in (-1, 1):
        s = t; m = vb if d < 0 else va; x = X + m[:, :, 0]; y = Y + m[:, :, 1]; ok = np.ones((h, w), np.float32)
        for k in range(1, reach + 1):
            s += d
            if s not in frames: break
            P, b, a, Q = frames[s]; c = corners(x, y, h, w); q = pull(P, c, h, w); z = pull(Q, c, h, w)[:, :, 0]; ok = ok * (np.abs(z - Z) < tol) * (x >= 0) * (x <= w - 1) * (y >= 0) * (y <= h - 1)
            e = soften(np.abs(q - C).max(2), 1); g = ok * np.clip((hi - e) / (hi - lo), 0, 1) * (.92 ** (k - 1)); acc += q * g[:, :, None]; tot += g
            if k < reach: m = pull(b if d < 0 else a, c, h, w); x = x + m[:, :, 0]; y = y + m[:, :, 1]
    return acc / tot[:, :, None]
def restless(cur, prev, nxt, mv, mz, pz, nz):
    """Flicker: how far each spot jumps away from where it was one frame before and one frame after, once real movement is taken away.
    A light that slowly dims or a glow that slides past doesn't count, because it lies between its neighbours. In steps of 255.
    Under 0.5 looks still. Over 1 the eye sees it crawl. Returns (over the whole picture, the worst places)."""
    h, w = mz.shape; X, Y = grid(h, w); back, ahead = mv; ok = np.ones((h, w), bool); tol = .04 * mz + .03; mid = 0.
    for v, P, Q in ((back, prev, pz), (ahead, nxt, nz)): x, y = X + v[:, :, 0], Y + v[:, :, 1]; c = corners(x, y, h, w); mid = mid + pull(P.mean(2), c, h, w)[:, :, 0] * .5; ok &= (np.abs(pull(Q, c, h, w)[:, :, 0] - mz) < tol) & (x > 1) & (x < w - 2) & (y > 1) & (y < h - 2) & (np.hypot(v[:, :, 0], v[:, :, 1]) < 30)
    e = np.abs(soften((cur.mean(2) - mid) * 255, 1))
    if ok.sum() < 500: return 0., 0.
    return float(e[ok].mean()), float(np.percentile(e[ok], 97))
