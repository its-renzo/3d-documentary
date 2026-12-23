"""The narrator. Turns the words of the film into speech and writes down when every word is said.

film.json "voice" can be a Kokoro voice (af_heart, am_michael, bf_emma, bm_george ...), "computer" for the voice built into
this machine, or the path of a recording of someone reading the same words."""
import os, sys, re, json, wave, math, subprocess, tempfile, platform
import numpy as np
RATE = 48000
HOME = os.environ.get('DOCUMENTARY_HOME') or os.path.join(os.path.expanduser('~'), '.3d-documentary')
MODEL = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/'
FILES = {'kokoro-v1.0.fp16.onnx': 'the voice, about 164 MB', 'voices-v1.0.bin': 'the different speakers, about 28 MB'}
SUMS = {'kokoro-v1.0.fp16.onnx': 'f3a290d384fbb27966d462905c71a46cef9e5fd00516b40df32a0b4afe77ac96', 'voices-v1.0.bin': 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d'}
ADDON = ['kokoro-onnx==0.6.1', 'onnxruntime==1.32.0', 'espeakng-loader==0.2.4', 'phonemizer==3.6.0', 'flatbuffers==26.12.11', 'packaging==26.4', 'protobuf==7.37.1', 'joblib==1.6.0', 'cloudpickle==3.1.3', 'attrs==26.1.0', 'dlinfo==2.0.0', 'typing-extensions==4.16.0']      # exactly the versions this was tested with
VOICES = dict(am_michael='American man, deep and steady', am_fenrir='American man, lively', am_puck='American man, casual', bm_fable='British man, storyteller', bm_george='British man, calm', af_heart='American woman, warm', af_bella='American woman, even', af_nicole='American woman, close and quiet', bf_emma='British woman, clear')
EVEN = dict(am_michael=1.12, am_fenrir=.88, am_puck=.9, bm_fable=1.09, bm_george=1.07, af_heart=.92, af_bella=.94, bf_emma=.89)      # brings every voice to about 160 words a minute

def save_wav(path, x, rate=RATE):
    x = np.asarray(x, np.float64); x = x[:, None] if x.ndim == 1 else x
    with wave.open(path, 'wb') as w: w.setnchannels(x.shape[1]); w.setsampwidth(2); w.setframerate(rate); w.writeframes((np.clip(x, -1, 1) * 32767).round().astype('<i2').tobytes())
def load_audio(path, rate=RATE):
    """Any sound file as mono at one rate."""
    try:
        with wave.open(path, 'rb') as w: r = w.getframerate(); assert w.getsampwidth() == 2; x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels()).mean(1) / 32768.
    except Exception:
        import aud; s = aud.Sound(path); r = int(s.specs[0]); x = np.asarray(s.data(), np.float64); x = x.reshape(len(x), -1).mean(1)
    return resample(x, r, rate)
def resample(x, a, b):
    if a == b: return np.asarray(x, np.float64)
    n = int(round(len(x) * b / a)); pad = 4096; y = np.pad(np.asarray(x, np.float64), pad); X = np.fft.rfft(y); m = int(round(len(y) * b / a)); Y = np.zeros(m // 2 + 1, complex); k = min(len(X), len(Y)); Y[:k] = X[:k]; z = np.fft.irfft(Y, m) * m / len(y); s = int(round(pad * b / a)); return z[s:s + n]

# ------------------------------------------------------------------ the words
SHORT = set('mr mrs ms dr st lt col gen sgt capt cmdr adm maj prof rev hon sen rep gov jr sr mt ft vs inc ltd messrs'.split())
def ends(word, after=None):
    """Is this the last word of its sentence? Not after Mr. or J. or U.S., and 2.6 is one word."""
    w = word.rstrip('"\'”’)'); b = w.rstrip('.').lstrip('"\'“‘(')
    if w[-1:] not in ('.', '!', '?'): return False
    if after is None: return True
    n = after.lstrip('"\'“‘(')[:1]
    if n.islower(): return False      # "Stop!" he says
    if w[-1] != '.': return True
    if b.lower() in SHORT or len(b) == 1 and b.isupper() and b != 'I' or b.lower() == 'no' and n.isdigit(): return False
    return not ('.' in b and b.isupper())      # U.S. Navy goes on, 3 a.m. The guard does not
def pieces(narration, say_as=None):
    """Sentences and pauses. '[0.6]' anywhere is a pause of 0.6 seconds."""
    t = narration if isinstance(narration, str) else ' '.join(narration); out = []
    for p in re.split(r'(\[\s*[\d.]+\s*\])', t):
        if re.fullmatch(r'\[\s*[\d.]+\s*\]', p.strip()): out.append(float(p.strip(' []'))); continue
        W = p.split(); s = []
        for i, w in enumerate(W):
            s.append(w)
            if i + 1 == len(W) or ends(w, next((x for x in W[i + 1:] if re.search(r'\w', x)), None)):
                if re.search(r'\w', ' '.join(s)): out.append(' '.join(s))
                s = []
    return out
def spoken(sentence, say_as):
    """Words as they appear on screen, and the same words as the voice should read them."""
    W = [w for w in sentence.split() if re.search(r'\w', w)]; cl = lambda x: re.sub(r"[^\w']", '', x).lower(); q = {cl(k): v for k, v in (say_as or {}).items()}; R = []
    for w in W: a = re.match(r'\W*', w).group(); b = re.search(r'\W*$', w).group(); R.append(a + q[cl(w)] + b if cl(w) in q else w)
    return W, R
def weight(w):
    """Roughly how long a word takes to say."""
    d = re.sub(r'\D', '', w); w2 = re.sub(r'[^a-z]', '', w.lower()); return .35 * bool(w2) + len(re.findall(r'[aeiouy]+', w2)) * 1. + len(re.findall(r'[bcdfghjklmnpqrstvwxz]', w2)) * .22 + len(d) * 1.5 + .15
def edges(x, rate, floor=.018):
    """First and last sample that is really speech."""
    n = int(rate * .010); e = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1) + 1e-12); on = np.flatnonzero(e > max(e.max() * floor, 1e-4)); return (on[0] * n, min(len(x), (on[-1] + 1) * n)) if len(on) else (0, len(x))
def share(words, a, b): c = np.concatenate([[0], np.cumsum([weight(w) for w in words])]); c = c / c[-1]; return [(a + (b - a) * p, a + (b - a) * q) for p, q in zip(c, c[1:])]

# ------------------------------------------------------------------ voices
def has_kokoro(): return os.path.isdir(os.path.join(HOME, 'python', 'kokoro_onnx')) and all(os.path.isfile(os.path.join(HOME, 'voice', f)) for f in FILES)
_K = {}
def kokoro_say(text_words, voice, pace, lang):
    """One sentence. Returns samples, rate and a start and end for each word."""
    if not _K:
        sys.path.insert(0, os.path.join(HOME, 'python')); import onnxruntime; onnxruntime.set_default_logger_severity(3)      # it warns about things that don't matter
        from kokoro_onnx import Kokoro; _K['k'] = Kokoro(*[os.path.join(HOME, 'voice', f) for f in FILES])
    k = _K['k']; ph = k.tokenizer.phonemize(' '.join(text_words), lang); x, r, T = k.create_timed(ph, voice=voice, speed=pace, is_phonemes=True, trim=True, sentence_pause=0., clause_pause=.10); groups = [[]]
    for t in T:
        if t.phoneme == ' ': groups.append([])
        elif t.phoneme not in '.,!?;:—…"()“”': groups[-1].append(t)
    groups = [(g[0].start, g[-1].end) for g in groups if g]; want = [max(1, len(k.tokenizer.phonemize(w.strip('.,!?;:"\'“”‘’()[]—…') or w, lang).split())) for w in text_words]; a, b = edges(x, r)
    if not groups: return x, r, share(text_words, a / r, b / r)
    if sum(want) == len(groups):
        out = []; i = 0
        for n in want: out.append((groups[i][0], groups[i + n - 1][1])); i += n
        return x, r, out
    # the voice ran some words together: lay the words over the groups in order, as evenly as their lengths allow
    c = np.cumsum([0] + [weight(w) for w in text_words]); c = c / c[-1]; D = np.cumsum([0] + [g[1] - g[0] for g in groups]); D = D / D[-1]; at = lambda u: groups[min(len(groups) - 1, max(0, int(np.searchsorted(D, u, 'right') - 1)))]; pos = lambda u: (lambda i: groups[i][0] + (groups[i][1] - groups[i][0]) * (u - D[i]) / max(D[i + 1] - D[i], 1e-9))(min(len(groups) - 1, max(0, int(np.searchsorted(D, u, 'right') - 1)))); return x, r, [(pos(p), max(pos(p) + .05, pos(q - 1e-6))) for p, q in zip(c, c[1:])]
def computer_say(text_words, voice, pace, lang):
    """The voice that comes with the machine, one breath at a time so the word times stay close."""
    parts = [[]]
    for w in text_words:
        parts[-1].append(w)
        if re.search(r'[,;:—]["”]?$', w): parts.append([])
    parts = [p for p in parts if p]; X = []; T = []; t = 0.; r = 24000
    import shutil
    if not shutil.which({'Darwin': 'say', 'Windows': 'powershell'}.get(platform.system(), 'espeak-ng')): sys.exit('This computer has no voice of its own. Run setup --voice to fetch the free narrator, or give film.json a recording of someone reading the words.')
    for p in parts:
        f = os.path.join(tempfile.mkdtemp(), 'say.wav')
        if platform.system() == 'Darwin': subprocess.run(['say', *(['-v', voice] if voice else []), '-r', str(int(168 * pace)), '-o', f, '--data-format=LEI16@24000', ' '.join(p)], check=True)
        elif platform.system() == 'Windows': subprocess.run(['powershell', '-NoProfile', '-Command', 'Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate=%d; $s.SetOutputToWaveFile($env:SAY_FILE); $s.Speak($env:SAY_TEXT); $s.Dispose()' % round((pace - 1) * 10)], check=True, env=dict(os.environ, SAY_FILE=f, SAY_TEXT=' '.join(p)))
        else: subprocess.run(['espeak-ng', '-s', str(int(160 * pace)), '-w', f, ' '.join(p)], check=True)
        x = load_audio(f, r); os.remove(f); a, b = edges(x, r); x = x[max(0, a - 240):b + 480]; X += [x, np.zeros(int(.13 * r))]; T += [(t + p_, t + q) for p_, q in share(p, .01, (b - a) / r + .01)]; t += len(x) / r + .13
    return np.concatenate(X[:-1]), r, T
def features(x, rate):
    """Mel spectrum shape per 10 ms, for laying one reading over another."""
    x = resample(x, rate, 16000); n = 400; h = 160; m = 1 + max(0, len(x) - n) // h; F = np.abs(np.fft.rfft(x[np.arange(n)[None] + h * np.arange(m)[:, None]] * np.hanning(n), 512)) ** 2; mel = lambda f: 2595 * np.log10(1 + f / 700); e = 700 * (10 ** (np.linspace(mel(90), mel(7000), 28) / 2595) - 1); f = np.fft.rfftfreq(512, 1 / 16000); B = np.array([np.clip(np.minimum((f - a) / (b - a), (c - f) / (c - b)), 0, None) for a, b, c in zip(e, e[1:], e[2:])]); L = np.log(F @ B.T + 1e-7); C = L @ np.cos(np.pi / 26 * (np.arange(26) + .5)[:, None] * np.arange(13)[None]); C = (C - C.mean(0)) / (C.std(0) + 1e-6); return C
def lay_reading(ref, rec):
    """For each 10 ms of ref, the matching 10 ms of rec."""
    n, m = len(ref), len(rec); D = ((ref ** 2).sum(1)[:, None] + (rec ** 2).sum(1)[None] - 2 * ref @ rec.T).clip(0) ** .5; A = np.full((n + 1, m + 1), np.inf); A[0, 0] = 0; S = np.zeros((n + 1, m + 1), np.int8)
    for d in range(2, n + m + 1):
        i = np.arange(max(1, d - m), min(n, d - 1) + 1); j = d - i; c = np.stack([A[i - 1, j - 1], A[i - 1, j] + .3, A[i, j - 1] + .3]); k = c.argmin(0); A[i, j] = D[i - 1, j - 1] + c[k, np.arange(len(i))]; S[i, j] = k
    i, j = n, m; P = np.zeros(n, int)
    while i > 0 and j > 0: P[i - 1] = j - 1; k = S[i, j]; i -= k != 2; j -= k != 1
    return P

def beats(x, W, N, rate=RATE):
    """The pauses of a recording: at least as long as the ones written in the narration, and none so long that the film stands still."""
    n = rate // 200; e = np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)); low = e < np.percentile(e, 95) * .04; out = []; cut = 0; moved = 0.; i = 0; want = 0.
    for p in N:      # a pause in seconds, or how many words a sentence has
        if isinstance(p, float): want += p; continue
        if i:      # the silence between the last sentence and this one
            a, b = int((W[i - 1]['end'] - .35) * 200), int((W[i]['start'] + .35) * 200); runs = []; k = max(a, 0)
            while k < min(b, len(low)):
                if low[k]:
                    j = k
                    while j < len(low) and low[j]: j += 1
                    runs.append((j - k, k, j)); k = j
                else: k += 1
            if runs and max(runs)[0] >= 16:
                m, k, j = max(runs); now = m / 200; new = max(now, want) if want else min(now, .9); mid = (k + j) // 2 * n
                if new > now: out += [x[cut:mid], np.zeros(int((new - now) * rate))]; cut = mid
                elif new < now: h = int((now - new) * rate / 2); out.append(x[cut:mid - h]); cut = mid + h
                moved += new - now
        for w in W[i:i + p]: w['start'] += moved; w['end'] += moved
        i += p; want = 0.
    return np.concatenate(out + [x[cut:]])
def tidy(x, rate=RATE):
    """Rumble out, level even, a comfortable speaking loudness."""
    F = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / rate); x = np.fft.irfft(F / (1 + (70 / np.maximum(f, 1)) ** 6) * (1 + .18 / (1 + ((f - 3200) / 1500) ** 2)), len(x)); n = int(.02 * rate); e = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, 'same') + 1e-10); on = e > e.max() * .06; ref = np.exp(np.log(e[on]).mean()); g = np.minimum(2.2, (np.maximum(e, ref * .25) / ref) ** -.32); g = np.convolve(g, np.ones(2 * n) / (2 * n), 'same'); x = x * g; r = np.sqrt((x[on] ** 2).mean()); x = x * (.115 / r); return np.tanh(x * 1.15) / 1.15

def make(root, film):
    """Read the whole narration. Writes voice/narration.wav and voice/words.json."""
    v = film.get('voice') or ('am_michael' if has_kokoro() else 'computer'); pace = float(film.get('pace', 1.)); say = film.get('say_as') or {}; P = pieces(film['narration'], say); lead, tail = float(film.get('lead', .9)), float(film.get('tail', 2.4)); gap = float(film.get('gap', .42)); rec = None
    if v.endswith(('.wav', '.mp3', '.m4a', '.aac', '.flac', '.ogg', '.aif', '.aiff')):
        rec = v if os.path.isabs(v) else os.path.join(root, v)
        if not os.path.isfile(rec): sys.exit('There is no recording at ' + rec)
    kok = has_kokoro() and (rec or v in VOICES or re.fullmatch(r'[abefhijpz][fm]_\w+', v)); name = v if kok and not rec else 'am_michael'
    if not kok and not rec and not v.startswith('computer'): sys.exit('The voice "%s" needs Kokoro, which is not installed. Run setup --voice, or set "voice": "computer".' % v)
    lang = 'en-gb' if name[:1] == 'b' else 'en-us'; comp = v.split(':', 1)[1].strip() if v.startswith('computer:') else ''; X = [np.zeros(int(lead * RATE))]; W = []; t = lead; wait = 0.
    for i, p in enumerate(P):
        if isinstance(p, float): X.append(np.zeros(int(p * RATE))); t += p; wait = 0; continue
        if wait: X.append(np.zeros(int(wait * RATE))); t += wait
        show, read = spoken(p, say); x, r, T = (kokoro_say(read, name, min(2., max(.5, pace * EVEN.get(name, 1.))), lang) if kok else computer_say(read, comp, pace, lang)); x = resample(x, r, RATE); W += [dict(word=w, start=t + a, end=t + b) for w, (a, b) in zip(show, T)]; X.append(x); t += len(x) / RATE; wait = gap
    x = np.concatenate(X); n = len(W)
    if rec:
        y = load_audio(rec); a, b = edges(y, RATE); y = y[max(0, a - 2400):b + 4800]; sp = x[int(lead * RATE):]; M = lay_reading(features(sp, RATE), features(y, RATE)); q = lambda s: M[int(np.clip((s - lead) * 100, 0, len(M) - 1))] / 100 + lead
        for w in W: w['start'], w['end'] = float(q(w['start'])), float(max(q(w['start']) + .05, q(w['end'])))
        x = beats(np.concatenate([np.zeros(int(lead * RATE)), y]), W, [p if isinstance(p, float) else len(spoken(p, say)[0]) for p in P])
    for a, b in zip(W, W[1:]): a['end'] = min(a['end'], b['start']) if b['start'] > a['start'] + .03 else a['end']
    for w in W: w['start'], w['end'] = round(float(w['start']), 3), round(float(w['end']), 3)
    end = W[-1]['end'] + tail; F = math.ceil(end * 24); x = np.pad(x, (0, max(0, F * 2000 - len(x))))[:F * 2000]; os.makedirs(os.path.join(root, 'voice'), exist_ok=True); save_wav(os.path.join(root, 'voice', 'narration.wav'), tidy(x)); d = dict(voice='recording' if rec else (name if kok else v), frames=F, seconds=round(F / 24, 2), words=W); json.dump(d, open(os.path.join(root, 'voice', 'words.json'), 'w'), indent=1); return d
