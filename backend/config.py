import sys
from pathlib import Path

# Base application directory
if getattr(sys, 'frozen', False):
    APP_DIR = Path(sys.executable).resolve().parent
    INTERNAL_DIR = Path(sys._MEIPASS).resolve()
else:
    APP_DIR = Path(__file__).resolve().parent.parent
    INTERNAL_DIR = APP_DIR

# Engine binary and models directory
ENGINE_PATH = APP_DIR / 'realesrgan-ncnn-vulkan.exe'
if not ENGINE_PATH.exists() and (INTERNAL_DIR / 'realesrgan-ncnn-vulkan.exe').exists():
    ENGINE_PATH = INTERNAL_DIR / 'realesrgan-ncnn-vulkan.exe'

MODELS_DIR = APP_DIR / 'models'
if not MODELS_DIR.exists() and (INTERNAL_DIR / 'models').exists():
    MODELS_DIR = INTERNAL_DIR / 'models'

OUTPUT_DIR = APP_DIR / 'output'
DATA_DIR = APP_DIR / 'app_data'

# Ensure directories exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Supported image & video formats
SUPPORTED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.tif', '.tiff'}
SUPPORTED_VIDEO_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.avi', '.webm', '.wmv', '.m4v'}

# Supported AI models
SUPPORTED_MODELS = [
    {
        'id': 'realesrgan-x4plus',
        'name': 'RealESRGAN x4plus',
        'description': 'Universal model for real-world photos, general scenes, and high-detail video frames.',
        'scale': 4,
        'type': 'general'
    },
    {
        'id': 'realesrnet-x4plus',
        'name': 'RealESRNet x4plus',
        'description': 'Alternative network with smoother reconstruction, ideal for text, line-art, and clean footage.',
        'scale': 4,
        'type': 'general'
    },
    {
        'id': 'realesrgan-x4plus-anime',
        'name': 'RealESRGAN anime',
        'description': 'Optimized specifically for illustrations, anime, manga, and digital 2D art.',
        'scale': 4,
        'type': 'anime'
    },
    {
        'id': 'realesr-animevideov3',
        'name': 'RealESR AnimeVideo v3',
        'description': 'Fast, compact temporal-friendly model built specifically for anime and animated video upscaling.',
        'scale': 4,
        'type': 'video_anime'
    }
]

# Validation limits per Adobe Stock requirements
MIN_MEGAPIXELS = 4_000_000
MAX_MEGAPIXELS = 100_000_000
MAX_OUTPUT_BYTES = 45 * 1024 * 1024  # 45 MB

# Allowed benign EXIF tags in Safe Metadata mode
# 270: ImageDescription, 315: Artist, 33432: Copyright
# 40091: XPTitle, 40092: XPComment, 40093: XPAuthor, 40094: XPKeywords, 40095: XPSubject
SAFE_EXIF_TAGS = {270, 315, 33432, 40091, 40092, 40093, 40094, 40095}
