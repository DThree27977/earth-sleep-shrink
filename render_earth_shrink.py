import math
import os
import subprocess
import sys
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import imageio_ffmpeg

# ============================================================
# CONFIG: 1080x1920 (9:16 Vertical), 30 FPS, ~43s
# ============================================================
W, H = 1080, 1920
FPS = 30
DURATION = 43.0
TOTAL_FRAMES = int(FPS * DURATION)
SAMPLE_RATE = 44100

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "output")
os.makedirs(OUT_DIR, exist_ok=True)
OUT_MP4 = os.path.join(OUT_DIR, "熬夜缩地术_每少睡1人地球小1厘米.mp4")
TMP_WAV = os.path.join(OUT_DIR, "_tmp_audio.wav")

# Earth constants
D0_KM = 12742.0
D0_CM = 1_274_200_000.0  # 12.742 亿 cm
RS_DIAM_CM = 1.774       # Schwarzschild diameter of Earth (~1.774 cm)

# Fonts (Windows Microsoft YaHei Bold / Regular)
FONT_BOLD_PATH = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG_PATH = r"C:\Windows\Fonts\msyh.ttc"
if not os.path.exists(FONT_BOLD_PATH):
    FONT_BOLD_PATH = r"C:\Windows\Fonts\simhei.ttf"
if not os.path.exists(FONT_REG_PATH):
    FONT_REG_PATH = FONT_BOLD_PATH

_font_cache = {}
def get_font(size, bold=True):
    key = (size, bold)
    if key not in _font_cache:
        path = FONT_BOLD_PATH if bold else FONT_REG_PATH
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]

# ============================================================
# TIMELINE MILESTONES
# Each segment:
#   t_start -> t_arrive (animated transition)
#   t_arrive -> next t_start (impact hold / slow drift)
# ============================================================
STAGES = [
    {
        "t_start": 0.0,
        "t_arrive": 0.0,
        "people": 0,
        "tag": "今晚 23:59 · 正常地球",
        "title": "假如每少睡 1 人",
        "desc": "地球直径缩小 1 厘米（质量不变）",
        "ref": "原始地球 12,742 km",
        "accent": (56, 189, 248),     # sky cyan
        "bg": (5, 10, 22),
        "heat": 0.0,
        "shake": 0.0,
        "boom": 0.25,
    },
    {
        "t_start": 3.4,
        "t_arrive": 5.2,
        "people": 10_000_000,         # 1000 万 -> -100 km
        "tag": "一线城市打工人熬夜",
        "title": "地球小了 100 公里",
        "desc": "几乎毫无感觉，你决定再刷 5 分钟手机",
        "ref": "缩小约 0.8%",
        "accent": (56, 189, 248),
        "bg": (6, 12, 26),
        "heat": 0.05,
        "shake": 5.0,
        "boom": 0.45,
    },
    {
        "t_start": 8.0,
        "t_arrive": 10.2,
        "people": 150_000_000,        # 1.5 亿 -> -1500 km -> 11,242 km (1.28 G)
        "tag": "全国熬夜党正式上线",
        "title": "早上莫名胖了 30 斤",
        "desc": "重力涨到 1.28G，你还以为昨晚夜宵吃多了",
        "ref": "直径 11,242 km",
        "accent": (250, 204, 21),     # amber yellow
        "bg": (16, 14, 18),
        "heat": 0.18,
        "shake": 10.0,
        "boom": 0.60,
    },
    {
        "t_start": 13.2,
        "t_arrive": 15.6,
        "people": 637_100_000,        # 6.37 亿 -> 直径腰斩 6,371 km (4.0 G)
        "tag": "地球直径直接腰斩！",
        "title": "重力暴涨 4 倍",
        "desc": "鸟类集体坠机，普通人被死死按在床上起不来",
        "ref": "仅剩原尺寸 50%",
        "accent": (251, 146, 60),     # vivid orange
        "bg": (26, 12, 10),
        "heat": 0.45,
        "shake": 18.0,
        "boom": 0.78,
    },
    {
        "t_start": 18.8,
        "t_arrive": 21.4,
        "people": 926_800_000,        # 9.27 亿 -> 3,474 km (月球大小, 13.4 G)
        "tag": "缩成一颗月球大小",
        "title": "地壳被彻底挤爆！",
        "desc": "摩天大楼像积木般压塌，全球喷发超级熔岩",
        "ref": "≈ 月球大小 (3,474 km)",
        "accent": (248, 81, 73),      # crimson red
        "bg": (34, 7, 10),
        "heat": 0.82,
        "shake": 26.0,
        "boom": 0.90,
    },
    {
        "t_start": 24.8,
        "t_arrive": 27.6,
        "people": 1_264_200_000,      # 12.64 亿 -> 100 km (北京市宽度, 16,236 G)
        "tag": "仅剩北京市宽度",
        "title": "物质压成原子浆！",
        "desc": "山峰瞬间气化，密度飙升百万倍，逼近白矮星",
        "ref": "≈ 北京市宽度 (100 km)",
        "accent": (192, 132, 252),    # hyper violet
        "bg": (18, 6, 30),
        "heat": 1.0,
        "shake": 34.0,
        "boom": 0.95,
    },
    {
        "t_start": 30.8,
        "t_arrive": 34.8,
        "people": 1_274_199_998,      # 12.742 亿 -> 1.77 cm (玻璃珠)
        "tag": "缩成一颗玻璃珠大小",
        "title": "突破史瓦西极限！",
        "desc": "直径仅剩 1.77 厘米，连光都逃不出来了——",
        "ref": "≈ 一颗玻璃珠 (1.77 cm)",
        "accent": (255, 255, 255),
        "bg": (8, 3, 18),
        "heat": 1.0,
        "shake": 42.0,
        "boom": 0.0,  # handled by dead silence + massive drop at 35.6s
    },
    {
        "t_start": 35.6,
        "t_arrive": 35.6,
        "people": 1_274_200_000,      # BLACK HOLE!
        "tag": "地球 · 正式成为黑洞",
        "title": "而此刻...",
        "desc": "全球还有一半的熬夜人，甚至还没关掉手机",
        "ref": "事件视界 1.77 cm · 重力 ∞",
        "accent": (255, 168, 56),     # Gargantua gold
        "bg": (3, 2, 6),
        "heat": 1.0,
        "shake": 52.0,
        "boom": 1.0,
    },
]

BLACKHOLE_T = 35.6
SILENCE_START = 35.15

def ease_in_out_cubic(x):
    x = max(0.0, min(1.0, x))
    return 4 * x * x * x if x < 0.5 else 1 - ((-2 * x + 2) ** 3) / 2

def ease_out_expo(x):
    x = max(0.0, min(1.0, x))
    return 1.0 if x >= 1.0 else 1.0 - (2.0 ** (-10.0 * x))

def lerp(a, b, t):
    return a + (b - a) * t

def lerp_color(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))

def get_state_at_time(t):
    """Returns interpolated physics & narrative state at timestamp t."""
    # Find current stage index
    idx = 0
    for i in range(len(STAGES)):
        if t >= STAGES[i]["t_start"]:
            idx = i
        else:
            break

    cur = STAGES[idx]
    prev = STAGES[idx - 1] if idx > 0 else cur

    if idx == 0 or t >= cur["t_arrive"] or cur["t_arrive"] == cur["t_start"]:
        frac = 1.0
    else:
        raw = (t - cur["t_start"]) / (cur["t_arrive"] - cur["t_start"])
        frac = ease_in_out_cubic(raw)

    # Interpolate people / diameter
    if idx == 6:
        # Logarithmic diameter sweep from 100 km (1e7 cm) down to 1.774 cm!
        log_d0 = math.log10(10_000_000.0)
        log_d1 = math.log10(RS_DIAM_CM)
        diam_cm = 10.0 ** lerp(log_d0, log_d1, frac)
        people = D0_CM - diam_cm
    elif idx == 7:
        diam_cm = RS_DIAM_CM
        people = D0_CM
    else:
        people = lerp(prev["people"], cur["people"], frac)
        diam_cm = max(RS_DIAM_CM, D0_CM - people)

    diam_km = diam_cm / 100_000.0
    ratio = D0_CM / max(RS_DIAM_CM, diam_cm)
    gravity_g = ratio ** 2
    density = 5.51 * (ratio ** 3)

    accent = lerp_color(prev["accent"], cur["accent"], frac)
    bg = lerp_color(prev["bg"], cur["bg"], frac)
    heat = lerp(prev["heat"], cur["heat"], frac)

    # Text shows new stage slightly before full arrival for punchy rhythm
    text_stage = cur if (idx == 0 or idx == 7 or frac >= 0.65) else prev
    # Time since arrival of current milestone (for impact animations)
    t_since_hit = t - cur["t_arrive"]
    if t_since_hit < 0:
        t_since_hit = 999.0

    # Also track card pop animation time
    if idx == 0:
        t_card = t
    elif idx == 7:
        t_card = t - BLACKHOLE_T
    else:
        t_trigger = cur["t_start"] + 0.65 * (cur["t_arrive"] - cur["t_start"])
        t_card = t - t_trigger if t >= t_trigger else (t - prev["t_start"])

    return {
        "idx": idx,
        "frac": frac,
        "people": people,
        "diam_cm": diam_cm,
        "diam_km": diam_km,
        "gravity_g": gravity_g,
        "density": density,
        "accent": accent,
        "bg": bg,
        "heat": heat,
        "text_stage": text_stage,
        "cur_stage": cur,
        "t_since_hit": t_since_hit,
        "t_card": max(0.0, t_card),
        "is_blackhole": t >= BLACKHOLE_T,
        "in_silence": SILENCE_START <= t < BLACKHOLE_T,
    }

# ============================================================
# PROCEDURAL EARTH TEXTURE (Equirectangular 360x180)
# ============================================================
def build_earth_textures():
    tex_w, tex_h = 360, 180
    lon = np.linspace(-np.pi, np.pi, tex_w)[None, :]
    lat = np.linspace(-np.pi / 2, np.pi / 2, tex_h)[:, None]

    # Smooth multi-octave trigonometric pseudo-noise on sphere
    x = np.cos(lat) * np.cos(lon)
    y = np.sin(lat)
    z = np.cos(lat) * np.sin(lon)

    def fbm(px, py, pz):
        v = (
            0.50 * np.sin(2.1 * px + 1.3 * py + 0.7 * pz) * np.cos(1.7 * pz - 0.9 * py)
            + 0.28 * np.sin(4.3 * px - 3.1 * pz + 1.5 * py)
            + 0.16 * np.cos(8.5 * py + 6.2 * px - 5.1 * pz)
            + 0.08 * np.sin(15.0 * px + 13.0 * py + 11.0 * pz)
        )
        return v

    elev = fbm(x * 1.15 + 0.4, y * 1.15 - 0.2, z * 1.15 + 0.7)
    clouds = fbm(x * 1.8 - 1.2, y * 2.1 + 0.6, z * 1.8 + 0.3)
    cracks = np.abs(fbm(x * 3.0 + 0.9, y * 3.0 - 0.4, z * 3.0 + 1.1))

    # Normal Earth RGB
    earth_rgb = np.zeros((tex_h, tex_w, 3), dtype=np.float32)
    # Ocean gradient
    ocean_mask = elev < 0.06
    deep = np.clip((0.06 - elev) * 2.2, 0, 1)
    earth_rgb[..., 0] = 18 * (1 - deep) + 8 * deep
    earth_rgb[..., 1] = 105 * (1 - deep) + 42 * deep
    earth_rgb[..., 2] = 195 * (1 - deep) + 125 * deep

    # Continents (green -> desert ochre -> mountain brown)
    land = ~ocean_mask
    h_norm = np.clip((elev - 0.06) / 0.55, 0, 1)
    lat_abs = np.broadcast_to(np.abs(y), elev.shape)
    earth_rgb[land, 0] = (46 + 135 * h_norm[land] + 55 * np.exp(-((lat_abs[land] - 0.35) * 4) ** 2)).clip(0, 255)
    earth_rgb[land, 1] = (145 - 30 * h_norm[land] + 20 * (1 - h_norm[land])).clip(0, 255)
    earth_rgb[land, 2] = (72 - 22 * h_norm[land]).clip(0, 255)

    # Polar ice caps
    ice = lat_abs > 0.84 - 0.08 * elev
    earth_rgb[ice] = np.array([235, 245, 255], dtype=np.float32)

    # Clouds alpha
    cloud_alpha = np.clip((clouds - 0.14) * 2.4, 0.0, 0.88).astype(np.float32)

    # Magma crack intensity (sharp bright veins where cracks ~ 0)
    magma_veins = np.clip(1.0 - cracks / 0.11, 0.0, 1.0) ** 2.2

    return earth_rgb, cloud_alpha, magma_veins

EARTH_RGB, CLOUD_ALPHA, MAGMA_VEINS = build_earth_textures()

def render_earth_sphere(radius_px, rot_rad, heat):
    """Renders a crisp 3D-shaded rotating Earth sphere with dynamic heat/magma/plasma."""
    r = max(4, int(round(radius_px)))
    size = r * 2 + 2
    yy, xx = np.mgrid[-r:r+2, -r:r+2].astype(np.float32)
    nx = xx / r
    ny = yy / r
    r2 = nx * nx + ny * ny
    inside = r2 <= 1.0

    rgba = np.zeros((size, size, 4), dtype=np.uint8)
    if not np.any(inside):
        return Image.fromarray(rgba, "RGBA")

    nz = np.zeros_like(nx)
    nz[inside] = np.sqrt(np.maximum(0.0, 1.0 - r2[inside]))

    # Spherical coordinates
    lat = np.arcsin(np.clip(ny[inside], -1.0, 1.0))
    lon = np.arctan2(nx[inside], nz[inside]) + rot_rad
    lon = (lon + np.pi) % (2 * np.pi) - np.pi

    tex_h, tex_w = EARTH_RGB.shape[:2]
    u = ((lon + np.pi) / (2 * np.pi) * (tex_w - 1)).astype(np.int32)
    v = ((lat + np.pi / 2) / np.pi * (tex_h - 1)).astype(np.int32)

    base = EARTH_RGB[v, u].copy()
    cld = CLOUD_ALPHA[v, u]
    veins = MAGMA_VEINS[v, u]

    # Blend clouds (clouds evaporate as heat rises)
    cld_eff = cld * max(0.0, 1.0 - heat * 1.45)
    base = base * (1.0 - cld_eff[:, None]) + 245.0 * cld_eff[:, None]

    # Lighting (sun from top-left-front)
    lx, ly, lz = -0.48, -0.35, 0.80
    diff = np.clip(nx[inside] * lx + ny[inside] * ly + nz[inside] * lz, 0.0, 1.0)
    ambient = 0.22 + 0.15 * heat
    shade = ambient + (1.0 - ambient) * (diff ** 0.85)
    lit = base * shade[:, None]

    # Fresnel rim glow (atmosphere -> fiery orange -> plasma violet)
    rim = (1.0 - nz[inside]) ** 2.6
    if heat < 0.5:
        rim_col = np.array(lerp_color((70, 195, 255), (255, 140, 50), heat * 2.0), dtype=np.float32)
    else:
        rim_col = np.array(lerp_color((255, 110, 40), (210, 140, 255), (heat - 0.5) * 2.0), dtype=np.float32)

    # Heat evolution: scorching crust -> blazing magma fissures -> degenerate white-violet plasma
    if heat > 0.25:
        scorch = np.clip((heat - 0.25) / 0.55, 0.0, 1.0)
        # Darken crust into charred basalt
        charred = np.array([32, 16, 18], dtype=np.float32)
        lit = lit * (1.0 - scorch * 0.72) + charred * (scorch * 0.72)
        # Glow magma fissures intensely
        magma_pow = np.clip((heat - 0.30) / 0.50, 0.0, 1.0)
        magma_col = np.stack([
            255.0 * np.ones_like(veins),
            90.0 + 150.0 * veins,
            20.0 + 90.0 * (veins ** 2),
        ], axis=-1)
        lit = lit + magma_col * (veins[:, None] * magma_pow * 1.65)

    if heat > 0.82:
        plasma = np.clip((heat - 0.82) / 0.18, 0.0, 1.0)
        plasma_col = np.array([235, 215, 255], dtype=np.float32)
        lit = lit * (1.0 - plasma * 0.78) + plasma_col * (plasma * 0.78)

    lit = lit + rim_col * (rim[:, None] * (0.85 + 0.5 * heat))

    # Anti-aliased edge
    edge_alpha = np.clip((1.0 - np.sqrt(r2[inside])) * r * 1.5, 0.0, 1.0)

    rgba[inside, 0] = np.clip(lit[:, 0], 0, 255).astype(np.uint8)
    rgba[inside, 1] = np.clip(lit[:, 1], 0, 255).astype(np.uint8)
    rgba[inside, 2] = np.clip(lit[:, 2], 0, 255).astype(np.uint8)
    rgba[inside, 3] = (edge_alpha * 255).astype(np.uint8)

    return Image.fromarray(rgba, "RGBA")

def render_black_hole(size, t_bh):
    """Renders an Interstellar-style Black Hole with glowing accretion disk & lensing."""
    half = size // 2
    yy, xx = np.mgrid[-half:half, -half:half].astype(np.float32)
    dist = np.sqrt(xx * xx + yy * yy) + 1e-5
    angle = np.arctan2(yy, xx)

    eh_r = size * 0.155  # Event horizon radius

    # Tilted accretion disk coordinates (elliptical)
    rot_tilt = -0.26
    cx = xx * math.cos(rot_tilt) - yy * math.sin(rot_tilt)
    cy = (xx * math.sin(rot_tilt) + yy * math.cos(rot_tilt)) * 3.3
    disk_r = np.sqrt(cx * cx + cy * cy) + 1e-5
    disk_ang = np.arctan2(cy, cx)

    # Swirling relativistic filaments in accretion disk
    swirl = 0.65 + 0.35 * np.sin(disk_ang * 3.0 - t_bh * 5.2 + disk_r * 0.065) * np.cos(disk_ang * 2.0 + t_bh * 3.1 - disk_r * 0.03)
    disk_band = np.exp(-((disk_r - eh_r * 1.95) / (eh_r * 0.85)) ** 2) * swirl
    # Inner hot ring
    inner_disk = np.exp(-((disk_r - eh_r * 1.28) / (eh_r * 0.24)) ** 2) * 1.4
    # Gravitational lensing halo (top/bottom bent light)
    lensing = np.exp(-((dist - eh_r * 1.24) / (eh_r * 0.28)) ** 2) * (0.75 + 0.25 * np.sin(angle * 2.0 - t_bh * 2.5))
    # Razor sharp photon ring
    photon_ring = np.exp(-((dist - eh_r * 1.04) / (eh_r * 0.055)) ** 2) * 1.8

    # Outer warm cosmic glow
    outer_glow = np.exp(-((dist - eh_r * 1.5) / (eh_r * 1.6)) ** 2) * 0.32

    intensity = disk_band + inner_disk + lensing * 0.95 + photon_ring + outer_glow

    # Color mapping: deep crimson -> blazing gold -> blinding white core
    r_ch = np.clip(intensity * 265.0, 0, 255)
    g_ch = np.clip((intensity ** 1.35) * 168.0, 0, 255)
    b_ch = np.clip((intensity ** 2.3) * 125.0 + outer_glow * 140.0, 0, 255)

    alpha = np.clip(intensity * 215.0, 0, 255)

    # Pitch-black Event Horizon in the center (except front accretion disk crossing over)
    front_disk = (cy > 0) & (disk_r > eh_r * 1.15)
    in_eh = (dist < eh_r) & (~front_disk)
    r_ch[in_eh] = 0
    g_ch[in_eh] = 0
    b_ch[in_eh] = 0
    alpha[dist < eh_r] = 255

    # Smooth event horizon rim
    rgba = np.stack([r_ch, g_ch, b_ch, alpha], axis=-1).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")

# ============================================================
# FORMATTERS
# ============================================================
def fmt_people(n):
    if n < 10_000:
        return f"{int(round(n)):,} 人"
    elif n < 100_000_000:
        return f"{n / 10_000:,.0f} 万人"
    else:
        return f"{n / 100_000_000:.3f} 亿人"

def fmt_diam(cm, is_bh):
    if is_bh:
        return "1.77 cm"
    if cm >= 100_000:
        km = cm / 100_000.0
        if km >= 100:
            return f"{km:,.0f} km"
        return f"{km:.1f} km"
    elif cm >= 100:
        return f"{cm / 100.0:,.1f} m"
    else:
        return f"{cm:.2f} cm"

def fmt_gravity(g, is_bh):
    if is_bh:
        return "∞ (黑洞)"
    if g < 10:
        return f"{g:.2f} G"
    elif g < 10_000:
        return f"{g:,.1f} G"
    elif g < 100_000_000:
        return f"{g / 10_000:,.1f} 万G"
    else:
        exp = int(math.floor(math.log10(g)))
        mant = g / (10 ** exp)
        return f"{mant:.1f}×10^{exp} G"

def fmt_density(d, is_bh):
    if is_bh:
        return "奇点 (∞)"
    if d < 1000:
        return f"{d:.1f} g/cm³"
    elif d < 1e7:
        return f"{d / 1e4:.1f} 万 g/cm³"
    else:
        return "中子星级别"

# ============================================================
# PROCEDURAL RHYTHMIC AUDIO SYNTHESIZER (Pure NumPy -> WAV)
# ============================================================
def synthesize_audio(wav_path):
    n_samples = int(DURATION * SAMPLE_RATE)
    audio = np.zeros(n_samples, dtype=np.float32)

    def add_wave(start_s, wave_arr, gain=1.0):
        idx0 = int(start_s * SAMPLE_RATE)
        if idx0 >= n_samples:
            return
        idx1 = min(n_samples, idx0 + len(wave_arr))
        audio[idx0:idx1] += wave_arr[: idx1 - idx0] * gain

    # 1. Subtle deep cosmic ambient drone (0s -> SILENCE_START)
    t_all = np.arange(n_samples, dtype=np.float32) / SAMPLE_RATE
    drone_env = np.where(t_all < SILENCE_START, 1.0, 0.0)
    # Fade in 0.5s
    drone_env *= np.clip(t_all / 0.6, 0.0, 1.0)
    # Pitch rises slightly as tension grows
    freq_drone = 55.0 + 18.0 * np.clip(t_all / SILENCE_START, 0, 1) ** 2
    phase_drone = 2 * np.pi * np.cumsum(freq_drone) / SAMPLE_RATE
    drone = (0.08 * np.sin(phase_drone) + 0.04 * np.sin(phase_drone * 1.5)) * drone_env
    audio += drone.astype(np.float32)

    # 2. Accelerating rhythmic tick / heartbeat pulse (0.5s -> SILENCE_START)
    t_cur = 0.5
    beat_i = 0
    while t_cur < SILENCE_START - 0.05:
        prog = t_cur / SILENCE_START
        # Beat interval shrinks from 0.52s -> 0.14s for escalating urgency!
        interval = lerp(0.52, 0.14, prog ** 1.35)
        tick_dur = 0.065
        tt = np.arange(int(tick_dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
        # Crisp high-tech percussive woodblock/synth tick
        f_tick = lerp(620.0, 1380.0, prog) * (1.18 if beat_i % 4 == 0 else 1.0)
        tick = np.sin(2 * np.pi * f_tick * tt) * np.exp(-tt * 65.0)
        # Subtle low thump on downbeats
        if beat_i % 2 == 0:
            thump = np.sin(2 * np.pi * (85.0 * np.exp(-tt * 18.0)) * tt) * np.exp(-tt * 28.0)
            tick = tick * 0.55 + thump * 0.85
        add_wave(t_cur, tick, gain=lerp(0.16, 0.34, prog))
        t_cur += interval
        beat_i += 1

    # 3. Milestone Impact Booms (sub-bass drop + crisp chime/impact)
    for i, st in enumerate(STAGES):
        if st["boom"] <= 0:
            continue
        t_hit = st["t_arrive"]
        strength = st["boom"]
        if i == 7:
            # MASSIVE BLACK HOLE DROP!
            dur = 6.8
            tt = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
            sub_f = 95.0 * np.exp(-tt * 3.8) + 34.0
            sub_ph = 2 * np.pi * np.cumsum(sub_f) / SAMPLE_RATE
            sub = np.sin(sub_ph) * np.exp(-tt * 0.62) * 0.85
            # Shock transient noise burst
            rng = np.random.default_rng(42)
            noise = rng.standard_normal(len(tt)).astype(np.float32)
            impact = noise * np.exp(-tt * 16.0) * 0.35
            # Ethereal Interstellar-like cosmic fifth chord pad
            pad_env = np.clip(tt / 0.45, 0, 1) * np.exp(-tt * 0.22)
            pad = (
                0.16 * np.sin(2 * np.pi * 110.0 * tt)
                + 0.13 * np.sin(2 * np.pi * 164.81 * tt)
                + 0.10 * np.sin(2 * np.pi * 220.0 * tt)
                + 0.08 * np.sin(2 * np.pi * 329.63 * tt)
            ) * pad_env
            add_wave(t_hit, sub + impact + pad, gain=0.95)
        else:
            dur = 1.15
            tt = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
            f_start = 110.0 - i * 6.0
            sub_f = f_start * np.exp(-tt * 7.5) + 38.0
            sub_ph = 2 * np.pi * np.cumsum(sub_f) / SAMPLE_RATE
            boom = np.sin(sub_ph) * np.exp(-tt * 3.2) * 0.72
            # Metallic alert ping
            ping_f = 440.0 + i * 110.0
            ping = np.sin(2 * np.pi * ping_f * tt) * np.exp(-tt * 14.0) * 0.22
            add_wave(t_hit, boom + ping, gain=0.65 * strength)

    # 4. Tension Riser before Black Hole (30.8s -> SILENCE_START)
    r_start = 30.8
    r_dur = SILENCE_START - r_start
    tt = np.arange(int(r_dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    prog = tt / r_dur
    riser_f = 130.0 * (2.0 ** (prog * 3.1))
    riser_ph = 2 * np.pi * np.cumsum(riser_f) / SAMPLE_RATE
    riser = (0.5 * np.sin(riser_ph) + 0.3 * np.sin(riser_ph * 2.0)) * (prog ** 1.6) * 0.45
    add_wave(r_start, riser, gain=1.0)

    # Hard cut during dramatic silence (35.15s -> 35.60s)
    s0 = int(SILENCE_START * SAMPLE_RATE)
    s1 = int(BLACKHOLE_T * SAMPLE_RATE)
    audio[s0:s1] *= 0.0

    # Soft limiter & normalize
    audio = np.tanh(audio * 1.15) * 0.92
    pcm = (audio * 32767.0).astype(np.int16)

    with wave.open(wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())

# ============================================================
# BACKGROUND STARS
# ============================================================
rng_stars = np.random.default_rng(2026)
N_STARS = 220
STAR_ANG = rng_stars.uniform(0, 2 * np.pi, N_STARS)
STAR_RAD = rng_stars.uniform(80, 1150, N_STARS)
STAR_SZ = rng_stars.uniform(1.2, 3.6, N_STARS)
STAR_PHASE = rng_stars.uniform(0, 2 * np.pi, N_STARS)
STAR_BRIGHT = rng_stars.uniform(0.35, 1.0, N_STARS)

# ============================================================
# DRAW SINGLE FRAME
# ============================================================
def draw_rounded_box(draw, xy, radius, fill, outline=None, width=2):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)

def draw_centered_text(draw, cx, y, text, font, fill, shadow=True):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = cx - tw / 2
    if shadow:
        draw.text((x + 2, y + 3), text, font=font, fill=(0, 0, 0, 170))
    draw.text((x, y), text, font=font, fill=fill)
    return th

def render_frame(frame_idx):
    t = frame_idx / FPS
    st = get_state_at_time(t)

    # Screen shake calculation
    shake_amp = 0.0
    if st["t_since_hit"] < 0.55:
        shake_amp = st["cur_stage"]["shake"] * math.exp(-st["t_since_hit"] * 7.5)
    elif st["idx"] == 6 and not st["in_silence"]:
        # Continuous vibration before collapse!
        shake_amp = 4.0 + 18.0 * (st["frac"] ** 2)

    sx = int(round(math.sin(frame_idx * 1.93) * shake_amp))
    sy = int(round(math.cos(frame_idx * 2.47) * shake_amp))

    # Base dark canvas
    img = Image.new("RGBA", (W, H), st["bg"] + (255,))
    draw = ImageDraw.Draw(img, "RGBA")

    cx = W // 2 + sx
    cy = int(H * 0.485) + sy

    # 1. Subtle radial nebula glow behind Earth
    accent = st["accent"]
    glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer, "RGBA")
    for k, alpha in [(520, 16), (370, 26), (250, 38)]:
        gdraw.ellipse((cx - k, cy - k, cx + k, cy + k), fill=(accent[0], accent[1], accent[2], alpha))
    img = Image.alpha_composite(img, glow_layer)
    draw = ImageDraw.Draw(img, "RGBA")

    # 2. Starfield (spirals inward as gravity intensifies / black hole!)
    bh_pull = 0.0
    if st["is_blackhole"]:
        bh_pull = min(1.0, (t - BLACKHOLE_T) / 5.5)
    elif st["idx"] == 6:
        bh_pull = 0.25 * st["frac"]

    for i in range(N_STARS):
        ang = STAR_ANG[i] + t * (0.04 + 0.55 * bh_pull)
        rad = STAR_RAD[i] * (1.0 - 0.52 * bh_pull * ((i % 7) / 7.0 + 0.3))
        if rad < 45:
            rad = 1050 - (45 - rad)
        px = cx + math.cos(ang) * rad
        py = cy + math.sin(ang) * rad
        if 0 <= px < W and 0 <= py < H:
            twinkle = 0.65 + 0.35 * math.sin(t * 3.5 + STAR_PHASE[i])
            b = int(255 * STAR_BRIGHT[i] * twinkle)
            sz = STAR_SZ[i]
            if st["is_blackhole"]:
                # Streak stars toward black hole!
                px2 = cx + math.cos(ang - 0.08) * (rad + 22 * bh_pull)
                py2 = cy + math.sin(ang - 0.08) * (rad + 22 * bh_pull)
                draw.line((px, py, px2, py2), fill=(255, 220, 175, int(b * 0.7)), width=max(1, int(sz)))
            else:
                draw.ellipse((px - sz, py - sz, px + sz, py + sz), fill=(220, 235, 255, b))

    # 3. Subtle HUD concentric telemetry rings
    for r_ring in (290, 390):
        draw.ellipse(
            (cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring),
            outline=(255, 255, 255, 16),
            width=1,
        )

    # 4. Compute Earth visual radius + Macro Camera Zoom!
    base_earth_r = 255.0  # Original Earth radius in px
    true_scale = st["diam_cm"] / D0_CM  # 1.0 down to 1.39e-9

    # Camera zoom kicks in smoothly below 1200 km so tiny Earth stays dramatic!
    if st["is_blackhole"]:
        zoom = 1.0
        vis_r = 255.0
    elif st["diam_km"] >= 1200.0:
        zoom = 1.0
        vis_r = max(22.0, base_earth_r * true_scale)
    else:
        # Smooth macro zoom: keep visual Earth around 65px -> 125px while showing zoom multiplier!
        target_r = lerp(95.0, 145.0, max(0.0, min(1.0, (math.log10(1200.0) - math.log10(max(0.0000177, st["diam_km"]))) / 7.8)))
        zoom = target_r / (base_earth_r * true_scale)
        vis_r = target_r

    # Draw dashed "Original Earth (12,742 km)" reference ghost circle if visible on screen
    orig_r = base_earth_r * zoom
    if orig_r < 900 and not st["is_blackhole"] and st["diam_km"] < 12650:
        # Draw dashed circle
        n_seg = 48
        for k in range(0, n_seg, 2):
            a0 = (k / n_seg) * 360
            a1 = ((k + 1) / n_seg) * 360
            draw.arc(
                (cx - orig_r, cy - orig_r, cx + orig_r, cy + orig_r),
                start=a0,
                end=a1,
                fill=(255, 255, 255, 58),
                width=2,
            )
        if orig_r < 420:
            draw_centered_text(
                draw, cx, cy - orig_r - 34, "原地球尺寸 (12,742 km)",
                get_font(22, bold=False), (255, 255, 255, 115), shadow=False
            )

    # 5. Render Earth OR Black Hole!
    if st["is_blackhole"]:
        t_bh = t - BLACKHOLE_T
        bh_size = 760
        bh_img = render_black_hole(bh_size, t_bh)
        # Pop-in scale
        sc = ease_out_expo(min(1.0, t_bh / 0.55))
        cur_s = max(16, int(bh_size * (0.3 + 0.7 * sc)))
        bh_resized = bh_img.resize((cur_s, cur_s), Image.Resampling.BILINEAR)
        img.alpha_composite(bh_resized, (cx - cur_s // 2, cy - cur_s // 2))
        draw = ImageDraw.Draw(img, "RGBA")
    else:
        # Outer atmospheric / thermal glow around Earth (fast local-patch blur!)
        halo_r = int(vis_r * 1.24)
        pad = 64
        patch_sz = (halo_r + pad) * 2
        halo_patch = Image.new("RGBA", (patch_sz, patch_sz), (0, 0, 0, 0))
        hdraw = ImageDraw.Draw(halo_patch, "RGBA")
        hdraw.ellipse(
            (pad, pad, pad + halo_r * 2, pad + halo_r * 2),
            fill=(accent[0], accent[1], accent[2], 78),
        )
        halo_patch = halo_patch.filter(ImageFilter.GaussianBlur(radius=22))
        img.alpha_composite(halo_patch, (cx - halo_r - pad, cy - halo_r - pad))

        # Rotating 3D Earth sphere
        rot_speed = 0.55 + st["heat"] * 1.6
        sphere_img = render_earth_sphere(vis_r, t * rot_speed, st["heat"])
        sw, sh = sphere_img.size
        img.alpha_composite(sphere_img, (cx - sw // 2, cy - sh // 2))
        draw = ImageDraw.Draw(img, "RGBA")

        # Caliper measurement lines flanking Earth
        cal_y = cy + vis_r + 36
        x_l = cx - vis_r
        x_r = cx + vis_r
        draw.line((x_l, cy, x_l, cal_y + 12), fill=(accent[0], accent[1], accent[2], 130), width=2)
        draw.line((x_r, cy, x_r, cal_y + 12), fill=(accent[0], accent[1], accent[2], 130), width=2)
        draw.line((x_l, cal_y, x_r, cal_y), fill=(accent[0], accent[1], accent[2], 210), width=3)
        draw_centered_text(
            draw, cx, cal_y + 16, st["text_stage"]["ref"],
            get_font(28, bold=True), (255, 255, 255, 235)
        )

        # Macro Zoom badge when zoomed in
        if zoom > 1.05:
            z_txt = f"微距放大 {zoom:,.0f}×" if zoom < 10_000 else f"微距放大 {zoom / 10_000:,.0f}万×"
            bx0, by0, bx1, by1 = cx - 155, cy - vis_r - 82, cx + 155, cy - vis_r - 36
            z_fill = lerp_color(st["bg"], accent, 0.22) + (255,)
            z_out = lerp_color(st["bg"], accent, 0.85) + (255,)
            draw_rounded_box(draw, (bx0, by0, bx1, by1), 22, fill=z_fill, outline=z_out, width=2)
            draw_centered_text(draw, cx, by0 + 8, z_txt, get_font(24, bold=True), (255, 255, 255, 255), shadow=False)

    # 6. Impact Shockwave Ring on every milestone hit
    if st["t_since_hit"] < 0.85:
        p = st["t_since_hit"] / 0.85
        ring_r = int(lerp(vis_r * 0.8, 560, ease_out_expo(p)))
        ring_col = lerp_color(st["bg"], accent, 1.0 - p) + (255,)
        draw.ellipse(
            (cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r),
            outline=ring_col,
            width=max(2, int(10 * (1.0 - p))),
        )

    # 7. Dramatic white implosion flash right at Black Hole birth (35.6s)
    if st["is_blackhole"] and (t - BLACKHOLE_T) < 0.42:
        flash_p = 1.0 - (t - BLACKHOLE_T) / 0.42
        flash_a = int(245 * (flash_p ** 1.6))
        flash_layer = Image.new("RGBA", (W, H), (255, 245, 230, flash_a))
        img = Image.alpha_composite(img, flash_layer)
        draw = ImageDraw.Draw(img, "RGBA")

    # 8. TOP HUD: Progress bar + Main Counter + 3 Physics Telemetry Cards
    # Progress bar
    prog_all = min(1.0, t / DURATION)
    draw.rectangle((0, 0, W, 10), fill=lerp_color(st["bg"], (255, 255, 255), 0.12) + (255,))
    draw.rectangle((0, 0, int(W * prog_all), 10), fill=accent + (255,))

    # Top pill header (dark glass)
    pill_fill = lerp_color(st["bg"], (255, 255, 255), 0.08) + (255,)
    pill_out = lerp_color(st["bg"], (255, 255, 255), 0.24) + (255,)
    draw_rounded_box(draw, (W // 2 - 270, 56, W // 2 + 270, 114), 29, fill=pill_fill, outline=pill_out, width=2)
    draw_centered_text(draw, W // 2, 68, "每少睡 1 人  ·  地球直径缩小 1 厘米", get_font(26, bold=True), (232, 240, 255, 255), shadow=False)

    # Big rolling sleep-deprived counter
    draw_centered_text(draw, W // 2, 138, "未睡够 8 小时人数", get_font(28, bold=False), (165, 182, 210, 255), shadow=False)
    draw_centered_text(draw, W // 2, 176, fmt_people(st["people"]), get_font(86, bold=True), accent + (255,))

    # 3 Physics metric boxes (true dark glass with accent border)
    metrics = [
        ("当前直径", fmt_diam(st["diam_cm"], st["is_blackhole"])),
        ("表面重力", fmt_gravity(st["gravity_g"], st["is_blackhole"])),
        ("平均密度", fmt_density(st["density"], st["is_blackhole"])),
    ]
    box_w = 308
    gap = 22
    start_x = (W - (box_w * 3 + gap * 2)) // 2
    box_y0, box_y1 = 304, 424
    for m_i, (label, val) in enumerate(metrics):
        bx0 = start_x + m_i * (box_w + gap)
        bx1 = bx0 + box_w
        is_grav = (m_i == 1 and st["gravity_g"] >= 3.5)
        b_fill = lerp_color(st["bg"], accent, 0.16 if is_grav else 0.08) + (255,)
        b_outline = lerp_color(st["bg"], accent, 0.90 if is_grav else 0.36) + (255,)
        draw_rounded_box(draw, (bx0, box_y0, bx1, box_y1), 22, fill=b_fill, outline=b_outline, width=2)
        draw_centered_text(draw, (bx0 + bx1) // 2, box_y0 + 18, label, get_font(24, bold=False), (175, 192, 218, 255), shadow=False)
        v_font = get_font(34 if len(val) <= 9 else 28, bold=True)
        v_col = (255, 255, 255, 255) if not is_grav else accent + (255,)
        draw_centered_text(draw, (bx0 + bx1) // 2, box_y0 + 58, val, v_font, v_col)

    # 9. BOTTOM STORY CARD (Kinetic pop-in on every stage!)
    ts = st["text_stage"]
    card_pop = ease_out_expo(min(1.0, st["t_card"] / 0.38))
    card_y_offset = int((1.0 - card_pop) * 48)
    card_vis = min(1.0, st["t_card"] / 0.22)

    cy0 = 1410 + card_y_offset
    cy1 = 1785 + card_y_offset
    card_bg_rgb = lerp_color(st["bg"], (12, 16, 28), 0.85)
    card_out_rgb = lerp_color(st["bg"], accent, 0.80 * card_vis)
    draw_rounded_box(
        draw,
        (64, cy0, W - 64, cy1),
        34,
        fill=card_bg_rgb + (255,),
        outline=card_out_rgb + (255,),
        width=3,
    )

    # Stage tag pill inside card (dark tinted glass + bright accent text)
    tag_txt = ts["tag"]
    tag_f = get_font(28, bold=True)
    tb = draw.textbbox((0, 0), tag_txt, font=tag_f)
    tw = tb[2] - tb[0]
    pw = tw + 60
    tag_fill = lerp_color(card_bg_rgb, accent, 0.22 * card_vis) + (255,)
    tag_out = lerp_color(card_bg_rgb, accent, 0.85 * card_vis) + (255,)
    tag_txt_col = lerp_color(card_bg_rgb, accent, card_vis) + (255,)
    draw_rounded_box(
        draw,
        (W // 2 - pw // 2, cy0 + 34, W // 2 + pw // 2, cy0 + 90),
        28,
        fill=tag_fill,
        outline=tag_out,
        width=2,
    )
    draw_centered_text(draw, W // 2, cy0 + 44, tag_txt, tag_f, tag_txt_col, shadow=False)

    # Big headline
    hl_col = lerp_color(card_bg_rgb, (255, 255, 255), card_vis) + (255,)
    desc_col = lerp_color(card_bg_rgb, (215, 226, 242), card_vis) + (255,)
    draw_centered_text(draw, W // 2, cy0 + 118, ts["title"], get_font(64, bold=True), hl_col)

    # Punchy description (wrap if needed, max ~20 chars fits cleanly at 36px!)
    desc_txt = ts["desc"]
    desc_f = get_font(36, bold=False)
    db = draw.textbbox((0, 0), desc_txt, font=desc_f)
    if (db[2] - db[0]) <= (W - 180):
        draw_centered_text(draw, W // 2, cy0 + 224, desc_txt, desc_f, desc_col, shadow=False)
    else:
        mid = len(desc_txt) // 2
        sp = desc_txt.find("，")
        if sp != -1 and 5 <= sp <= len(desc_txt) - 5:
            l1, l2 = desc_txt[: sp + 1], desc_txt[sp + 1 :]
        else:
            l1, l2 = desc_txt[:mid], desc_txt[mid:]
        draw_centered_text(draw, W // 2, cy0 + 212, l1, desc_f, desc_col, shadow=False)
        draw_centered_text(draw, W // 2, cy0 + 266, l2, desc_f, desc_col, shadow=False)

    # Bottom subtle watermark / caption
    draw_centered_text(draw, W // 2, 1835, "物理科普 · 史瓦西半径与万有引力平方反比定律", get_font(22, bold=False), lerp_color(st["bg"], (255, 255, 255), 0.38) + (255,), shadow=False)

    # Dead-silence dramatic blackout pulse (35.15s -> 35.60s)
    if st["in_silence"]:
        sil_p = (t - SILENCE_START) / (BLACKHOLE_T - SILENCE_START)
        dark_a = int(215 * sil_p)
        dark_layer = Image.new("RGBA", (W, H), (0, 0, 0, dark_a))
        img = Image.alpha_composite(img, dark_layer)

    return img.convert("RGB")

# ============================================================
# MAIN: SYNTH AUDIO + PIPE FRAMES DIRECTLY TO FFMPEG
# ============================================================
def main():
    print(f"[1/3] Synthesizing rhythmic audio ({DURATION}s)...", flush=True)
    synthesize_audio(TMP_WAV)

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    print(f"[2/3] Rendering {TOTAL_FRAMES} frames ({W}x{H} @ {FPS}fps) via {ffmpeg_exe}...", flush=True)

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-s", f"{W}x{H}",
        "-pix_fmt", "rgb24",
        "-r", str(FPS),
        "-i", "-",
        "-i", TMP_WAV,
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        OUT_MP4,
    ]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    try:
        for i in range(TOTAL_FRAMES):
            frame_img = render_frame(i)
            proc.stdin.write(frame_img.tobytes())
            if (i + 1) % 150 == 0 or i == TOTAL_FRAMES - 1:
                pct = (i + 1) / TOTAL_FRAMES * 100
                print(f"   Progress: {i + 1}/{TOTAL_FRAMES} ({pct:.1f}%)", flush=True)
    finally:
        proc.stdin.close()
        stderr_out = proc.stderr.read().decode("utf-8", errors="ignore")
        ret = proc.wait()

    if os.path.exists(TMP_WAV):
        os.remove(TMP_WAV)

    if ret != 0:
        print("FFmpeg ERROR:\n", stderr_out, file=sys.stderr)
        sys.exit(ret)

    size_mb = os.path.getsize(OUT_MP4) / (1024 * 1024)
    print(f"[3/3] DONE! Saved MP4: {OUT_MP4} ({size_mb:.2f} MB)", flush=True)

if __name__ == "__main__":
    main()
