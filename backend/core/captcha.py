"""行为验证码内核（移植自 aj-captcha 的 Java 实现）。

支持两种题型，通过 get/check 的 captchaType 切换：
  - blockPuzzle：滑块拼图，返回底图 + 滑块图
  - clickWord  ：文字点选，返回单张底图 + wordList，用户按序点击 3 个字

协议与 aj-captcha 前端组件保持一致：
  1) get    —— 返回图片 base64、token、secretKey；随机坐标存内存缓存
  2) check  —— 前端提交 AES(pointJson, secretKey)，与坐标比对，通过后签发
              captchaVerification = AES(token---pointJson, secretKey) 并存二次校验缓存
  3) verify —— 业务接口随表单提交 captchaVerification，校验后一次性消费

算法要点：
  - AES/ECB/PKCS5Padding，密钥为每次 get 随机生成的 16 位字符串
  - 滑块：模板 alpha>0 的像素从底图拷贝，底图留 3x3 模糊 + 1px 白描边缺口
  - 点选：310x155 底图上随机画 4 个汉字，剔除 1 个，用户按序点击剩余 3 个；
    校验真值取旋转后字形可见中心（不能用贴图锚点，否则会超出容差），
    坐标容差 x/y 各 ±25px（与 Java HAN_ZI_SIZE 一致），顺序敏感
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

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from Crypto.Cipher import AES

ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "captcha")
ORIGINAL_DIR = os.path.join(ASSETS_DIR, "original")
SLIDING_DIR = os.path.join(ASSETS_DIR, "sliding")
CLICK_WORD_DIR = os.path.join(ASSETS_DIR, "click_word")
CLICK_FONT_PATH = os.path.join(ASSETS_DIR, "fonts", "WenQuanZhengHei.ttf")

# 与 Java AbstractCaptchaService 常量一致
CAPTCHA_TTL = 2 * 60          # 验证码坐标有效期（秒）
SECOND_TTL = 3 * 60           # 二次校验凭证有效期（秒）
SLIP_OFFSET = 5               # 滑块 x 坐标容差（像素）
AES_KEY_LENGTH = 16

CAPTCHA_TYPE_SLIDE = "blockPuzzle"
CAPTCHA_TYPE_CLICK = "clickWord"

# 点选题型常量：与 aj-captcha 前端（checkNum=3、310x155、HAN_ZI_SIZE=25）保持一致
CLICK_IMAGE_WIDTH = 310
CLICK_IMAGE_HEIGHT = 155
CLICK_FONT_SIZE = 25
CLICK_HAN_ZI_SIZE = 25
CLICK_WORD_TOTAL = 4
CLICK_WORD_COUNT = 3
CLICK_WATERMARK = "我的水印"

# aj-captcha ClickWordCaptchaServiceImpl.HAN_ZI（487 个常用汉字）
HAN_ZI = (
    "的一了是我不在人们有来他这上着个地到大里说就去子得也和那要下看天时过出小么起你都把好还多没为又可家学只以主会样年想生同老中十从自面前头道它后然走很像见两用她国动进成回什边作对开而己些现山民候经发工向事命给长水几义三声于高手知理眼志点心战二问但身方实吃做叫当住听革打呢真全才四已所敌之最光产情路分总条白话东席次亲如被花口放儿常气五第使写军吧文运再果怎定许快明行因别飞外树物活部门无往船望新带队先力完却站代员机更九您每风级跟笑啊孩万少直意夜比阶连车重便斗马哪化太指变社似士者干石满日决百原拿群究各六本思解立河村八难早论吗根共让相研今其书坐接应关信觉步反处记将千找争领或师结块跑谁草越字加脚紧爱等习阵怕月青半火法题建赶位唱海七女任件感准张团屋离色脸片科倒睛利世刚且由送切星导晚表够整认响雪流未场该并底深刻平伟忙提确近亮轻讲农古黑告界拉名呀土清阳照办史改历转画造嘴此治北必服雨穿内识验传业菜爬睡兴形量咱观苦体众通冲合破友度术饭公旁房极南枪读沙岁线野坚空收算至政城劳落钱特围弟胜教热展包歌类渐强数乡呼性音答哥际旧神座章帮啦受系令跳非何牛取入岸敢掉忽种装顶急林停息句区衣般报叶压慢叔背细"
)

# 应答码（RepCodeEnum）
REP_SUCCESS = "0000"
REP_INVALID = "6110"          # 验证码已失效
REP_COORD_ERROR = "6111"      # 验证失败
REP_GET_ERROR = "6112"        # 获取验证码失败
REP_BASEMAP_NULL = "6113"     # 底图未初始化

_IMAGES_LOCK = threading.Lock()
_ORIGINAL_IMAGES: list[str] = []
_SLIDING_IMAGES: list[str] = []
_CLICK_IMAGES: list[str] = []


def _load_images() -> tuple[list[str], list[str]]:
    global _ORIGINAL_IMAGES, _SLIDING_IMAGES
    with _IMAGES_LOCK:
        if not _ORIGINAL_IMAGES:
            _ORIGINAL_IMAGES = sorted(glob.glob(os.path.join(ORIGINAL_DIR, "*.png")))
        if not _SLIDING_IMAGES:
            _SLIDING_IMAGES = sorted(glob.glob(os.path.join(SLIDING_DIR, "*.png")))
    return _ORIGINAL_IMAGES, _SLIDING_IMAGES


def _load_click_images() -> list[str]:
    global _CLICK_IMAGES
    with _IMAGES_LOCK:
        if not _CLICK_IMAGES:
            # aj-captcha 默认只加载 1.png~6.png，这里按文件名排序后全量加载
            _CLICK_IMAGES = sorted(glob.glob(os.path.join(CLICK_WORD_DIR, "*.png")))
    return _CLICK_IMAGES


def normalize_type(value: str | None) -> str:
    """把前端传来的题型归一化为 blockPuzzle / clickWord。"""
    normalized = str(value or "").strip().lower().replace("_", "").replace("-", "")
    if normalized in ("clickword", "textclick", "point", "pointselect"):
        return CAPTCHA_TYPE_CLICK
    return CAPTCHA_TYPE_SLIDE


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


# ---------------- 文字点选 ----------------

def _random_word_point(width: int, height: int, word_index: int, word_count: int) -> tuple[int, int]:
    """复刻 Java randomWordPoint：按槽位均分 x，避免文字重叠；y 留出上下边距。"""
    avg_width = width // (word_count + 1)
    half = CLICK_HAN_ZI_SIZE // 2
    if avg_width < half:
        x = random.randrange(1 + half, width)
    elif word_index == 0:
        x = random.randrange(1 + half, avg_width * (word_index + 1) - half)
    else:
        x = random.randrange(avg_width * word_index + half, avg_width * (word_index + 1) - half)
    y = random.randrange(CLICK_HAN_ZI_SIZE, height - CLICK_HAN_ZI_SIZE)
    return x, y


def _draw_rotated_word(
    image: Image.Image, word: str, x: int, y: int, font: ImageFont.FreeTypeFont,
) -> tuple[int, int]:
    """把单个汉字随机旋转后画到 (x, y) 附近，返回字形可见中心坐标。

    旋转后 tile 尺寸会放大（最多 ~72px），字形中心相对贴图锚点可能右移 26~35px，
    超过 ±25px 校验容差。因此校验真值必须取字形中心，不能用贴图锚点，
    否则用户明明点中了字仍会判失败。
    """
    tile = Image.new("RGBA", (CLICK_FONT_SIZE * 2, CLICK_FONT_SIZE * 2), (0, 0, 0, 0))
    draw = ImageDraw.Draw(tile)
    color = (random.randint(1, 255), random.randint(1, 255), random.randint(1, 255), 255)
    draw.text((2, 0), word, font=font, fill=color)
    resample = getattr(getattr(Image, "Resampling", Image), "BICUBIC")
    rotated = tile.rotate(random.randint(-45, 45), resample=resample, expand=True)
    # Java drawString 的 (x, y) 是基线起点；Pillow paste 是左上角，上移一个字号对齐
    paste_y = y - CLICK_FONT_SIZE
    image.paste(rotated, (x, paste_y), rotated)
    bbox = rotated.getchannel("A").getbbox()
    if not bbox:
        return x + CLICK_HAN_ZI_SIZE // 2, paste_y + CLICK_HAN_ZI_SIZE // 2
    cx = x + (bbox[0] + bbox[2]) // 2
    cy = paste_y + (bbox[1] + bbox[3]) // 2
    return max(0, min(cx, CLICK_IMAGE_WIDTH - 1)), max(0, min(cy, CLICK_IMAGE_HEIGHT - 1))


def _draw_watermark(image: Image.Image) -> None:
    """白色水印，位置与 aj-captcha 一致（右下角）。"""
    font = ImageFont.truetype(CLICK_FONT_PATH, 14)
    draw = ImageDraw.Draw(image)
    box = draw.textbbox((0, 0), CLICK_WATERMARK, font=font)
    draw.text(
        (CLICK_IMAGE_WIDTH - (box[2] - box[0]), CLICK_IMAGE_HEIGHT - 5),
        CLICK_WATERMARK, font=font, fill=(255, 255, 255, 255),
    )


def _generate_click_word_captcha() -> dict[str, Any]:
    """生成点选验证码：单图 + wordList，缓存真值坐标供 check 使用。"""
    images = _load_click_images()
    if not images:
        return {"repCode": REP_BASEMAP_NULL, "repMsg": "点选底图未初始化，请检查 backend/assets/captcha/click_word 目录"}
    if not os.path.isfile(CLICK_FONT_PATH):
        return {"repCode": REP_GET_ERROR, "repMsg": "点选字体缺失，请检查 backend/assets/captcha/fonts 目录"}

    try:
        image = Image.open(random.choice(images)).convert("RGBA")
        if image.size != (CLICK_IMAGE_WIDTH, CLICK_IMAGE_HEIGHT):
            image = image.resize((CLICK_IMAGE_WIDTH, CLICK_IMAGE_HEIGHT))

        words = random.sample(HAN_ZI, CLICK_WORD_TOTAL)
        # 与 Java 行为一致：随机剔除 1 个画在图上但不返回的字（最后一个字不会被剔除）
        skipped = random.randint(1, CLICK_WORD_TOTAL - 1) - 1
        key = random_key()
        font = ImageFont.truetype(CLICK_FONT_PATH, CLICK_FONT_SIZE)
        points: list[dict[str, Any]] = []
        word_list: list[str] = []
        for index, word in enumerate(words):
            x, y = _random_word_point(CLICK_IMAGE_WIDTH, CLICK_IMAGE_HEIGHT, index, CLICK_WORD_TOTAL)
            cx, cy = _draw_rotated_word(image, word, x, y, font)
            if index != skipped:
                word_list.append(word)
                # 存字形可见中心：用户点字时提交的就是中心附近坐标，旧锚点会超容差
                points.append({"x": cx, "y": cy, "secretKey": key})
        _draw_watermark(image)

        token = secrets.token_hex(16)
        data = {
            "originalImageBase64": _image_to_base64(image),
            "wordList": word_list,
            "token": token,
            "secretKey": key,
        }
        _CACHE.set(
            _captcha_key(token),
            json.dumps({"type": CAPTCHA_TYPE_CLICK, "points": points}),
            CAPTCHA_TTL,
        )
        return {"repCode": REP_SUCCESS, "repData": data}
    except Exception as exc:  # noqa: BLE001
        return {"repCode": REP_GET_ERROR, "repMsg": f"获取点选验证码失败：{exc}"}


def _check_click_word(
    token: str, point_json: str, stored: dict[str, Any],
) -> dict[str, Any]:
    """按序逐点比对，容差 ±25px；通过后签发二次校验凭证。"""
    points = stored.get("points") or []
    if not points:
        return {"repCode": REP_INVALID, "repMsg": "验证码数据异常，请重新获取"}

    key = points[0].get("secretKey") or ""
    try:
        submitted = json.loads(aes_decrypt(point_json, key))
    except Exception:  # noqa: BLE001
        return {"repCode": REP_COORD_ERROR, "repMsg": "验证码坐标解析失败"}

    if not isinstance(submitted, list) or len(submitted) != len(points):
        return {"repCode": REP_COORD_ERROR, "repMsg": "请依次点击全部文字"}

    normalized: list[dict[str, int]] = []
    for expected, got in zip(points, submitted):
        if not isinstance(got, dict) or "x" not in got or "y" not in got:
            return {"repCode": REP_COORD_ERROR, "repMsg": "验证失败"}
        try:
            gx, gy = int(got["x"]), int(got["y"])
        except (TypeError, ValueError):
            return {"repCode": REP_COORD_ERROR, "repMsg": "验证失败"}
        if (abs(int(expected["x"]) - gx) > CLICK_HAN_ZI_SIZE
                or abs(int(expected["y"]) - gy) > CLICK_HAN_ZI_SIZE):
            return {"repCode": REP_COORD_ERROR, "repMsg": "验证失败"}
        normalized.append({"x": gx, "y": gy})

    # 与 CryptoJS JSON.stringify([{x,y},...]) 保持逐字节一致，前端可自行算出同一凭证
    canonical = json.dumps(normalized, separators=(",", ":"))
    verification = aes_encrypt(f"{token}---{canonical}", key)
    _CACHE.set(_second_key(verification), token, SECOND_TTL)
    return {
        "repCode": REP_SUCCESS,
        "repData": {"result": True, "captchaVerification": verification},
    }


# ---------------- 对外三段式接口 ----------------

def _generate_slide_captcha() -> dict[str, Any]:
    """滑块拼图：返回底图 + 滑块 base64。"""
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


def get_captcha(captcha_type: str | None = None) -> dict[str, Any]:
    """按题型生成验证码，默认滑块。"""
    if normalize_type(captcha_type) == CAPTCHA_TYPE_CLICK:
        return _generate_click_word_captcha()
    return _generate_slide_captcha()


def check_captcha(token: str, point_json: str, captcha_type: str | None = None) -> dict[str, Any]:
    """校验坐标；通过后返回 captchaVerification 供业务接口二次校验。"""
    if not token or not point_json:
        return {"repCode": REP_INVALID, "repMsg": "验证码参数不完整"}

    stored = _CACHE.pop(_captcha_key(token))  # 一次性消费
    if not stored:
        return {"repCode": REP_INVALID, "repMsg": "验证码已失效，请重新获取"}

    try:
        payload = json.loads(stored)
    except Exception:  # noqa: BLE001
        return {"repCode": REP_INVALID, "repMsg": "验证码数据异常，请重新获取"}

    if isinstance(payload, dict) and (
        payload.get("type") == CAPTCHA_TYPE_CLICK
        or (not payload.get("type") and "points" in payload)
    ):
        return _check_click_word(token, point_json, payload)

    # 滑块（含历史缓存格式）
    point = payload
    try:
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
