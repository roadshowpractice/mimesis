import sys
import os
import json
import logging
import traceback
from datetime import datetime

# Add lib path to sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
lib_path = os.path.join(current_dir, "../lib")
sys.path.append(lib_path)

# Import modules
import downloader5
from video_utils import initialize_logging, load_app_config
from url_utils import sanitize_facebook_url, detect_host
from tasks_lib import store_params_as_json
from tasks_lib import (
    should_perform_task,
    get_existing_task_output,
    extend_metadata_with_task_output,
    find_url_json,
    copy_metadata_to_backup,
    load_default_tasks,
    add_default_tasks_to_metadata,
    update_task_output_path,
)

# ======================================
# Task Definition
# ======================================
task = "perform_download"

# ======================================
# Init & Config
# ======================================
# Initialize logging once
logger = initialize_logging()

# Load application config
app_config = load_app_config()
if "target_usb" not in app_config:
    logger.error("target_usb not configured. Set TARGET_USB or edit conf/config.json")
    sys.exit(1)

# Load task list from JSON config instead of YAML
logger.info("🔴 Entering main routine... 🚀")
default_tasks = load_default_tasks()  # Load the default task flags
logger.info(f"🧩 Loaded default_tasks from JSON: {default_tasks}")  # Log the loaded task flags
app_config["default_tasks"] = default_tasks

# ======================================
# Task Skipping Logic
# ======================================
logger.info(f"🧩 Checking if task '{task}' should be performed...")

# Log the current task flag for 'perform_download'
logger.debug(f"Task '{task}' in config: {default_tasks.get('perform_download')}")

# We call should_perform_task here to check if the task should be performed
logger.info(f"🔵 Checking task '{task}' before skipping logic.")
if should_perform_task(task, app_config):  # Check if the task should be performed
    logger.info(f"✅ Task '{task}' is enabled and will be performed.")
else:
    existing = get_existing_task_output(task, app_config)
    if existing:
        logger.info(f"Task '{task}' already done. Output located at: {existing}")
    else:
        logger.info(f"❌ Task '{task}' is disabled in config. Exiting.")
    sys.exit(0)

# ======================================
# Main Download Logic
# ======================================
def main():
    try:
        logger.info("🔴 Entering main download logic... 🚀")

        # Set up paths
        target_usb = app_config["target_usb"]
        download_date = datetime.now().strftime("%Y-%m-%d")
        download_path = os.path.join(target_usb, download_date)

        # The target may be a mounted USB stick or a local harness directory.
        if not os.path.exists(target_usb):
            try:
                os.makedirs(target_usb, exist_ok=True)
                logger.warning(f"Target {target_usb} did not exist; created it.")
            except OSError as exc:
                logger.error(f"Error: cannot create target {target_usb}: {exc}")
                sys.exit(1)

        if not os.path.exists(download_path):
            logger.warning(f"Download path {download_path} does not exist. Creating it now.")
            try:
                os.makedirs(download_path, exist_ok=True)
            except PermissionError:
                logger.error(f"Permission denied: Unable to create {download_path}")
                sys.exit(1)

        elif not os.access(download_path, os.W_OK):
            logger.error(f"Error: No write permission to {download_path}.")
            sys.exit(1)

        logger.info(f"Download directory confirmed: {download_path}")

        # Validate URL input
        if len(sys.argv) < 2:
            logger.error("The URL is missing. Please provide a valid URL as a command-line argument.")
            sys.exit(1)

        url = sys.argv[1].strip()
        url = sanitize_facebook_url(url)
        host = detect_host(url)
        logger.info(f"Detected host: {host}")

        # Attempt to find metadata for the URL
        found_file, found_data = find_url_json(url, metadata_dir="./metadata")

        if found_file:
            logger.info(f"Metadata already exists for URL: {url}. Skipping download.")
            print(f"Metadata found in: {found_file}")
            return  # Skip download if metadata exists

        logger.warning("❌ No metadata found for URL. Proceeding with download...")

        # Prepare parameters for function calls
        video_download = dict(app_config.get("video_download", {}))
        cookie_path = app_config.get("cookie_path") or video_download.get("cookie_path")
        if cookie_path and not os.path.exists(os.path.expanduser(cookie_path)):
            logger.warning(f"Cookie file not found, ignoring: {cookie_path}")
            cookie_path = None
        video_download["cookie_path"] = cookie_path

        params = {
            "download_path": download_path,
            "cookie_path": cookie_path,
            "video_download": video_download,
            "url": url,
            "host": host,
            **app_config.get("watermark_config", {}),
        }

        params["task"] = task

        # Log initial params before any function call
        logger.debug(f"Initial params: {params}")

        # Metadata + filename must exist before yt-dlp writes the file.
        for func in (downloader5.mask_metadata, downloader5.create_original_filename):
            logger.info(f"➡️ Calling: {func.__name__}")
            try:
                result = func(params)
                if result:
                    params.update(result)
            except Exception as e:
                logger.error(f"Error in {func.__name__}: {e}")
                logger.debug(traceback.format_exc())

        if not params.get("original_filename"):
            logger.error("Could not derive an output filename; aborting.")
            sys.exit(1)

        # Execute the downloader function (to fetch the video)
        try:
            downloader_result = downloader5.download_video(params)
            if not downloader_result:  # If no video was downloaded
                logger.warning(f"No video to download for URL: {url}.")
                return
            params.update(downloader_result)
        except Exception as e:
            logger.error(f"Error in downloading video for URL: {url}: {e}")
            logger.debug(traceback.format_exc())
            return

        # Persist metadata next to the media, then mark the download task done.
        saved = store_params_as_json(params)
        if saved:
            params.update(saved)
        metadata_path = params.get("config_json") or params.get("full_metadata_json")
        original_filename = params.get("original_filename")
        if metadata_path:
            add_default_tasks_to_metadata(metadata_path)
            update_task_output_path(metadata_path, task, original_filename)

        if original_filename:
            logger.info(f"Downloaded file: {original_filename}")
            print(original_filename)
        else:
            logger.warning("No filename produced after download.")

    except Exception as e:
        logger.error(f"Unexpected error in main(): {e}")
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
