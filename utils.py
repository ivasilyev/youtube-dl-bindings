import os
import re
import subprocess
import time
from typing import Any, Dict, List
from typing import Optional

import requests
from jinja2 import Template
from jsonpath_ng import parse

from configs import ConfigurationManager
from constants import BINARY_DIR
from log import log

_config = ConfigurationManager()


def _get_proxies() -> dict:
    proxy = _config.get_proxy()
    if proxy is None:
        return dict()
    proxies = {
        'http': _config.get_proxy(),
        'https': _config.get_proxy()
    }
    return proxies


def fetch_json_with_retry(url: str, max_attempts: int = None,
                          delay: int = None) -> Optional[Dict[str, Any]]:
    """
    Fetches a webpage as JSON with up to 5 attempts using a for loop.
    """
    if max_attempts is None:
        max_attempts = _config.get_fetch_max_attempts()
    if delay is None:
        delay = _config.get_fetch_max_delay_seconds()

    log.info(f"Fetch url: '{url}'")
    for attempt in range(1, max_attempts + 1):
        try:
            proxies: dict = _get_proxies()
            if len(proxies.keys()) > 0:
                log.info(f"Fetch JSON for attempt {attempt} of {max_attempts} via proxy...")
                response = requests.get(url, timeout=15, proxies=proxies)
            else:
                log.info(f"Fetch JSON for attempt {attempt} of {max_attempts}...")
                response = requests.get(url, timeout=15)
            response.raise_for_status()

            # Success: Parse and return the JSON
            return response.json()

        except requests.exceptions.RequestException as e:
            log.debug(f"Attempt {attempt} failed: {e}")
        except ValueError:
            log.debug(f"Attempt {attempt} failed: Content is not valid JSON.")
            # If the server returned non-JSON, retrying immediately might not help,
            # but we continue the loop in case it was a temporary server error page.

        # Wait before retrying, except after the final attempt
        if attempt < max_attempts:
            time.sleep(delay)

    log.info("All attempts failed. Could not fetch JSON.")
    return None


def get_dict_value_by_jsonpath(d: dict, jsonpath: str):
    jsonpath_expr = parse(jsonpath)
    for match in jsonpath_expr.find(d):
        return match.value


def fetch_latest_tag_name(repository: str) -> str:
    url = f"https://api.github.com/repos/{repository}/releases"
    d: dict = fetch_json_with_retry(url)
    tag_name = get_dict_value_by_jsonpath(d=d, jsonpath="$.[0].tag_name")
    log.info(f"The latest tag name for the repository '{repository}': '{tag_name}'")
    return tag_name


def fetch_binary_with_retry(url: str, file: str, max_attempts: int = None,
                            delay: int = None) -> Optional[str]:
    """
    Fetches a web binary file as raw bytes with up to 5 attempts using a for loop.

    Args:
        url: The direct URL to the binary file.
        file: The downloaded binary file.
        max_attempts: Maximum number of retry attempts.
        delay: Wait time in seconds between retries.

    Returns:
        The raw bytes of the file if successful, or None if all attempts fail.
    """
    if max_attempts is None:
        max_attempts = _config.get_fetch_max_attempts()
    if delay is None:
        delay = _config.get_fetch_max_delay_seconds()

    log.info(f"Fetch url: '{url}'")
    for attempt in range(1, max_attempts + 1):
        try:
            # Use stream=True to avoid loading large files into memory immediately
            proxies: dict = _get_proxies()
            if len(proxies.keys()) > 0:
                log.info(f"Fetch binary file for attempt {attempt} of {max_attempts} via proxy...")
                response = requests.get(url, timeout=15, stream=True, proxies=proxies)
            else:
                log.info(f"Fetch binary file for attempt {attempt} of {max_attempts}...")
                response = requests.get(url, timeout=15, stream=True)
            response.raise_for_status()

            # Success: Write the raw binary content
            os.makedirs(os.path.dirname(file), exist_ok=True)
            with open(file, "wb") as f:
                for data in response.iter_content():
                    f.write(data)
                f.close()
                log.info(f"Downloaded: '{file}'")
                return file

        except requests.exceptions.RequestException as e:
            log.debug(f"Attempt {attempt} failed: {e}")

        # Wait before retrying, except after the final attempt
        if attempt < max_attempts:
            time.sleep(delay)

    log.info("All attempts failed. Could not fetch the binary file.")
    return None


def sp_run(cmd: List[str]):
    process: subprocess.CompletedProcess = subprocess.run(
        cmd,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    stdout = str(process.stdout).strip()
    if len(stdout) > 0:
        log.debug(f"STDOUT: `{process.stdout}`")
    stderr = str(process.stderr).strip()
    if len(stderr) > 0:
        log.debug(f"STDERR: `{process.stderr}`")


def fetch_binary_with_retry_via_aria2(url: str, file: str, max_attempts: int = None, delay: int = None) -> Optional[str]:
    """
    Fetches a web binary file using aria2c with retry logic.

    Args:
        url: The direct URL to the binary file.
        file: The destination path for the downloaded binary file.
        max_attempts: Maximum number of retry attempts.
        delay: Wait time in seconds between retries.

    Returns:
        The file path if successful, or None if all attempts fail.
    """
    if max_attempts is None:
        max_attempts = _config.get_fetch_max_attempts()
    if delay is None:
        delay = _config.get_fetch_max_delay_seconds()

    out_dir = os.path.dirname(os.path.abspath(file))
    out_name = os.path.basename(file)
    os.makedirs(out_dir, exist_ok=True)

    # Equivalent to $(nproc) in bash
    cpu_count = str(os.cpu_count() or 1)

    cmd = [
        "aria2c",
        "--continue",
        f"--dir='{out_dir}'",
        f"--out='{out_name}'",
        "--file-allocation=none",
        f"--max-connection-per-server={cpu_count}",
        f"--split={cpu_count}",
        "--console-log-level=warn",  # Keeps stdout clean for your logger
        url,
    ]

    # Map existing _get_proxies() dict to aria2c proxy flags
    proxies: dict = _get_proxies()
    if proxies:
        if "http" in proxies:
            cmd.append(f"--http-proxy={proxies['http']}")
        if "https" in proxies:
            cmd.append(f"--https-proxy={proxies['https']}")

    log.info(f"Fetch url: '{url}'")
    for attempt in range(1, max_attempts + 1):
        try:
            if proxies:
                log.info(f"Fetch binary file for attempt {attempt} of {max_attempts} via proxy...")
            else:
                log.info(f"Fetch binary file for attempt {attempt} of {max_attempts}...")
            log.debug(f"Execute command: '{cmd}'")
            # Runs aria2c and raises CalledProcessError if exit code != 0
            sp_run(cmd)
            if os.path.isfile(file):
                log.info(f"Downloaded: '{file}'")
                return file
            log.warning(f"Failed to download: '{file}'")

        except subprocess.CalledProcessError as e:
            err_msg = e.stderr.strip() or e.stdout.strip()
            log.debug(f"Attempt {attempt} failed (exit code {e.returncode}): {err_msg}")
        except FileNotFoundError:
            log.error("aria2c binary not found in PATH.")
            return None

        if attempt < max_attempts:
            time.sleep(delay)

    log.info("All attempts failed. Could not fetch the binary file.")
    return None


def download_latest_github_release(repository: str, file: str):
    log.info(f"Download {repository}")
    release_tag = fetch_latest_tag_name(repository)
    url = f"https://github.com/{repository}/releases/download/{release_tag}/{file}"
    fetch_binary_with_retry_via_aria2(url=url, file=os.path.join(BINARY_DIR, file))


def render_template(template_string: str, values_dict: dict) -> str:
    template = Template(template_string)
    result = template.render(**values_dict)
    return result


def quote_string(s: str):
    s1 = s.strip("'").strip('"')
    return '"' + s1 + '"'


def is_empty(x: Any) -> bool:
    if x is None:
        return True
    if hasattr(x, "__len__") and len(x) == 0:
        return True
    return False


def remove_empty_values(x: list):
    return [i for i in x if not is_empty(i)]


def safe_find_regex(regex: str, string, idx: int = 0) -> str:
    try:
        return re.findall(regex, string)[idx]
    except IndexError:
        return ""
