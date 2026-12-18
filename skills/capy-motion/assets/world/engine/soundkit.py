"""Shared sound kit: from kit import *; k = Kit(seconds); k.put(x, t, gain, pan, wet); k.save("out/x.wav")."""
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve, resample_poly
from scipy.io import wavfile
SR = 48000; rng = np.random.default_rng(7)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], "band", fs=SR, output="sos"), x)
def lp(x, f, o=2): return sosfilt(butter(o, f, "low", fs=SR, output="sos"), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, "high", fs=SR, output="sos"), x)
def tt(d): return np.arange(int(d * SR)) / SR
def env(n, a, r): e = np.ones(n); a, r = max(1, int(a*SR)), max(1, int(r*SR)); e[:a] = np.linspace(0, 1, a); e[-r:] *= np.linspace(1, 0, r) ** 1.5; return e
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
def load(path, a=0, b=None, fade=.02):
    """A real recording (48 kHz wav, convert with ffmpeg first), cut a..b seconds, mono, peak 1."""
    sr, x = wavfile.read(path); assert sr == SR, (path, sr); x = x.astype(float); x = x.mean(1) if x.ndim > 1 else x
    x = x[int(a*SR): None if b is None else int(b*SR)]; x = x / max(1e-9, np.abs(x).max()); return x * env(len(x), fade, fade)
def kal(m, d=1.6): t = tt(d); f = hz(m); return (np.sin(2*np.pi*f*t) * np.exp(-t*3.4) + .35*np.sin(2*np.pi*f*2.01*t) * np.exp(-t*6) + .22*np.sin(2*np.pi*f*5.4*t) * np.exp(-t*22)) * env(len(t), .002, .2)
def skin(f, d=.35, snap=.3): t = tt(d); return np.sin(2*np.pi*np.cumsum(f*(1+1.2*np.exp(-t*45)))/SR) * np.exp(-t*(11 if f < 120 else 17)) + snap*hp(rng.standard_normal(len(t)), 1500) * np.exp(-t*75)
class Kit:
    def __init__(s, T): s.T = T; s.N = int(SR*T); s.L, s.R, s.W = np.zeros(s.N), np.zeros(s.N), np.zeros(s.N)
    def put(s, x, t, g=1.0, pan=0.0, wet=0.2):
        i = int(t * SR)
        if i >= s.N or i < 0: return
        x = x[: s.N - i] * g; a = (pan + 1) * np.pi / 4; e = i + len(x); s.L[i:e] += x*np.cos(a)*1.2; s.R[i:e] += x*np.sin(a)*1.2; s.W[i:e] += x*wet
    def curve(s, pts): p = np.array(pts, float); return np.interp(np.arange(s.N)/SR, p[:, 0], p[:, 1])
    def bed(s, x, pts, shift=900): x = np.resize(x, s.N) * s.curve(pts); s.L += x; s.R += np.roll(x, shift)
    def pad(s, ms, d, g, t0, cut=1400):
        t = tt(d); o = np.zeros(len(t))
        for m in ms:
            for c in (-.06, .05): f = hz(m + c); o += sum(np.sin(2*np.pi*f*h*t + m + c*50)/h**1.6 for h in range(1, 6))
        s.put(lp(o, cut) * env(len(t), min(1.4, d*.3), min(1.8, d*.4)), t0, g/len(ms), 0, .55)
    def save(s, path, fin=.4, fout=.6):
        ir = rng.standard_normal(int(2.2*SR)) * np.exp(-tt(2.2)*2.9); il, ir2 = lp(ir, 4200), lp(np.roll(ir, 5000), 4200); k = .16/np.sqrt(np.mean(il**2)*len(il))
        L = s.L + fftconvolve(s.W, il)[:s.N]*k*2.2; R = s.R + fftconvolve(s.W, ir2)[:s.N]*k*2.2; x = hp(np.stack([L, R]), 28).T
        x *= np.interp(np.arange(s.N)/SR, [0, fin, s.T-fout, s.T], [0, 1, 1, 0])[:, None]; x = np.tanh(x*1.15); x /= max(1, np.abs(x).max()/.89)
        wavfile.write(path, SR, (x*32767).astype(np.int16)); print(path, "peak", round(float(np.abs(x).max()), 3))
