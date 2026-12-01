"""滑块行为验证码内核（移植自 aj-captcha 的 Java 实现）。

协议与 aj-captcha 前端组件保持一致：
  1) get    —— 返回底图 / 滑块 base64、token、secretKey；随机坐标存内存缓存
  2) check  —— 前端拖动后提交 AES(pointJson, secretKey)，与坐标比对，通过后签发
              captchaVerification = AES(token---pointJson, secretKey) 并存二次校验缓存
  3) verify —— 业务接口随表单提交 captchaVerification，校验后一次性消费

算法要点：
  - AES/ECB/PKCS5Padding，密钥为每次 get 随机生成的 16 位字符串
  - 抠图：模板 alpha>0 的像素从底图拷贝，底图对应区域模糊压暗并加 2px 白描边 + 外侧暗影，缺口清晰可辨
  - 缓存：进程内字典 + 过期时间，验证码与二次校验均一次性消费

本模块不依赖 Flask，便于单独测试；路由层在 core/modules/system/captcha.py。
"""
from __future__ import annotations

import base64
import glob
import io
import json
import os
import random
import secrets
import string
import threading
import time
from typing import Any

from PIL import Image, ImageChops, ImageFilter
from Crypto.Cipher import AES

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "captcha")
ORIGINAL_DIR = os.path.join(ASSETS_DIR, "original")
SLIDING_DIR = os.path.join(ASSETS_DIR, "sliding")

# 与 Java AbstractCaptchaService 常量一致
CAPTCHA_TTL = 2 * 60          # 验证码坐标有效期（秒）
SECOND_TTL = 3 * 60           # 二次校验凭证有效期（秒）
SLIP_OFFSET = 5               # 坐标容差（像素）
AES_KEY_LENGTH = 16

# 应答码（RepCodeEnum）
REP_SUCCESS = "0000"
REP_INVALID = "6110"          # 验证码已失效
REP_COORD_ERROR = "6111"      # 验证失败
REP_GET_ERROR = "6112"        # 获取验证码失败
REP_BASEMAP_NULL = "6113"     # 底图未初始化

_IMAGES_LOCK = threading.Lock()
_ORIGINAL_IMAGES: list[str] = []
_SLIDING_IMAGES: list[str] = []


def _load_images() -> tuple[list[str], list[str]]:
    global _ORIGINAL_IMAGES, _SLIDING_IMAGES
    with _IMAGES_LOCK:
        if not _ORIGINAL_IMAGES:
            _ORIGINAL_IMAGES = sorted(glob.glob(os.path.join(ORIGINAL_DIR, "*.png")))
        if not _SLIDING_IMAGES:
            _SLIDING_IMAGES = sorted(glob.glob(os.path.join(SLIDING_DIR, "*.png")))
    return _ORIGINAL_IMAGES, _SLIDING_IMAGES


# ---------------- AES/ECB/PKCS5Padding ----------------

def _pkcs7_pad(data: bytes) -> bytes:
    pad = 16 - len(data) % 16
    return data + bytes([pad]) * pad


def _pkcs7_unpad(data: bytes) -> bytes:
    if not data or len(data) % 16:
        raise ValueError("密文长度非法")
    pad = data[-1]
    if not 1 <= pad <= 16 or data[-pad:] != bytes([pad]) * pad:
        raise ValueError("填充非法")
    return data[:-pad]


def aes_encrypt(content: str, key: str) -> str:
    """AES/ECB/PKCS5Padding 加密，返回 base64（与 Java/CryptoJS 互通）。"""
    if not key:
        return content
    cipher = AES.new(key.encode("utf-8"), AES.MODE_ECB)
    encrypted = cipher.encrypt(_pkcs7_pad(content.encode("utf-8")))
    return base64.b64encode(encrypted).decode("ascii")


def aes_decrypt(content: str, key: str) -> str:
    if not key:
        return content
    if not content:
        raise ValueError("密文为空")
    cipher = AES.new(key.encode("utf-8"), AES.MODE_ECB)
    decrypted = cipher.decrypt(base64.b64decode(content))
    return _pkcs7_unpad(decrypted).decode("utf-8")


def random_key() -> str:
    return "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(AES_KEY_LENGTH))


# ---------------- 内存缓存（带过期 + 一次性消费） ----------------

class _TTLCache:
    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def set(self, key: str, value: str, ttl: int) -> None:
        with self._lock:
            self._data[key] = (value, time.time() + ttl)
            self._evict()

    def exists(self, key: str) -> bool:
        with self._lock:
            item = self._data.get(key)
            if not item:
                return False
            if item[1] < time.time():
                self._data.pop(key, None)
                return False
            return True

    def get(self, key: str) -> str | None:
        with self._lock:
            item = self._data.get(key)
            if not item:
                return None
            if item[1] < time.time():
                self._data.pop(key, None)
                return None
            return item[0]

    def pop(self, key: str) -> str | None:
        with self._lock:
            item = self._data.pop(key, None)
            return item[0] if item and item[1] >= time.time() else None

    def _evict(self) -> None:
        now = time.time()
        expired = [k for k, item in self._data.items() if item[1] < now]
        for k in expired:
            self._data.pop(k, None)
        # 简单上限，防止长期运行内存增长
        if len(self._data) > 5000:
            for k in sorted(self._data, key=lambda k: self._data[k][1])[:1000]:
                self._data.pop(k, None)


_CACHE = _TTLCache()


def _captcha_key(token: str) -> str:
    return f"RUNNING:CAPTCHA:{token}"


def _second_key(value: str) -> str:
    return f"RUNNING:CAPTCHA:second-{value}"


# ---------------- 图像处理 ----------------

def _image_to_base64(image: Image.Image) -> str:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _base64_to_image(value: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(value))).convert("RGBA")


def _cut_by_template(
    original: Image.Image, template: Image.Image, x: int, y: int,
    *, blur: bool = True, outline: bool = True,
) -> tuple[Image.Image, Image.Image]:
    """按模板抠出滑块图，并在底图上留下清晰可辨的缺口。

    返回 (滑块图, 处理后的底图)：底图必须是新返回的图像，不能只改内部副本，
    否则接口下发的仍是未挖洞的原图，用户看不到目标位置。

    与 aj-captcha 官方效果一致：缺口内部仅做 3x3 模糊，边缘描 1px 白线；
    不做暗化、不加外阴影，滑块图也只描同样粗细的白线。
    """
    src = original.convert("RGBA")
    tpl = template.convert("RGBA")
    tw, th = tpl.size

    # 模板 alpha 作为形状掩膜（抗锯齿边缘按不透明处理，保证拼图块完整）
    mask = tpl.getchannel("A").point(lambda v: 255 if v > 0 else 0)

    # 1) 滑块图：从原图对应区域抠出同一块像素
    region = src.crop((x, y, x + tw, y + th))
    jig = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    jig.paste(region, (0, 0), mask)
    if outline:
        # 只取掩膜外侧一圈 = 严格的 1px 白描边（此前内外各 1px 合计 2px，偏粗）
        jig_edge = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(3)), mask)
        jig.paste((255, 255, 255, 255), (0, 0), jig_edge)

    # 2) 底图缺口：仅做 3x3 模糊，保留原图内容，不做暗化/阴影
    hole = Image.new("L", src.size, 0)
    hole.paste(mask, (x, y))
    if blur:
        blurred = src.filter(ImageFilter.GaussianBlur(radius=0.8))
        src.paste(blurred, (0, 0), hole)

    if outline:
        # 同样只取外侧 1px，避免缺口描边呈现双线
        border = ImageChops.subtract(hole.filter(ImageFilter.MaxFilter(3)), hole)
        src.paste((255, 255, 255, 255), (0, 0), border)

    return jig, src


def _generate_point(original_w: int, original_h: int, jig_w: int, jig_h: int) -> dict[str, Any]:
    """随机拼图坐标：x 从 100 起到图宽-滑块宽-100，y 从 5 起。"""
    wd = original_w - jig_w
    hd = original_h - jig_h
    x = 5 if wd <= 0 else random.randint(100, max(100, original_w - jig_w - 100))
    y = 5 if hd <= 0 else random.randint(5, max(5, original_h - jig_h))
    return {"x": x, "y": y, "secretKey": random_key()}


# ---------------- 对外三段式接口 ----------------

def get_captcha() -> dict[str, Any]:
    """生成验证码：返回 {repCode, repData}，repData 含两张 base64 图与 token/secretKey。"""
    originals, sliders = _load_images()
    if not originals or not sliders:
        return {"repCode": REP_BASEMAP_NULL, "repMsg": "底图未初始化，请检查 backend/assets/captcha 目录"}

    try:
        original_path = random.choice(originals)
        slider_path = random.choice(sliders)
        original = Image.open(original_path).convert("RGB")
        template = Image.open(slider_path).convert("RGBA")

        point = _generate_point(original.width, original.height, template.width, template.height)
        jigsaw, masked = _cut_by_template(original, template, point["x"], point["y"])

        token = secrets.token_hex(16)
        data = {
            "originalImageBase64": _image_to_base64(masked),
            "jigsawImageBase64": _image_to_base64(jigsaw),
            "token": token,
            "secretKey": point["secretKey"],
        }
        _CACHE.set(_captcha_key(token), json.dumps(point), CAPTCHA_TTL)
        return {"repCode": REP_SUCCESS, "repData": data}
    except Exception as exc:  # noqa: BLE001
        return {"repCode": REP_GET_ERROR, "repMsg": f"获取验证码失败：{exc}"}


def check_captcha(token: str, point_json: str) -> dict[str, Any]:
    """校验滑块坐标；通过后返回 captchaVerification 供业务接口二次校验。"""
    if not token or not point_json:
        return {"repCode": REP_INVALID, "repMsg": "验证码参数不完整"}

    stored = _CACHE.pop(_captcha_key(token))  # 一次性消费
    if not stored:
        return {"repCode": REP_INVALID, "repMsg": "验证码已失效，请重新获取"}

    try:
        point = json.loads(stored)
        key = point.get("secretKey") or ""
        decrypted = aes_decrypt(point_json, key)
        user_point = json.loads(decrypted)
        ux, uy = int(user_point["x"]), int(user_point["y"])
    except Exception:  # noqa: BLE001
        return {"repCode": REP_COORD_ERROR, "repMsg": "验证码坐标解析失败"}

    if abs(point["x"] - ux) > SLIP_OFFSET or point["y"] != uy:
        return {"repCode": REP_COORD_ERROR, "repMsg": "验证失败"}

    verification = aes_encrypt(f"{token}---{json.dumps({'x': ux, 'y': uy})}", key)
    _CACHE.set(_second_key(verification), token, SECOND_TTL)
    return {"repCode": REP_SUCCESS, "repData": {"result": True, "captchaVerification": verification}}


def verify_captcha(captcha_verification: str) -> dict[str, Any]:
    """业务接口二次校验：一次性消费凭证。"""
    if not captcha_verification:
        return {"repCode": REP_INVALID, "repMsg": "缺少验证码校验参数"}
    token = _CACHE.pop(_second_key(captcha_verification))
    if not token:
        return {"repCode": REP_INVALID, "repMsg": "验证码已失效，请重新验证"}
    return {"repCode": REP_SUCCESS, "repMsg": "验证通过"}
