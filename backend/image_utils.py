from io import BytesIO
from pathlib import Path
from PIL import Image, ImageOps, ImageCms
from backend.config import SAFE_EXIF_TAGS, MIN_MEGAPIXELS, MAX_MEGAPIXELS, MAX_OUTPUT_BYTES

def safe_stock_exif(path):
    """
    Whitelist benign descriptive EXIF tags only; intentionally drop GPS, camera and history.
    Allowed tags: 270 (ImageDescription), 315 (Artist), 33432 (Copyright), 
                  40091 (XPTitle), 40092 (XPComment), 40093 (XPAuthor), 
                  40094 (XPKeywords), 40095 (XPSubject)
    The source file is never modified.
    """
    with Image.open(path) as original:
        exif = original.getexif()
        clean = Image.Exif()
        for tag in SAFE_EXIF_TAGS:
            value = exif.get(tag)
            if value is not None and isinstance(value, (str, bytes, int, tuple)):
                try:
                    clean[tag] = value
                except (TypeError, ValueError):
                    pass
        return clean.tobytes() if len(clean) else None


def safe_source(path):
    """
    Loads source image, normalizes orientation, cleans GPS, extracts ICC profile.
    Orientation is transposed into actual pixel data to prevent rotation issues in stock review.
    """
    with Image.open(path) as original:
        original.load()
        original_exif = original.getexif()
        exif_copy = Image.Exif()
        for tag, value in original_exif.items():
            # 274: orientation baked into pixels; 34853: GPSInfo tag
            if tag not in (274, 34853):
                try:
                    exif_copy[tag] = value
                except (ValueError, TypeError):
                    pass
        exif_bytes = exif_copy.tobytes() if len(exif_copy) else None
        icc = original.info.get('icc_profile')
        img = ImageOps.exif_transpose(original)
        if img.mode not in ('RGB', 'RGBA'):
            img = img.convert('RGBA' if 'A' in img.getbands() else 'RGB')
        img = img.copy()
    return img, exif_bytes, icc


def srgb_image(img, source_icc):
    """
    Convert source-profile pixels into sRGB.
    Flattens RGBA onto a clean white background.
    """
    if img.mode == 'RGBA':
        base = Image.new('RGB', img.size, (255, 255, 255))
        base.paste(img, mask=img.getchannel('A'))
        img = base
    elif img.mode != 'RGB':
        img = img.convert('RGB')
        
    if source_icc:
        try:
            src = ImageCms.ImageCmsProfile(BytesIO(source_icc))
            dst = ImageCms.createProfile('sRGB')
            img = ImageCms.profileToProfile(img, src, dst, outputMode='RGB')
        except Exception:
            pass
    return img


def srgb_profile_bytes():
    """
    Returns standard sRGB ICC profile bytes to embed into output JPEG.
    """
    try:
        return ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    except Exception:
        return None


def validate_jpg(path, expected_size):
    """
    Validates output JPEG:
    1. Must be valid JPEG format.
    2. Must match exact expected (width, height) pixel dimensions.
    3. File size must not exceed 45MB.
    4. Resolution must be between 4 Megapixels and 100 Megapixels.
    """
    path = Path(path)
    with Image.open(path) as test:
        test.load()
        if test.format != 'JPEG':
            raise ValueError(f"Output validation failed: format is {test.format}, expected JPEG.")
        if test.size != expected_size:
            raise ValueError(f"Output dimensions mismatch: got {test.size}, expected {expected_size}.")
            
    file_bytes = path.stat().st_size
    if file_bytes > MAX_OUTPUT_BYTES:
        mb = file_bytes / (1024 * 1024)
        raise ValueError(f"Output size ({mb:.1f} MB) exceeds Adobe Stock 45MB limit; adjust JPEG quality or dimensions.")
        
    mp = expected_size[0] * expected_size[1]
    if mp < MIN_MEGAPIXELS:
        raise ValueError(f"Output resolution ({mp/1_000_000:.2f} MP) is below Adobe Stock minimum of 4 Megapixels.")
    if mp > MAX_MEGAPIXELS:
        raise ValueError(f"Output resolution ({mp/1_000_000:.2f} MP) exceeds maximum of 100 Megapixels.")


def get_image_info(path):
    """
    Returns metadata and dimensions of an image for workspace preview.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Image not found: {path}")
        
    with Image.open(path) as img:
        w, h = img.size
        format_name = img.format or path.suffix.upper().lstrip('.')
        mode = img.mode
        
    size_bytes = path.stat().st_size
    mp = (w * h) / 1_000_000.0
    
    return {
        'path': str(path),
        'filename': path.name,
        'width': w,
        'height': h,
        'megapixels': round(mp, 2),
        'size_bytes': size_bytes,
        'size_formatted': format_file_size(size_bytes),
        'format': format_name,
        'mode': mode
    }


def format_file_size(bytes_val):
    if bytes_val < 1024:
        return f"{bytes_val} B"
    elif bytes_val < 1024 * 1024:
        return f"{bytes_val / 1024:.1f} KB"
    else:
        return f"{bytes_val / (1024 * 1024):.2f} MB"
