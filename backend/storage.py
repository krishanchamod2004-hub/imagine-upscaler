import json
import time
from pathlib import Path
from backend.config import DATA_DIR, OUTPUT_DIR

SETTINGS_FILE = DATA_DIR / 'settings.json'
HISTORY_FILE = DATA_DIR / 'history.json'
VIDEO_HISTORY_FILE = DATA_DIR / 'video_history.json'

DEFAULT_SETTINGS = {
    'input_folder': '',
    'output_folder': str(OUTPUT_DIR),
    'mode': 'hybrid',           # 'hybrid' or 'cpu_only'
    'model': 'realesrgan-x4plus',
    'scale': 2,                 # 2 or 4
    'tile': 128,                # 0 (Auto), 64, 100, 128, 200, 256, 320, 400
    'gpu_id': 0,
    'quality': 95,              # 70 - 100
    'safe_metadata': True,
    'theme': 'light',
    'resource_profile': 'auto', # 'auto', 'ultra_low', 'low', 'balanced', 'performance'
    'low_resource_mode': False,
    'cpu_preference': 'balanced' # 'low', 'balanced', 'high'
}

def load_settings():
    if not SETTINGS_FILE.exists():
        save_settings(DEFAULT_SETTINGS)
        return dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
            saved = json.load(f)
            merged = dict(DEFAULT_SETTINGS)
            merged.update(saved)
            return merged
    except Exception as e:
        print(f"Error loading settings, returning defaults: {e}")
        return dict(DEFAULT_SETTINGS)

def save_settings(settings):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temp_file = SETTINGS_FILE.with_suffix('.tmp')
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(settings, f, indent=2)
        temp_file.replace(SETTINGS_FILE)
        return True
    except Exception as e:
        print(f"Error saving settings: {e}")
        return False

def reset_settings():
    save_settings(DEFAULT_SETTINGS)
    return dict(DEFAULT_SETTINGS)

def load_history():
    if not HISTORY_FILE.exists():
        return []
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading history: {e}")
        return []

def add_history_record(record):
    """
    record is a dict with keys:
    id, original_name, output_name, original_path, output_path,
    original_dims, output_dims, model, scale, mode,
    status ('success', 'failed', 'cancelled'), error_message,
    duration_seconds, output_size_bytes, timestamp
    """
    history = load_history()
    history.insert(0, record)
    # Keep last 500 records
    history = history[:500]
    try:
        temp_file = HISTORY_FILE.with_suffix('.tmp')
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=2)
        temp_file.replace(HISTORY_FILE)
    except Exception as e:
        print(f"Error saving history record: {e}")

def delete_history_record(record_id):
    history = load_history()
    filtered = [r for r in history if r.get('id') != record_id]
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(filtered, f, indent=2)
        return True
    except Exception as e:
        print(f"Error deleting history record: {e}")
        return False

def clear_history():
    try:
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f)
        return True
    except Exception as e:
        print(f"Error clearing history: {e}")
        return False

def get_statistics():
    history = load_history()
    total = len(history)
    success = sum(1 for r in history if r.get('status') == 'success')
    failed = sum(1 for r in history if r.get('status') == 'failed')
    total_output_bytes = sum(r.get('output_size_bytes', 0) for r in history if r.get('status') == 'success')
    
    return {
        'total_processed': total,
        'successful': success,
        'failed': failed,
        'total_output_bytes': total_output_bytes,
        'recent_activity': history[:10]
    }


def load_video_history():
    if not VIDEO_HISTORY_FILE.exists():
        return []
    try:
        with open(VIDEO_HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading video history: {e}")
        return []


def add_video_history_record(record):
    history = load_video_history()
    history.insert(0, record)
    history = history[:500]
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temp_file = VIDEO_HISTORY_FILE.with_suffix('.tmp')
        with open(temp_file, 'w', encoding='utf-8') as f:
            json.dump(history, f, indent=2)
        temp_file.replace(VIDEO_HISTORY_FILE)
    except Exception as e:
        print(f"Error saving video history record: {e}")


def delete_video_history_record(record_id):
    history = load_video_history()
    filtered = [r for r in history if r.get('id') != record_id]
    try:
        with open(VIDEO_HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(filtered, f, indent=2)
        return True
    except Exception as e:
        print(f"Error deleting video history record: {e}")
        return False


def clear_video_history():
    try:
        with open(VIDEO_HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f)
        return True
    except Exception as e:
        print(f"Error clearing video history: {e}")
        return False
