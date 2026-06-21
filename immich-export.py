#!/usr/bin/env python3
import os
import sys
import json
import ssl
import shutil
import logging
import time
from datetime import datetime
import urllib.request
import urllib.error

# Setup basic logging to stdout first
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("immich-export")

def load_config():
    # Allow config file path as command line argument
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
    else:
        # Default to config.json in the same directory as the script
        script_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(script_dir, "config.json")

    if not os.path.exists(config_path):
        logger.error(f"Configuration file not found: {config_path}")
        logger.error("Please create a 'config.json' file. See 'config.json.example' for structure.")
        sys.exit(1)

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        return config, config_path
    except Exception as e:
        logger.error(f"Failed to parse config file: {e}")
        sys.exit(1)

def setup_file_logging(log_file_path):
    if not log_file_path:
        return
    
    try:
        # Ensure log directory exists
        log_dir = os.path.dirname(log_file_path)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
            
        file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s"))
        logger.addHandler(file_handler)
        logger.info(f"Log file initialized at: {log_file_path}")
    except Exception as e:
        logger.warning(f"Could not initialize log file handler: {e}")

def make_api_request(url, method="GET", headers=None, payload=None, ssl_context=None, timeout=30):
    if headers is None:
        headers = {}
    
    data_bytes = None
    if payload is not None:
        data_bytes = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    
    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req, context=ssl_context, timeout=timeout) as response:
            return response.read(), response.status, response.headers
    except urllib.error.HTTPError as e:
        # Read error body if available
        try:
            err_body = e.read().decode("utf-8", errors="ignore")
        except Exception:
            err_body = ""
        raise urllib.error.HTTPError(e.url, e.code, f"{e.reason} (Body: {err_body})", e.hdrs, e.fp)

def get_assets_from_response(data):
    if isinstance(data, list):
        return data
    elif isinstance(data, dict):
        if "assets" in data and isinstance(data["assets"], dict) and "items" in data["assets"]:
            return data["assets"]["items"]
        elif "items" in data and isinstance(data["items"], list):
            return data["items"]
    return []

def list_assets_generator(base_url, api_key, ssl_context):
    """
    Generator that fetches assets page-by-page.
    Attempts GET /assets first (standard in most versions),
    and falls back to POST /search/metadata if GET returns 404/405/etc.
    """
    headers = {
        "x-api-key": api_key,
        "Accept": "application/json"
    }

    # Try GET /api/assets first
    skip = 0
    take = 1000
    use_get_route = True
    
    while True:
        if use_get_route:
            url = f"{base_url}/assets?take={take}&skip={skip}"
            logger.debug(f"Fetching assets via GET: skip={skip}, take={take}")
            try:
                resp_bytes, _, _ = make_api_request(url, method="GET", headers=headers, ssl_context=ssl_context)
                data = json.loads(resp_bytes.decode("utf-8"))
                assets = get_assets_from_response(data)
                
                if not assets:
                    break
                
                for asset in assets:
                    yield asset
                    
                if len(assets) < take:
                    break
                skip += len(assets)
                continue
            except urllib.error.HTTPError as e:
                if e.code in (404, 405):
                    logger.info("GET /assets route not available or method not allowed. Falling back to POST /search/metadata...")
                    use_get_route = False
                    # Proceed to route B fallback
                else:
                    raise e
            except Exception as e:
                raise e

        # Fallback Route B: POST /api/search/metadata
        page = 1
        size = 1000
        while True:
            url = f"{base_url}/search/metadata"
            payload = {
                "page": page,
                "size": size,
                "withExif": True
            }
            logger.debug(f"Fetching assets via POST search/metadata: page={page}")
            resp_bytes, _, _ = make_api_request(url, method="POST", headers=headers, payload=payload, ssl_context=ssl_context)
            data = json.loads(resp_bytes.decode("utf-8"))
            assets = get_assets_from_response(data)
            
            if not assets:
                break
                
            for asset in assets:
                yield asset
                
            if len(assets) < size:
                break
            page += 1
        break

def get_year_month(asset):
    # Retrieve capture date, fallback to upload date
    date_str = asset.get("fileCreatedAt") or asset.get("createdAt")
    if not date_str:
        now = datetime.now()
        return f"{now.year:04d}", f"{now.month:02d}"
    
    try:
        # Standard ISO format parsing (e.g., 2024-06-21T17:15:53Z)
        year = date_str[:4]
        month = date_str[5:7]
        if year.isdigit() and month.isdigit():
            return year, month
    except Exception:
        pass
        
    now = datetime.now()
    return f"{now.year:04d}", f"{now.month:02d}"

def get_clean_filename(asset):
    filename = asset.get("originalFileName")
    if not filename:
        asset_id = asset.get("id", "unknown")
        mime = asset.get("originalMimeType", "")
        ext = ".jpg"
        if "png" in mime:
            ext = ".png"
        elif "gif" in mime:
            ext = ".gif"
        elif "video/mp4" in mime or "mp4" in mime:
            ext = ".mp4"
        elif "quicktime" in mime or "mov" in mime:
            ext = ".mov"
        filename = f"{asset_id}{ext}"
    return filename

def parse_iso_to_timestamp(date_str):
    if not date_str:
        return None
    if date_str.endswith("Z"):
        date_str = date_str[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(date_str)
        return dt.timestamp()
    except Exception:
        return None

def download_asset(base_url, api_key, asset_id, target_path, ssl_context):
    url = f"{base_url}/assets/{asset_id}/original"
    headers = {
        "x-api-key": api_key,
        "Accept": "application/octet-stream"
    }
    
    # Ensure folder structure exists
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    temp_path = target_path + ".tmp"
    
    req = urllib.request.Request(url, headers=headers, method="GET")
    
    try:
        with urllib.request.urlopen(req, context=ssl_context, timeout=60) as response:
            with open(temp_path, "wb") as out_file:
                shutil.copyfileobj(response, out_file)
        
        # Atomically rename to completed path
        os.replace(temp_path, target_path)
        return True
    except Exception as e:
        logger.error(f"Error downloading asset {asset_id}: {e}")
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
        return False

def prune_deleted_files(user_dir, expected_files):
    if not os.path.exists(user_dir):
        return 0
    
    pruned_count = 0
    # Collect absolute paths for direct comparison
    expected_absolute = {os.path.abspath(p) for p in expected_files}
    
    # Walk directory to find extra files
    for root, _, files in os.walk(user_dir):
        for f in files:
            file_path = os.path.join(root, f)
            abs_file_path = os.path.abspath(file_path)
            # Skip temp files
            if file_path.endswith(".tmp"):
                continue
                
            if abs_file_path not in expected_absolute:
                logger.info(f"Pruning file deleted in Immich: {file_path}")
                try:
                    os.remove(file_path)
                    pruned_count += 1
                except Exception as e:
                    logger.error(f"Failed to delete {file_path}: {e}")
                    
    # Clean up empty directories (bottom-up approach)
    for root, dirs, _ in os.walk(user_dir, topdown=False):
        for d in dirs:
            dir_path = os.path.join(root, d)
            try:
                if not os.listdir(dir_path):
                    os.rmdir(dir_path)
                    logger.debug(f"Removed empty directory: {dir_path}")
            except Exception as e:
                logger.debug(f"Failed to check/remove directory {dir_path}: {e}")
                
    return pruned_count

def process_user(username, api_key, config, ssl_context):
    base_url = config["immich_url"].rstrip("/")
    export_dir = config["export_dir"]
    prune_enabled = config.get("prune_deleted", True)
    
    user_export_dir = os.path.join(export_dir, username)
    logger.info(f"--- Starting export for user '{username}' -> {user_export_dir} ---")
    
    stats = {
        "found": 0,
        "downloaded": 0,
        "skipped": 0,
        "failed": 0,
        "pruned": 0
    }
    
    seen_paths = {}  # Map of file path -> asset ID to track collisions in this run
    download_list = [] # List of assets to download: (asset_id, target_path, mtime)
    
    try:
        # 1. Fetch asset list
        for asset in list_assets_generator(base_url, api_key, ssl_context):
            stats["found"] += 1
            
            asset_id = asset.get("id")
            if not asset_id:
                continue
                
            year, month = get_year_month(asset)
            filename = get_clean_filename(asset)
            
            # Initial target path
            target_path = os.path.join(user_export_dir, year, month, filename)
            
            # Collision handling
            if target_path in seen_paths and seen_paths[target_path] != asset_id:
                # Suffix filename with part of asset UUID
                name, ext = os.path.splitext(filename)
                filename = f"{name}_{asset_id[:8]}{ext}"
                target_path = os.path.join(user_export_dir, year, month, filename)
                
            seen_paths[target_path] = asset_id
            
            # Determine size on server for incremental sync checking
            size_on_server = asset.get("fileSizeInByte") or asset.get("size")
            if not size_on_server and "exifInfo" in asset and isinstance(asset["exifInfo"], dict):
                size_on_server = asset["exifInfo"].get("fileSizeInByte")
                
            # Date for timestamp syncing
            mtime = parse_iso_to_timestamp(asset.get("fileCreatedAt") or asset.get("createdAt"))
            
            # Check if file exists and sizes match
            skip_download = False
            if os.path.exists(target_path):
                if size_on_server:
                    try:
                        local_size = os.path.getsize(target_path)
                        if local_size == int(size_on_server):
                            skip_download = True
                        else:
                            logger.info(f"Size mismatch for {filename} (local: {local_size}, server: {size_on_server}). Re-downloading.")
                    except Exception:
                        pass
                else:
                    # No size info, but file exists. Skip to prevent re-downloads.
                    skip_download = True
            
            if skip_download:
                stats["skipped"] += 1
                # Sync date anyway if needed
                if mtime:
                    try:
                        os.utime(target_path, (mtime, mtime))
                    except Exception:
                        pass
            else:
                download_list.append((asset_id, target_path, mtime))
                
    except Exception as e:
        logger.error(f"Error listing assets for user '{username}': {e}")
        logger.error("Skipping this user to prevent issues with other users or incorrect pruning.")
        return False
        
    # 2. Perform downloads
    for asset_id, target_path, mtime in download_list:
        success = download_asset(base_url, api_key, asset_id, target_path, ssl_context)
        if success:
            stats["downloaded"] += 1
            if mtime:
                try:
                    os.utime(target_path, (mtime, mtime))
                except Exception:
                    pass
        else:
            stats["failed"] += 1
            # If download failed, remove from seen_paths so we don't assume it exists on disk
            if target_path in seen_paths:
                del seen_paths[target_path]
                
    # 3. Prune deleted files
    if prune_enabled:
        # Only prune if we successfully listed files and there was no total failure
        stats["pruned"] = prune_deleted_files(user_export_dir, seen_paths.keys())
        
    logger.info(f"Export finished for '{username}': "
                f"{stats['found']} assets found, "
                f"{stats['downloaded']} downloaded, "
                f"{stats['skipped']} skipped, "
                f"{stats['failed']} failed, "
                f"{stats['pruned']} pruned.")
    return True

def main():
    config, config_path = load_config()
    
    # Configure file logging if specified in config
    setup_file_logging(config.get("log_file"))
    
    logger.info(f"Loaded config from: {config_path}")
    
    # Setup SSL context
    verify_ssl = config.get("verify_ssl", True)
    ssl_context = ssl.create_default_context()
    if not verify_ssl:
        ssl_context.check_hostname = False
        ssl_context.verify_mode = ssl.CERT_NONE
        logger.warning("SSL verification is disabled in configuration!")
        
    users = config.get("users", [])
    if not users:
        logger.error("No users configured in config file.")
        sys.exit(1)
        
    success_users = 0
    for u in users:
        username = u.get("username")
        api_key = u.get("api_key")
        if not username or not api_key:
            logger.error(f"Skipping invalid user entry: {u}")
            continue
            
        success = process_user(username, api_key, config, ssl_context)
        if success:
            success_users += 1
            
    logger.info(f"=== Complete Sync Finished: {success_users}/{len(users)} users successfully processed ===")

if __name__ == "__main__":
    main()
