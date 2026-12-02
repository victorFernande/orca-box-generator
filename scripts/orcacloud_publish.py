"""Publish verified GitHub release assets using OrcaCloud's GitHub OIDC API.

MIT License; Copyright (c) 2026 Victor Fernandes.
Only the publisher job runs this entry point; tests never contact either service.
"""
from __future__ import annotations

import base64
import csv
from email.parser import BytesParser
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import tomllib
import urllib.error
import urllib.request
import uuid
import zipfile

API = "https://api.orcaslicer.com/api/v1/plugin-publish"
RECEIPT = "orcacloud-publish.json"
SEMVER = re.compile(r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?\Z")
MAX_REVIEWABLE_SOURCE_BYTES = 8 * 1024 * 1024


def gh(*args: str):
    return subprocess.run(["gh", *args], check=True, text=True, capture_output=True).stdout


def metadata(tag: str, body: str) -> dict:
    if not SEMVER.fullmatch(tag):
        raise ValueError("Expected a semantic release tag, such as v1.4.1")
    return {"version": tag.removeprefix("v"), "changelog": body[:4000]}


def multipart(meta: dict, filename: str, content: bytes) -> tuple[str, bytes]:
    """Encode JSON literally, including curl-form metacharacters and Unicode."""
    boundary = "OrcaCloud" + uuid.uuid4().hex
    content_type = "application/zip" if filename.endswith(".whl") else "text/x-python"
    prefix = (
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"metadata\"\r\n"
        "Content-Type: application/json; charset=utf-8\r\n\r\n"
        + json.dumps(meta, ensure_ascii=False)
        + f"\r\n--{boundary}\r\nContent-Disposition: form-data; name=\"files\"; filename=\"{filename}\"\r\n"
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode("utf8")
    return boundary, prefix + content + f"\r\n--{boundary}--\r\n".encode("ascii")


def _verify_wheel(content: bytes, filename: str, meta: dict,
                  distribution_name: str | None, import_name: str | None) -> None:
    """Verify a universal source wheel without importing any packaged code."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)) or any(
                    name.startswith("/") or "\\" in name or ":" in name or ".." in name.split("/")
                    for name in names):
                raise ValueError("Wheel has duplicate or unsafe archive members")
            info = filename.removesuffix("-py3-none-any.whl") + ".dist-info"
            if [name for name in names if name.endswith(".dist-info/METADATA")] != [info + "/METADATA"]:
                raise ValueError("Wheel must contain one matching distribution metadata file")
            package = BytesParser().parsebytes(archive.read(info + "/METADATA"))
            if (not distribution_name or not import_name
                    or package.get_all("Name") != [distribution_name]
                    or package.get_all("Import-Name") != [import_name]
                    or import_name + "/__init__.py" not in names
                    or package.get_all("Version") != [meta["version"]]
                    or not filename.endswith("-" + meta["version"] + "-py3-none-any.whl")):
                raise ValueError("Release tag, wheel version or plugin identity does not match")
            wheel = BytesParser().parsebytes(archive.read(info + "/WHEEL"))
            if wheel.get_all("Tag") != ["py3-none-any"] or wheel.get("Root-Is-Purelib") != "true":
                raise ValueError("Expected a pure-Python universal wheel")
            sources = [name for name in names if name.endswith(".py")]
            if not sources or any(archive.getinfo(name).file_size > MAX_REVIEWABLE_SOURCE_BYTES for name in sources):
                raise ValueError("Wheel must contain visible Python source below the 8 MiB review limit")
            if any(name.endswith((".pyc", ".pyo", ".pyd", ".so", ".dll")) for name in names):
                raise ValueError("The source wheel cannot contain compiled executable code")
            record_name = info + "/RECORD"
            seen = set()
            for row in csv.reader(io.StringIO(archive.read(record_name).decode("utf-8"))):
                if len(row) != 3:
                    raise ValueError("Invalid wheel RECORD row")
                name, digest, size = row
                if name in seen or name not in names:
                    raise ValueError("Invalid or duplicate wheel RECORD member")
                seen.add(name)
                if name == record_name:
                    if digest or size:
                        raise ValueError("The wheel RECORD cannot hash itself")
                    continue
                data = archive.read(name)
                expected = "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
                if digest != expected or size != str(len(data)):
                    raise ValueError("Wheel RECORD digest or size does not match: " + name)
            if seen != set(names):
                raise ValueError("Wheel RECORD does not cover every package member")
    except (zipfile.BadZipFile, KeyError, UnicodeError) as error:
        raise ValueError("Invalid universal wheel package") from error


def verify_asset(asset: dict, path: Path, meta: dict, plugin_id: str, plugin_name: str | None = None,
                 *, distribution_name: str | None = None, import_name: str | None = None) -> str:
    if path.name != asset["name"] or not path.name.endswith(("_any.py", "-py3-none-any.whl")):
        raise ValueError("Expected a universal _any.py or py3-none-any.whl release asset")
    content = path.read_bytes()
    digest = "sha256:" + hashlib.sha256(content).hexdigest()
    if digest != asset.get("digest"):
        raise ValueError("Downloaded release asset failed SHA-256 verification")
    if path.name.endswith(".whl"):
        _verify_wheel(content, path.name, meta, distribution_name, import_name)
        return digest
    if len(content) > MAX_REVIEWABLE_SOURCE_BYTES:
        raise ValueError("Standalone source exceeds the 8 MiB review limit; use the source wheel")
    text = content.decode("utf8")
    block = text.split("# /// script\n", 1)[1].split("# ///", 1)[0]
    pep = tomllib.loads("\n".join(line.removeprefix("# ").removeprefix("#") for line in block.splitlines()))
    plugin = pep["tool"]["orcaslicer"]["plugin"]
    identity_matches = (plugin.get("id") == plugin_id if plugin.get("id")
                        else bool(plugin_name) and plugin.get("name") == plugin_name)
    if plugin["version"] != meta["version"] or not identity_matches:
        raise ValueError("Release tag, package version or plugin identity does not match")
    return digest


def ci_approved(runs: list[dict], sha: str) -> bool:
    return any(r.get("head_sha") == sha and r.get("event") == "push"
               and r.get("status") == "completed" and r.get("conclusion") == "success" for r in runs)


def wait_for_ci(repo: str, sha: str, tag: str | None = None, timeout: float = 7200, interval: float = 30):
    deadline = time.monotonic() + timeout
    while True:
        runs = json.loads(gh("api", f"repos/{repo}/actions/workflows/ci.yml/runs?head_sha={sha}&per_page=100"))["workflow_runs"]
        matching = [r for r in runs if r.get("head_sha") == sha and r.get("event") == "push"]
        if tag is not None:
            matching = [r for r in matching if r.get("head_branch") == tag]
        if ci_approved(matching, sha):
            return
        if matching and all(r.get("status") == "completed" for r in matching):
            raise RuntimeError("CI did not approve the released commit; fix it before retrying publication")
        if time.monotonic() >= deadline:
            raise RuntimeError("No successful CI on the released commit before the publication deadline")
        print("Waiting for CI approval of the released commit...", flush=True)
        time.sleep(interval)


def receipt_matches(receipt: dict, repo: str, meta: dict, digest: str, cloud_id: str) -> bool:
    return (receipt.get("repository") == repo and receipt.get("version") == meta["version"]
            and receipt.get("sha256") == digest and receipt.get("plugin_id") == cloud_id)


def request_json(request: urllib.request.Request, expected_status: int = 200) -> dict:
    try:
        with urllib.request.urlopen(request, timeout=300) as response:
            if response.status != expected_status:
                raise RuntimeError(f"Expected HTTP {expected_status}, received {response.status}")
            return json.load(response)
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf8", errors="replace")[:2000]
        authorization = request.get_header("Authorization") or ""
        if authorization:
            details = details.replace(authorization, "[redacted]")
            details = details.replace(authorization.removeprefix("Bearer "), "[redacted]")
        raise RuntimeError(f"HTTP {error.code}: {details}") from None


def announce(message: str):
    print(message)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as stream:
            stream.write(message + "\n")


def release_endpoint(cloud_id: str | None) -> str:
    """Bind publication to a validated plugin before requesting credentials or POSTing."""
    try:
        parsed = uuid.UUID(cloud_id) if isinstance(cloud_id, str) else None
        if parsed is None or not parsed.int or str(parsed) != cloud_id:
            raise ValueError
    except (ValueError, AttributeError):
        raise ValueError("CLOUD_PLUGIN_ID must be a nonzero canonical UUID") from None
    return API + "/plugins/" + cloud_id + "/releases"


def upload(meta: dict, package: Path, token: str, folder: Path, cloud_id: str | None = None) -> dict:
    """Use the documented curl client, with credentials on stdin, not argv/disk."""
    endpoint = release_endpoint(cloud_id)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", token):
        raise ValueError("Invalid OIDC credential encoding")
    boundary, payload = multipart(meta, package.name, package.read_bytes())
    body, response = folder / "multipart.bin", folder / "response.json"
    body.write_bytes(payload)  # Contains only the public release file and notes.
    result = subprocess.run([
        "curl", "--silent", "--show-error", "--request", "POST",
        "--header", "Content-Type: multipart/form-data; boundary=" + boundary,
        "--data-binary", "@" + str(body), "--output", str(response),
        "--write-out", "%{http_code}", "--config", "-", endpoint],
        input=f'header = "Authorization: Bearer {token}"\n',
        text=True, capture_output=True, check=True)
    text = response.read_text(encoding="utf8")
    if result.stdout.strip() != "201":
        raise RuntimeError(f"OrcaCloud HTTP {result.stdout.strip()}: " + text.replace(token, "[redacted]")[:2000])
    return json.loads(text)


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Publication must run inside GitHub Actions")
    if os.environ.get("GITHUB_EVENT_NAME") != "release":
        raise RuntimeError("OrcaCloud requires a release-triggered workflow; rerun its release publication job")
    repo, tag = os.environ["GITHUB_REPOSITORY"], os.environ["RELEASE_TAG"]
    filename, plugin_id = (os.environ[k] for k in ("PLUGIN_FILE", "PLUGIN_ID"))
    cloud_id = os.environ.get("CLOUD_PLUGIN_ID")
    release_endpoint(cloud_id)
    version = metadata(tag, "")["version"]  # Validate before expanding a filename or using the tag.
    filename = filename.replace("{version}", version)
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", filename) or not filename.endswith(("_any.py", "-py3-none-any.whl")):
        raise ValueError("Invalid publisher asset filename")
    release = json.loads(gh("release", "view", tag, "--repo", repo, "--json", "tagName,isDraft,body,assets"))
    if release["tagName"] != tag:
        raise ValueError("GitHub returned a different release")
    if release["isDraft"]:
        announce(f"{tag}: draft release; publication will wait for release.published.")
        return
    meta = metadata(tag, release.get("body") or "")
    sha = json.loads(gh("api", f"repos/{repo}/commits/{tag}"))["sha"]
    wait_for_ci(repo, sha, tag, timeout=float(os.environ.get("CI_WAIT_SECONDS", "7200")))
    # CI may have attached the distribution files while this release job waited.
    release = json.loads(gh("release", "view", tag, "--repo", repo, "--json", "tagName,isDraft,body,assets"))
    if release["tagName"] != tag or release["isDraft"]:
        raise ValueError("Release changed or became a draft while awaiting CI")
    meta = metadata(tag, release.get("body") or "")
    assets = [a for a in release["assets"] if a["name"] == filename]
    if len(assets) != 1:
        raise ValueError("Release must contain exactly one universal plugin asset")
    with tempfile.TemporaryDirectory(prefix="orcacloud-publish-") as temporary:
        folder = Path(temporary)
        gh("release", "download", tag, "--repo", repo, "--pattern", filename, "--dir", temporary)
        package = folder / filename
        digest = verify_asset(assets[0], package, meta, plugin_id, os.environ.get("PLUGIN_NAME"),
                              distribution_name=os.environ.get("PLUGIN_DISTRIBUTION"),
                              import_name=os.environ.get("PLUGIN_IMPORT_NAME"))
        if any(a["name"] == RECEIPT for a in release["assets"]):
            gh("release", "download", tag, "--repo", repo, "--pattern", RECEIPT, "--dir", temporary)
            receipt = json.loads((folder / RECEIPT).read_text(encoding="utf8"))
            if receipt_matches(receipt, repo, meta, digest, cloud_id):
                announce(f"{tag}: already published with the same package; verified receipt, no upload repeated.")
                return
        oidc_url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=orcacloud"
        token = request_json(urllib.request.Request(oidc_url, headers={
            "Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}))["value"]
        result = upload(meta, package, token, folder, cloud_id)
        if result.get("id") != cloud_id or result.get("version") != meta["version"]:
            raise ValueError("OrcaCloud did not confirm the expected plugin and version")
        receipt = {"repository": repo, "version": meta["version"], "sha256": digest,
                   "plugin_id": cloud_id, "source_commit": sha,
                   "run_url": f"https://github.com/{repo}/actions/runs/{os.environ['GITHUB_RUN_ID']}"}
        (folder / RECEIPT).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf8")
        gh("release", "upload", tag, str(folder / RECEIPT), "--repo", repo, "--clobber")
        announce(f"Published {meta['version']} to OrcaCloud, plugin {cloud_id}. Release package SHA-256 verified.")


if __name__ == "__main__":
    main()
