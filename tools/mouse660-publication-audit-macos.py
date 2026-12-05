#!/usr/bin/env python3
"""Read-only replay of a completed Mouse60 Mac publication and website delivery.

The original source/native and publisher/site readers are immutable inputs.
No signing, native launch, package rebuild, ref update or publication is called.
An Android publication anchor is written locally only after every check passes.
"""
from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

sys.dont_write_bytecode = True
SOURCE = "9641b69d560d044e3833b3259818e9432f78d31a"
SOURCE_TREE = "0abe0279e48b0051ea3b5454fcdd07ce617ed28f"
SOURCE_RUN, SOURCE_ATTEMPT = 47459702377, 1
SOURCE_BINDING = {"sha": SOURCE, "runId": str(SOURCE_RUN), "attempt": str(SOURCE_ATTEMPT)}
SOURCE_REVIEW_SHA = "67adf4fe589a7555909229f34d0e080d9900822d7d7a335f9fb87a6b3caaca11"
SOURCE_ARCHIVES_SHA = "18da9e820bc3ff5a16d56211ebee21052887209bad8e4160cfa9beea54b339f4"
COMMON_SHA = "e2853cf52e7564bb7ec66ddaba9ce09ff49636527b1a347e683ae3e048d79431"
WORKFLOW = ".github/workflows/publish-mouse660-macos.yml"
WORKFLOW_SHA = "e213cb236b7de9823a2a1c6a28320b8ec2858c074918639af83c4a24f1c425bd"
REPO = "jeep-jim/OSMINOG-Releases"
BRANCH = "mouse/publish60-ui"
SCHEMA = "mouse60-macos-publication-audit/v1"
MAX_JSON = 8 * 1024**2
JOBS = {"preflight": "ubuntu-24.04", "prepare": "ubuntu-24.04",
        "fresh-macos": "macos-26", "publish": "ubuntu-24.04", "website": "ubuntu-24.04"}
ARTIFACTS = {"prepared": ("mouse60-publisher-prepared-", "prepare"),
             "fresh": ("mouse60-publisher-macos-", "fresh-macos"),
             "publication": ("mouse60-publication-", "publish"),
             "website": ("mouse60-website-", "website")}
PIN_PATHS = {"tools/mouse660-macos-pin.json", "tools/mouse660-android-prepare-pin.json",
             "tools/mouse660-android-pin.json"}

ORIGINAL38 = {
  "schema": "mouse60-original-publisher38/v1",
  "repository": "jeep-jim/OSMINOG-Releases",
  "commit": "c4430039bb223d9113181dfba611190ae1aa33cb",
  "tree": "599a0f087caa9b81941be8fb79ce5532fa4bad76",
  "files": {
    ".github/workflows/prepare-mouse660-android-home.yml": {
      "mode": "100644",
      "gitBlob": "7319967f60125a315363d58d4322a66b3c08a86f",
      "size": 7366
    },
    "tools/home60-android-platform.py": {
      "mode": "100644",
      "gitBlob": "132eec8be38bdc1156d1452d0ffa72da42cc2aa0",
      "size": 22011
    },
    "tools/mouse660-android-evidence.py": {
      "mode": "100644",
      "gitBlob": "5342aec3c8a260934c8ec6e1bcf9752cd84ddb80",
      "size": 33258
    },
    "tools/mouse660-android-glass.py": {
      "mode": "100644",
      "gitBlob": "339bb4a5ef10ab0fe27c0efaf5a810b89c45f152",
      "size": 40140
    },
    "tools/mouse660-android-layout.py": {
      "mode": "100644",
      "gitBlob": "02c542344eb77a8294119a72468b5c936f998b7f",
      "size": 11394
    },
    "tools/mouse660-android-pin.json": {
      "mode": "100644",
      "gitBlob": "6438e042b3da76e397cadbe1704d7bd4599580af",
      "size": 2359
    },
    "tools/mouse660-android-preflight.py": {
      "mode": "100644",
      "gitBlob": "b02080444c717bf564b5e67239ab932d5096f0ba",
      "size": 26711
    },
    "tools/mouse660-android-prepare-pin.json": {
      "mode": "100644",
      "gitBlob": "6438e042b3da76e397cadbe1704d7bd4599580af",
      "size": 2359
    },
    "tools/mouse660-android-publish.py": {
      "mode": "100644",
      "gitBlob": "a7ee9e53a59c88de6578646c409b8c3e9934f4fe",
      "size": 92391
    },
    "tools/mouse660-android-site.py": {
      "mode": "100644",
      "gitBlob": "b9f5a90607c56da6f3100acb3193e07617e7d054",
      "size": 33141
    },
    "tools/mouse660-android-unknown-sources-api35.xml": {
      "mode": "100644",
      "gitBlob": "7384f57f7a5b1f5db62b81a1b1bb68eb1ea1c469",
      "size": 7264
    },
    "tools/mouse660-android-upgrade.py": {
      "mode": "100644",
      "gitBlob": "fd7dfba6d518bf5fbd097233a082c2f75259feff",
      "size": 51996
    },
    "tools/mouse660-avatar-catalog.json": {
      "mode": "100644",
      "gitBlob": "c83dbc0c8a7169c090d8a8e6d355aabdcda2106a",
      "size": 10182
    },
    "tools/mouse660-avatar-evidence.py": {
      "mode": "100644",
      "gitBlob": "64d2acf6d02be49df6a817be70c2f87b191aadd5",
      "size": 9059
    },
    "tools/mouse660-macos-observe-native.py": {
      "mode": "100644",
      "gitBlob": "f534d5de5db33f6952ef97fac6c9bbfe7bdf4daf",
      "size": 9229
    },
    "tools/mouse660-macos-observer.swift": {
      "mode": "100644",
      "gitBlob": "d5de1f09a4d7eb25c49c55a4f2f6830d24fab18d",
      "size": 13342
    },
    "tools/mouse660-macos-pin.json": {
      "mode": "100644",
      "gitBlob": "13d6a3b2dcf771cb6927e0e6dcfee32f57b83334",
      "size": 3642
    },
    "tools/mouse660-macos-publish.py": {
      "mode": "100644",
      "gitBlob": "67ff04c237e276e28675d242859474ba6553fb52",
      "size": 58531
    },
    "tools/mouse660-macos-site.py": {
      "mode": "100644",
      "gitBlob": "2f9f4886079566a286859964c4af6f84cb4fcb88",
      "size": 19989
    },
    "tools/mouse660-publication-contract.md": {
      "mode": "100644",
      "gitBlob": "333e373afe86d6a92b431175ac5f6aca61d85e72",
      "size": 5237
    },
    "tools/test_mouse660_android_avatars.py": {
      "mode": "100644",
      "gitBlob": "7512d0c9e85dc5f6126b5431c48d7f87114e460c",
      "size": 14822
    },
    "tools/test_mouse660_android_glass.py": {
      "mode": "100644",
      "gitBlob": "625d7aedbfd6a3e094262866e382e8698e2007e6",
      "size": 31527
    },
    "tools/test_mouse660_android_layout.py": {
      "mode": "100644",
      "gitBlob": "5530f510768dbb6ba027fbddcb8b276369087fd3",
      "size": 8954
    },
    "tools/test_mouse660_android_platform.py": {
      "mode": "100644",
      "gitBlob": "a046c9037ea6beeb30e8548c0240d744f548f74f",
      "size": 29940
    },
    "tools/test_mouse660_android_preflight.py": {
      "mode": "100644",
      "gitBlob": "fb28232ba54ff1c92e77e30eff8d1b4ca9a38629",
      "size": 30580
    },
    "tools/test_mouse660_android_publish.py": {
      "mode": "100644",
      "gitBlob": "5fbaa0e09d0f5ae9f71fa6c77c22b884a0637669",
      "size": 83451
    },
    "tools/test_mouse660_android_site.py": {
      "mode": "100644",
      "gitBlob": "9c85bf775062b42887e86414b860c52a3bdd7b56",
      "size": 15367
    },
    "tools/test_mouse660_android_tv.py": {
      "mode": "100644",
      "gitBlob": "40a2fb93f36d6dfee736751971e21b40fa83f4b5",
      "size": 15658
    },
    "tools/test_mouse660_android_upgrade.py": {
      "mode": "100644",
      "gitBlob": "238a021020b20cc84717a5d8a2fedae12dc04ba0",
      "size": 38866
    },
    "tools/test_mouse660_macos_publish.py": {
      "mode": "100644",
      "gitBlob": "350f0b3c3c9a46d9df101dac0e90f5ef8c4b7cf5",
      "size": 33960
    },
    "tools/test_mouse660_macos_site.py": {
      "mode": "100644",
      "gitBlob": "a6874405e28f8143250804e764083d10bfae10ee",
      "size": 11583
    },
    "tools/testfixtures/home60-android-platform36/avd-source13.ini": {
      "mode": "100644",
      "gitBlob": "faa29ba9f8944ce282ea5e03f74e1384df91b499",
      "size": 3816
    },
    "tools/testfixtures/home60-android-platform36/avd-source13.origin.json": {
      "mode": "100644",
      "gitBlob": "59523d9cf210bf8286c80d05950d1b4e4c3bb37b",
      "size": 1016
    },
    "tools/testfixtures/home60-android-platform36/build.prop": {
      "mode": "100644",
      "gitBlob": "c38869f3ec1769a6ad7d37dd13176f7e6291ba3a",
      "size": 5281
    },
    "tools/testfixtures/home60-android-platform36/origin.json": {
      "mode": "100644",
      "gitBlob": "6b4f2877599f110d97c18f27075d7cbd2111f7ce",
      "size": 1279
    },
    "tools/testfixtures/home60-android-platform36/source.properties": {
      "mode": "100644",
      "gitBlob": "92c38b7b21d16d985413193bfc728e7a7f29c568",
      "size": 319
    },
    "tools/testfixtures/mouse660-upgrade59-avatar-offer/failure-window.xml": {
      "mode": "100644",
      "gitBlob": "a55f6c28350be9e9297b94a03f998bf4eb706b60",
      "size": 36089
    },
    "tools/testfixtures/mouse660-upgrade59-avatar-offer/manifest.json": {
      "mode": "100644",
      "gitBlob": "7d8329f1c1836f825c96c1181e5b943f635aae50",
      "size": 714
    }
  }
}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plain_identity(path):
    path = Path(path)
    return {"size": path.stat().st_size, "sha256": sha(path)}


def exact(a, b, label):
    need(C.json_bytes(a) == C.json_bytes(b), "Type-sensitive mismatch: " + label)


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def get_request(repo, path):
    need(repo in ("jeep-jim/OSMINOG", REPO) and path.startswith("/") and not path.startswith("//"),
         "Unowned or noncanonical API endpoint")
    token = os.environ.get("GH_TOKEN")
    need(bool(token), "Read-only GH_TOKEN required")
    return urllib.request.Request("https://api.github.com/repos/" + repo + path, method="GET",
        headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "mouse60-publication-readonly-audit"})


def api(repo, path):
    try:
        with urllib.request.build_opener(C.NoRedirect).open(get_request(repo, path), timeout=45) as response:
            need(response.status == 200, "Unexpected GitHub JSON status")
            raw = response.read(MAX_JSON + 1)
    except urllib.error.HTTPError as error:
        raise RuntimeError("GitHub JSON GET failed: HTTP " + str(error.code)) from None
    need(len(raw) <= MAX_JSON, "GitHub JSON response exceeds bound")
    return C.parse_json(raw)


def download(repo, record, target):
    need(type(record["size_in_bytes"]) is int and 0 < record["size_in_bytes"] <= 1024**3
         and re.fullmatch(r"sha256:[0-9a-f]{64}", record["digest"]), "Malformed artifact size/digest")
    try:
        response = urllib.request.build_opener(C.NoRedirect).open(
            get_request(repo, "/actions/artifacts/" + str(record["id"]) + "/zip"), timeout=45)
    except urllib.error.HTTPError as error:
        need(error.code in (302, 303, 307), "Artifact API redirect failed: HTTP " + str(error.code))
        location = error.headers.get("Location", "")
        error.close()
        url = urllib.parse.urlsplit(location)
        need(url.scheme == "https" and url.hostname and not url.username and not url.password,
             "Artifact redirect must be HTTPS without URL credentials")
        # The authenticated API request is never reused or forwarded to storage.
        request = urllib.request.Request(location, method="GET",
            headers={"User-Agent": "mouse60-publication-readonly-audit"})
        try:
            response = urllib.request.urlopen(request, timeout=60)
        except Exception as error:
            raise RuntimeError("Anonymous artifact transfer failed: " + type(error).__name__) from None
    digest, count = hashlib.sha256(), 0
    deadline = time.monotonic() + 1200
    with response, target.open("xb") as output:
        need(response.status == 200, "Artifact transfer did not return HTTP200")
        while chunk := response.read(1024 * 1024):
            need(time.monotonic() < deadline, "Artifact transfer exceeded total deadline")
            count += len(chunk)
            need(count <= record["size_in_bytes"], "Artifact is larger than its exact API size")
            digest.update(chunk)
            output.write(chunk)
    need(count == record["size_in_bytes"] and "sha256:" + digest.hexdigest() == record["digest"],
         "Artifact full bytes differ from API digest/size")


def artifact_pin(record):
    return {"id": record["id"], "name": record["name"], "size": record["size_in_bytes"],
            "sha256": record["digest"].removeprefix("sha256:")}


def successful_run(repo, run_id, attempt, commit, workflow, branch):
    run = api(repo, "/actions/runs/" + str(run_id))
    need(run["id"] == run_id and run["run_attempt"] == attempt and run["head_sha"] == commit
         and run["path"] == workflow and run["head_branch"] == branch
         and run["event"] in ("push", "workflow_dispatch")
         and run["repository"]["full_name"] == run["head_repository"]["full_name"] == repo
         and run["status"] == "completed" and run["conclusion"] == "success",
         "Whole current run is not the exact completed successful attempt")
    return run


def successful_job(job, run, name, runner):
    need(job["run_id"] == run["id"] and job["run_attempt"] == run["run_attempt"]
         and job["head_sha"] == run["head_sha"] and job["name"] == name and job["labels"] == [runner]
         and job["status"] == "completed" and job["conclusion"] == "success",
         "Publisher job source/attempt/runner/result differs: " + name)
    need(job["steps"] and all(step["status"] == "completed" and step["conclusion"] == "success"
                             for step in job["steps"]), "Required publisher step did not succeed: " + name)


def bind_artifact(record, expected, run, job, P):
    P.verify_artifact_record(record, expected, run, job)
    need(record["workflow_run"]["head_branch"] == run["head_branch"], "Artifact branch differs")
    need(datetime.fromisoformat(job["started_at"]) <= datetime.fromisoformat(record["created_at"])
         <= datetime.fromisoformat(record["updated_at"]) <= datetime.fromisoformat(job["completed_at"]),
         "Artifact producer timestamps differ")


def prefix_members(review, prefix):
    return {name[len(prefix):]: item for name, item in review["archiveMembers"].items() if name.startswith(prefix)}


def verify_originals(publisher):
    checked = {}
    for name, expected in ORIGINAL38["files"].items():
        if name in PIN_PATHS:
            continue
        path = publisher / name
        need(path.is_file() and not path.is_symlink(), "Missing immutable publisher input: " + name)
        raw = path.read_bytes()
        need(len(raw) == expected["size"] and blob(raw) == expected["gitBlob"],
             "An original publisher38 input changed: " + name)
        record = C.git(publisher, "ls-tree", "HEAD", "--", name).decode().strip().split()
        need(len(record) >= 3 and record[:3] == [expected["mode"], "blob", expected["gitBlob"]],
             "An original publisher input mode/blob differs: " + name)
        checked[name] = {"gitBlob": expected["gitBlob"], "size": len(raw),
                         "sha256": hashlib.sha256(raw).hexdigest()}
    need(len(checked) == 35, "Original publisher35 non-pin coverage differs")
    need(sha(publisher / WORKFLOW) == WORKFLOW_SHA, "Reconstructed reviewed Mac workflow changed")
    return checked


def source_inputs(directory, source, pin):
    review_path, maps_path = directory / "mac-review.json", directory / "archive-review.json"
    need(sha(review_path) == SOURCE_REVIEW_SHA and sha(maps_path) == SOURCE_ARCHIVES_SHA,
         "Accepted Source21 report or complete artifact member maps differ")
    review, maps = C.read_json(review_path), C.read_json(maps_path)
    need(review["schema"] == "mouse60-macos-artifact-audit/v1" and review["passed"] is True
         and review["source"] == SOURCE and review["tree"] == SOURCE_TREE
         and review["run"] == SOURCE_RUN and review["attempt"] == SOURCE_ATTEMPT,
         "Source acceptance identity differs")
    need(pin["source"] == SOURCE and pin["run"] == SOURCE_RUN and pin["attempt"] == SOURCE_ATTEMPT
         and pin["workflowSha256"] == review["sourceWorkflowSha256"], "Mac source pin differs from accepted Source21")
    exact(pin["files"]["macos"], review["candidateFiles"], "accepted candidate member pins")
    for key, source_key in (("macos-candidate", "candidate"), ("macos", "native")):
        expected = review["artifacts"][source_key]
        exact({k: pin["artifacts"][key][k] for k in expected}, expected, "accepted source artifact")
    for name, expected in review["originalReaderSha256"].items():
        path = source / "tools" / name
        need(sha(path) == expected and path.read_bytes() == C.git(source, "show", SOURCE + ":tools/" + name),
             "Exact source reader dependency changed: " + name)
    return review, maps


def android_review(proof_path, output, P, F):
    proof = C.read_json(proof_path)
    fields = {"schema", "repository", "publisher", "workflow", "branch", "run", "attempt",
              "job", "jobName", "artifact", "member", "reportSHA256"}
    need(set(proof) == fields and proof["schema"] == "mouse60-reviewed-audit-output/v1",
         "Exact reviewed Android audit output binding required")
    need(proof["repository"] in ("jeep-jim/OSMINOG", REPO)
         and re.fullmatch(r"[0-9a-f]{40}", proof["publisher"])
         and re.fullmatch(r"[0-9a-f]{64}", proof["reportSHA256"])
         and proof["workflow"].startswith(".github/workflows/")
         and proof["workflow"].endswith((".yml", ".yaml")), "Android audit origin binding is malformed")
    need(set(proof["artifact"]) == {"id", "name", "size", "sha256"},
         "Closed reviewed Android audit artifact identity required")
    P.validate_file_pin({key: proof["artifact"][key] for key in ("size", "sha256")})
    for key in ("run", "attempt", "job"):
        need(type(proof[key]) is int and proof[key] > 0, "Exact Android audit identity required")
    repo = proof["repository"]
    run = successful_run(repo, proof["run"], proof["attempt"], proof["publisher"], proof["workflow"], proof["branch"])
    job = api(repo, "/actions/jobs/" + str(proof["job"]))
    successful_job(job, run, proof["jobName"], "ubuntu-22.04")
    record = api(repo, "/actions/artifacts/" + str(proof["artifact"]["id"]))
    bind_artifact(record, proof["artifact"], run, job, P)
    archive = output / "android-accepted-audit.zip"
    download(repo, record, archive)
    members = C.verify_extract(archive, output / "android-accepted-audit", record)
    name = proof["member"]
    need(name in members["archiveMembers"], "Reviewed Android report absent from exact audit artifact")
    report_path = output / "android-accepted-audit" / name
    need(sha(report_path) == proof["reportSHA256"], "Android audit report bytes differ")
    report = C.read_json(report_path)
    need(report["schema"] == "mouse60-signed-preparation-audit/v1" and report["passed"] is True
         and report["source"] == SOURCE, "Signed Android audit is not an accepted Source21 result")
    expected_checks = {"original37UnchangedAndOnlyReviewedPreparePinChanged", "fullSealedZipCRCAndMemberMap",
                       "sealedReceiptAndOmittedUnsignedReference", "exactFullUnsignedSourceRestored",
                       "originalSignedPackageAndNativeUpgradeReaders", "feedsUnchangedAnd60Unpublished",
                       "immutableCheckoutsAfterReaders"}
    need(set(report["checks"]) == expected_checks and all(value is True for value in report["checks"].values())
         and report["errors"] == [] and report["signedOrResignedByAudit"] is False
         and report["publishedByAudit"] is False and report["activatedPinByAudit"] is False
         and report["physicalPhoneVerified"] is False and report["physicalTvVerified"] is False
         and report["fullAcceptance"] is False, "Sealed Android review checks or scope are incomplete")
    F.validate_anchor(report["anchor"])
    need(report["publisher"] == report["anchor"]["publisher"] and report["run"] == report["anchor"]["run"]
         and report["attempt"] == report["anchor"]["attempt"]
         and report["artifactId"] == report["anchor"]["artifact"]["id"], "Android audit anchor/provenance differs")
    package = report["anchor"]["artifact"]["files"]["release/Mouse-Home-6.0.60-Android.apk"]
    need(all(report["signedPackage"].get(k) == v for k, v in package.items())
         and report["signedPackage"].get("signerSha256") == "d0f552cda0525bb67de53c8dabd5452f3ad84afe5f0bc2746d506f310f4497bf",
         "Accepted signed Android package differs")
    C.write_json(output / "android-review-origin.json",
                 {"binding": proof, "run": run, "job": job, "artifact": record,
                  "report": plain_identity(report_path), "archiveVerified": True})
    return report


def native_read(source, raw, package, execution, output, label):
    native = C.module(source, "mouse660-macos-native.py").verify(
        raw / "mouse60-native", package=package, source_tree=source, expected=SOURCE_BINDING)
    need(native["execution"] == execution and len(native["artifacts"]) == 48
         and len(native["sourceFileHashes"]) == 73, "Native execution or inventory differs: " + label)
    for name, expected in native["sourceFileHashes"].items():
        need(hashlib.sha256(C.git(source, "show", SOURCE + ":" + name)).hexdigest() == expected,
             "Native source fingerprint differs: " + name)
    upgrade = C.module(source, "mouse660-upgrade-evidence.py").verify(
        raw / "upgrades/mac59", "darwin", "6.0.59", C.identity(package))
    need(len(upgrade["raw"]) == 20, "Actual Mac59 raw upgrade inventory differs")
    envelope = {"schema": "mouse-mac59-upgrade-acceptance/v1", "passed": True, "actual59Upgrade": True,
                "physicalUserDeviceVerified": False, **upgrade}
    exact(envelope, C.read_json(raw / "upgrades/mac59/upgrade-acceptance.json"), "archived Mac59 acceptance")
    avatar = C.module(source, "mouse660-avatar-native.py").verify(
        raw / "mouse60-avatars", package, source, SOURCE_BINDING, execution)
    for name, expected in C.read_json(raw / "mouse60-avatars/avatar-package-inspection.json")["sourceFileHashes"].items():
        need(hashlib.sha256(C.git(source, "show", SOURCE + ":desktop/" + name)).hexdigest() == expected,
             "Avatar source fingerprint differs")
    for suffix, data in (("native", native), ("upgrade", envelope), ("avatar", avatar)):
        C.write_json(output / (label + "-" + suffix + ".json"), data)
    return {"macos": plain_identity(raw / "mouse60-native/summary.json"),
            "avatars": plain_identity(raw / "mouse60-avatars/avatar-summary.json"), "actual59Upgrade": envelope}


def provenance_pair(value, record, job):
    need(value["artifact"]["id"] == record["id"] and value["artifact"]["name"] == record["name"]
         and value["artifact"]["size_in_bytes"] == record["size_in_bytes"]
         and value["artifact"]["digest"] == record["digest"], "Receipt artifact provenance differs")
    for key in ("id", "run_id", "run_attempt", "head_sha", "name", "labels", "status", "conclusion"):
        exact(value["job"][key], job[key], "receipt producer job " + key)


def registry_at(commit):
    record = api(REPO, "/git/commits/" + commit)
    need(record["sha"] == commit, "Registry commit differs")
    tree = api(REPO, "/git/trees/" + record["tree"]["sha"] + "?recursive=1")
    need(tree["sha"] == record["tree"]["sha"] and tree["truncated"] is False, "Incomplete registry tree")
    entries = tree["tree"]
    need(len({item["path"] for item in entries}) == len(entries), "Duplicate registry path")
    return {"commit": commit, "tree": tree["sha"],
            "blobs": {item["path"]: item["sha"] for item in entries if item["type"] == "blob"},
            "leaves": {item["path"]: [item["mode"], item["type"], item["sha"]]
                       for item in entries if item["type"] != "tree"}}, record


def public_file(url, expected, target, P):
    # Exact release URL has already passed the unchanged release metadata reader.
    P.validate_file_pin(expected)
    parsed = urllib.parse.urlsplit(url)
    need(parsed.scheme == "https" and parsed.hostname == "github.com"
         and parsed.path.startswith("/" + REPO + "/releases/download/")
         and not parsed.query and not parsed.fragment, "Unexpected public release asset URL")
    request = urllib.request.Request(url, headers={"User-Agent": "mouse60-publication-readonly-audit",
                                                  "Cache-Control": "no-cache"}, method="GET")
    digest, size = hashlib.sha256(), 0
    deadline = time.monotonic() + 900
    with urllib.request.urlopen(request, timeout=60) as response, target.open("xb") as stream:
        destination = urllib.parse.urlsplit(response.geturl())
        need(response.status == 200 and destination.scheme == "https"
             and (destination.hostname in ("github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com")
                  or (destination.hostname or "").endswith(".githubusercontent.com")),
             "Public asset changed to an unapproved origin")
        while block := response.read(1024 * 1024):
            need(time.monotonic() < deadline, "Public proof download exceeded total deadline")
            size += len(block)
            need(size <= expected["size"], "Public release asset is oversized")
            digest.update(block)
            stream.write(block)
    exact({"size": size, "sha256": digest.hexdigest()}, expected, "downloaded public release asset")


def archived_website(directory, receipt, anchor, P, S):
    result = C.read_json(directory / "public-downloads.json")
    P.verify_macos_website_result(result, anchor)
    exact(result["androidPreparation"], receipt["androidPreparation"]["receipt"], "archived website Android preparation")
    unchanged = {}
    feeds = {"macos": P.KINDS["macos"]["feed"], "windows": "platforms/windows/mouse-x64/latest.json",
             "linux": "platforms/linux/mouse-x64/latest.json", "android": "channels/mouse/home-android.json",
             "androidTv": P.TV_FEED}
    for kind, path in feeds.items():
        before, after = directory / (kind + "-feed-before.json"), directory / (kind + "-feed-after.json")
        need(before.read_bytes() == after.read_bytes(), "Archived website feed changed during downloads")
        need(blob(before.read_bytes()) == receipt["registryAfter"]["blobs"][path], "Archived website feed blob differs")
        feed = C.read_json(before)
        if kind == "macos":
            exact(feed, receipt["feedIntent"]["feeds"]["macos"], "selected archived feed")
            need((directory / "macos-feed.json").read_bytes() == before.read_bytes(), "Initial selected feed differs")
        else:
            need(blob(before.read_bytes()) == receipt["registryBefore"]["blobs"][path], "Preserved feed differs")
            unchanged[kind] = feed
    expected = S.expected_catalog(receipt, unchanged)
    before, after = C.read_json(directory / "downloads.json"), C.read_json(directory / "downloads-after.json")
    for catalog in (before, after):
        S.validate_catalog(catalog, expected)
        S.validate_television_catalog(catalog, unchanged["androidTv"])
    S.compare_catalog(before, after)
    S.validate_script((directory / "downloads-current.js").read_bytes(), before)
    S.validate_script((directory / "downloads-current-after.js").read_bytes(), after)
    pages = {item["url"]: item for item in result["pages"]}
    need(len(result["pages"]) == len(pages) == 3, "Archived visible-page inventory differs")
    for path, name in (("/", "root.html"), ("/ru/", "ru.html"), ("/en/", "en.html")):
        raw = (directory / name).read_bytes()
        S.validate_page(raw, expected, path)
        row = pages["https://mouse.black" + path]
        need(row["sha256"] == hashlib.sha256(raw).hexdigest() and row["visibleDownloadsVerified"] is True,
             "Archived website page hash differs")
    return result


def emit(path, root, kind):
    raw = path.read_bytes()
    name = path.relative_to(root).as_posix()
    encoded = base64.b64encode(raw).decode("ascii")
    parts = [encoded[i:i + 6000] for i in range(0, len(encoded), 6000)]
    meta = {"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(), "parts": len(parts)}
    prefix = "MOUSE60_MAC_PUBLICATION_" + kind
    print(prefix + "_BEGIN " + json.dumps(meta, separators=(",", ":")), flush=True)
    for index, data in enumerate(parts):
        print(prefix + "_PART " + json.dumps({"name": name, "index": index, "data": data}, separators=(",", ":")), flush=True)
    print(prefix + "_END " + json.dumps(meta, separators=(",", ":")), flush=True)


def stage_reports(output, report, images):
    # Large raw registry/receipt files remain complete in the uploaded artifact.
    # Every primary review/reader result is emitted in full; no truncated JSON.
    selected = [output / name for name in ("source-native.json", "source-upgrade.json", "source-avatar.json",
                "fresh-native.json", "fresh-upgrade.json", "fresh-avatar.json",
                "public-assets.json", "archived-website-review.json", "current-website-review.json",
                "macos-published-anchor.json")]
    selected = [path for path in selected if path.exists()]
    budget = 3 * 1024**2
    need(sum(path.stat().st_size for path in selected) + len(C.json_bytes(report)) <= budget,
         "Complete primary review reports exceed bounded log budget")
    report["pngLogExport"] = {"status": "complete", "rawLogBudgetBytes": budget,
                              "visualReviewPerformedByHelper": False}
    if sum(path.stat().st_size for path in selected + images) + len(C.json_bytes(report)) > budget:
        report["pngLogExport"]["status"] = "deferred-budget"
    C.write_json(output / "mac-publication-review.json", report)
    for path in selected + [output / "mac-publication-review.json"]:
        emit(path, output, "JSON")
    if report["pngLogExport"]["status"] == "complete":
        for path in images:
            emit(path, output, "PNG")
    else:
        print("MOUSE60_MAC_PUBLICATION_PNG_DEFERRED " +
              json.dumps(report["selectedPngFiles"], separators=(",", ":")), flush=True)


def audit(args):
    source, publisher, output = args.source.resolve(), args.publisher.resolve(), args.output.resolve()
    need(not output.is_relative_to(source) and not output.is_relative_to(publisher),
         "Audit output must be outside immutable source and publisher checkouts")
    need(not output.exists(), "A new empty output directory is required")
    output.mkdir(parents=True)
    args.output_created_by_audit = True
    C.checkout_identity(source, SOURCE, SOURCE_TREE)
    commit = api(REPO, "/git/commits/" + args.publisher_sha)
    need(commit["sha"] == args.publisher_sha and commit["tree"]["sha"] == args.publisher_tree,
         "Exact reviewed publisher commit/tree required")
    C.checkout_identity(publisher, args.publisher_sha, args.publisher_tree)
    originals = verify_originals(publisher)
    P = load_module(publisher / "tools/mouse660-macos-publish.py", "readonly_mac_publisher")
    S = load_module(publisher / "tools/mouse660-macos-site.py", "readonly_mac_site")
    F = P.android_preflight()
    pin = P.configure(publisher / P.PIN_PATH)
    source_review, source_maps = source_inputs(args.source_review.resolve(), source, pin)
    android = android_review(args.android_review_proof.resolve(), output, P, F)
    exact(android["anchor"], pin["androidPrepared"], "reviewed Android preparation anchor in Mac pin")
    need(sha(publisher / "tools/mouse660-android-prepare-pin.json") == android["preparePinSHA256"],
         "Mac publisher changed the reviewed Android preparation pin")
    run = successful_run(REPO, args.run, args.attempt, args.publisher_sha, WORKFLOW, BRANCH)
    need(run["head_commit"]["id"] == args.publisher_sha and run["head_commit"]["tree_id"] == args.publisher_tree,
         "Publisher run head tree differs")
    jobs_record = api(REPO, "/actions/runs/" + str(args.run) + "/attempts/" + str(args.attempt) + "/jobs?per_page=100")
    need(jobs_record["total_count"] == len(jobs_record["jobs"]) == 5, "All five publisher jobs are required")
    jobs = {}
    for name, runner in JOBS.items():
        rows = [job for job in jobs_record["jobs"] if job["name"] == name]
        need(len(rows) == 1, "Publisher job is absent or duplicated: " + name)
        successful_job(rows[0], run, name, runner)
        jobs[name] = rows[0]
    for first, second in (("preflight", "prepare"), ("prepare", "fresh-macos"),
                          ("fresh-macos", "publish"), ("publish", "website")):
        need(jobs[first]["completed_at"] <= jobs[second]["started_at"], "Publication stage order differs")
    artifact_record = api(REPO, "/actions/runs/" + str(args.run) + "/artifacts?per_page=100")
    need(artifact_record["total_count"] == len(artifact_record["artifacts"]), "Incomplete publisher artifact listing")
    records, archives = {}, {}
    for kind, (prefix, producer) in ARTIFACTS.items():
        rows = [row for row in artifact_record["artifacts"] if row["name"] == prefix + str(args.attempt)]
        need(len(rows) == 1, "Exact same-attempt publisher artifact is absent or duplicated")
        record = rows[0]
        bind_artifact(record, artifact_pin(record), run, jobs[producer], P)
        archive = output / (kind + ".zip")
        download(REPO, record, archive)
        records[kind] = record
        archives[kind] = C.verify_extract(archive, output / kind, record)
    C.write_json(output / "publisher-run.json", run)
    C.write_json(output / "publisher-jobs.json", jobs_record)
    C.write_json(output / "publisher-artifacts.json", artifact_record)
    C.write_json(output / "publisher-archive-review.json", archives)
    prepared, fresh = output / "prepared", output / "fresh"
    exact(C.read_json(prepared / "reviewed-pin.json"), pin, "prepared reviewed Mac pin")
    exact(prefix_members(archives["prepared"], "candidates/macos/"), source_review["candidateFiles"],
          "prepared candidate exact member map")
    exact(prefix_members(archives["prepared"], "proofs/macos/"), source_maps["native"]["archiveMembers"],
          "prepared raw source evidence exact member map")
    roots = {"reviewed-pin.json", "android-preparation.json", "source-provenance.json", "prepared.json", "public-services.json"}
    extra = set(archives["prepared"]["archiveMembers"]) - roots
    need(all(name.startswith(("candidates/macos/", "proofs/macos/")) for name in extra)
         and roots <= set(archives["prepared"]["archiveMembers"]), "Prepared archive root membership differs")
    package = prepared / "candidates/macos" / P.KINDS["macos"]["package"]
    P.verify_candidate("macos", prepared / "candidates/macos", pin)
    preparation = C.read_json(prepared / "android-preparation.json")
    F.validate_before_macos(preparation, android["anchor"], SOURCE)
    source_checks = native_read(source, prepared / "proofs/macos", package, SOURCE_BINDING, output, "source")
    source_checks["androidPreparation"] = plain_identity(prepared / "android-preparation.json")
    staged = C.read_json(prepared / "prepared.json")
    exact(staged, {"pass": True, "scope": "macos", "source": SOURCE, "sourceRun": SOURCE_RUN,
                  "sourceAttempt": SOURCE_ATTEMPT, "nativeSummaries": source_checks}, "prepared raw verification summary")
    source_provenance = P.source_provenance(pin)
    exact(C.read_json(prepared / "source-provenance.json"), source_provenance, "prepared source provenance")
    execution = {"sha": args.publisher_sha, "runId": str(args.run), "attempt": str(args.attempt)}
    fresh_checks = native_read(source, fresh, package, execution, output, "fresh")
    receipt_path = output / "publication/receipt.json"
    need(set(archives["publication"]["archiveMembers"]) == {"receipt.json", "public-services.json"},
         "Publication artifact must contain the complete receipt and actual public-services proof")
    for path in (prepared / "public-services.json", output / "publication/public-services.json"):
        readiness = C.read_json(path)
        need(readiness["ready"] is True and readiness["identity"]["pinnedIssuerMatches"] is True
             and readiness["identity"]["connectionRequestsReady"] is True
             and readiness["identity"]["avatarPresetsReady"] is True and readiness["stun"]["ok"] is True
             and all(readiness[key]["ok"] is True for key in ("website", "identity", "broker"))
             and all(readiness[key] == 0 for key in ("accountsCreated", "transferRoomsCreated", "filesUploaded")),
             "Actual preparation/publication public readiness proof differs")
    receipt = C.read_json(receipt_path)
    S.validate_receipt(receipt, args.publisher_sha, args.run, args.attempt)
    exact(receipt["pin"], pin, "publication reviewed pin")
    need(receipt["source"] == SOURCE and receipt["sourceRun"] == SOURCE_RUN
         and receipt["sourceAttempt"] == SOURCE_ATTEMPT and receipt["physicalTVVerified"] is False,
         "Publication source or fixture scope differs")
    exact(receipt["sourceProvenance"], source_provenance, "publication source provenance")
    provenance_pair(receipt["preparedProvenance"], records["prepared"], jobs["prepare"])
    provenance_pair(receipt["fresh"]["macos"]["provenance"], records["fresh"], jobs["fresh-macos"])
    exact(receipt["fresh"]["macos"]["summary"], fresh_checks["macos"], "fresh native receipt digest")
    exact(receipt["fresh"]["macos"]["avatars"], fresh_checks["avatars"], "fresh avatar receipt digest")
    exact(receipt["fresh"]["macos"]["actual59Upgrade"], fresh_checks["actual59Upgrade"], "fresh actual Mac59 raw upgrade")
    exact(receipt["androidPreparation"]["receipt"], preparation, "published Android preparation receipt")
    exact(receipt["androidPreparation"]["receiptIdentity"], plain_identity(prepared / "android-preparation.json"),
          "published Android preparation receipt digest")
    android_provenance = F.provenance(android["anchor"], P.android_publisher())
    exact(receipt["androidPreparation"]["provenance"], android_provenance, "published sealed Android origin")
    for state_key in ("registryBefore", "registryAfter"):
        state, record = registry_at(receipt[state_key]["commit"])
        exact(state, receipt[state_key], "actual registry " + state_key)
        if state_key == "registryAfter":
            need([parent["sha"] for parent in record["parents"]] == [receipt["registryBefore"]["commit"]],
                 "Feed publication did not use the exact single prior parent")
    P.validate_previous_registry(receipt["registryBefore"], pin)
    P.check_registry_change(receipt["registryBefore"], receipt["registryAfter"], receipt["feedIntent"]["blobs"], "macos")
    need(receipt["feedIntent"]["parent"] == receipt["registryBefore"]["commit"]
         and receipt["feedIntent"]["commit"] == receipt["registryAfter"]["commit"], "Feed intent commits differ")
    current_registry = P.registry_state()
    exact(current_registry["blobs"], receipt["registryAfter"]["blobs"], "current registry files")
    exact(current_registry["leaves"], receipt["registryAfter"]["leaves"], "current registry modes and leaves")
    predecessors = {tag: P.release_snapshot(tag) for tag in P.PREDECESSOR_TAGS}
    exact(predecessors, receipt["predecessorsBefore"], "all preserved predecessor release snapshots")
    definition = P.KINDS["macos"]
    release = api(REPO, "/releases/tags/" + definition["tag"])
    published = receipt["releases"]["macos"]
    need(published["published"] is True and release["id"] == published["id"], "Published release ID differs")
    payload = published["payload"]
    names = {definition["package"], "Mouse-Browser-6.0.60-mac-arm64.zip", "mouse-build.json",
             "source-SHA256SUMS.txt", "Quadro-Browser-6.0.60-mac-arm64.dmg",
             "mouse60-macos-source-evidence.zip", "mouse60-macos-publisher-evidence.zip",
             "verification-evidence.json", "README-Mouse-6.0.60.txt", "SHA256SUMS.txt"}
    need(set(payload) == names, "Public release payload membership differs")
    for name, expected in source_review["candidateFiles"].items():
        exact(payload["source-SHA256SUMS.txt" if name == "SHA256SUMS" else name], expected, "public source asset identity")
    exact(payload["Quadro-Browser-6.0.60-mac-arm64.dmg"], payload[definition["package"]], "legacy DMG alias identity")
    P.verify_release(release, "macos", args.publisher_sha, payload, False)
    P.validate_release_tag(api(REPO, "/git/ref/tags/" + definition["tag"]), definition["tag"], args.publisher_sha)
    snapshot = P.release_snapshot(definition["tag"], args.publisher_sha)
    for key in ("id", "tag_name", "target_commitish", "name", "body", "draft", "prerelease", "published_at"):
        exact(snapshot[key], published["release"][key], "archived release stable field " + key)
    exact(snapshot["tagObject"], published["tagObject"], "archived release tag object")
    assets = {item["name"]: item for item in release["assets"]}
    need(set(published["publicAssets"]) == names, "Archived public asset verification is incomplete")
    public = {}
    for name in sorted(names):
        public[name] = P.anonymous_asset(assets[name]["browser_download_url"], payload[name])
        exact(published["publicAssets"][name], public[name], "archived complete public asset proof")
    C.write_json(output / "public-assets.json", public)
    asset_dir = output / "public-raw"
    asset_dir.mkdir()
    public_archives = {}
    for name, expected_members in (
            ("mouse60-macos-source-evidence.zip", source_maps["native"]["archiveMembers"]),
            ("mouse60-macos-publisher-evidence.zip", archives["fresh"]["archiveMembers"])):
        target = asset_dir / name
        public_file(assets[name]["browser_download_url"], payload[name], target, P)
        record = {"id": assets[name]["id"], "name": name, "size_in_bytes": payload[name]["size"],
                  "digest": "sha256:" + payload[name]["sha256"]}
        checked = C.verify_extract(target, asset_dir / name.removesuffix(".zip"), record)
        exact(checked["archiveMembers"], expected_members, "public proof ZIP complete member mapping")
        public_archives[name] = checked
    for name in ("verification-evidence.json", "README-Mouse-6.0.60.txt", "SHA256SUMS.txt"):
        public_file(assets[name]["browser_download_url"], payload[name], asset_dir / name, P)
    verification = C.read_json(asset_dir / "verification-evidence.json")
    exact(verification, {"source": SOURCE, "run": SOURCE_RUN, "attempt": SOURCE_ATTEMPT,
                         "publisher": args.publisher_sha, "freshNative": receipt["fresh"]["macos"], "pin": pin,
                         "physicalPhoneVerified": False, "fullAcceptance": False}, "public verification receipt")
    need((asset_dir / "README-Mouse-6.0.60.txt").read_text() == release["body"], "Public release notes differ")
    sums = "".join(payload[name]["sha256"] + "  " + name + "\n" for name in sorted(names - {"SHA256SUMS.txt"}))
    need((asset_dir / "SHA256SUMS.txt").read_text() == sums, "Public complete checksum manifest differs")
    C.write_json(output / "public-proof-archive-review.json", public_archives)
    C.write_json(output / "release-snapshot.json", snapshot)
    C.write_json(output / "preserved-predecessor-snapshots.json", predecessors)
    anchor = {"publisher": args.publisher_sha, "source": SOURCE, "sourceRun": SOURCE_RUN,
              "sourceAttempt": SOURCE_ATTEMPT, "releaseId": release["id"],
              "feedBlob": receipt["feedIntent"]["blobs"][definition["feed"]],
              "package": source_review["candidateFiles"][definition["package"]],
              "releaseSnapshotSHA256": P.json_sha(snapshot), "publicationReceiptSHA256": sha(receipt_path),
              "website": {"run": args.run, "attempt": args.attempt, "job": jobs["website"]["id"],
                          "artifact": artifact_pin(records["website"])}}
    P.validate_macos_publication_pin(anchor)
    site_archived = archived_website(output / "website", receipt, anchor, P, S)
    # This unchanged reader performs only anonymous metadata/package GET/HEAD/range
    # checks and local report writes. It does not build, sign or launch the app.
    subprocess.run([sys.executable, "-B", str(publisher / "tools/mouse660-macos-site.py"),
                    "--receipt", str(receipt_path), "--output", str(output / "website-replay"),
                    "--publisher", args.publisher_sha, "--run", str(args.run), "--attempt", str(args.attempt)],
                   check=True, timeout=1800)
    current_site = C.read_json(output / "website-replay/public-downloads.json")
    P.verify_macos_website_result(current_site, anchor)
    exact(current_site["androidPreparation"], preparation, "live website Android preparation")
    C.write_json(output / "archived-website-review.json", site_archived)
    C.write_json(output / "current-website-review.json", current_site)
    final_run = successful_run(REPO, args.run, args.attempt, args.publisher_sha, WORKFLOW, BRANCH)
    for key in ("id", "run_attempt", "head_sha", "path", "status", "conclusion"):
        exact(final_run[key], run[key], "publisher lifecycle after audit")
    exact(P.release_snapshot(definition["tag"], args.publisher_sha), snapshot, "release snapshot after public downloads")
    final_registry = P.registry_state()
    exact(final_registry["blobs"], current_registry["blobs"], "registry after public downloads")
    exact(final_registry["leaves"], current_registry["leaves"], "registry leaves after public downloads")
    C.checkout_identity(source, SOURCE, SOURCE_TREE)
    C.checkout_identity(publisher, args.publisher_sha, args.publisher_tree)
    # Observation is retained only as diagnostic data; never a substitute gate.
    observation = None
    if (fresh / "macos-observation/wrapper.json").is_file():
        diagnostic = C.read_json(fresh / "macos-observation/wrapper.json")
        observation = {"wrapper": plain_identity(fresh / "macos-observation/wrapper.json"),
                       "nativeExitCode": diagnostic.get("nativeExitCode"),
                       "observerReady": diagnostic.get("observerReady"),
                       "diagnosticsFailure": diagnostic.get("diagnosticsFailure"),
                       "authoritativeAcceptance": False}
    captures = C.read_json(fresh / "upgrades/mac59/mouse-637-update-button.json")["native"]["result"]["captures"]
    images = [fresh / "mouse60-native/read-chrome-light-rounded.png", fresh / "mouse60-native/read-chrome-dark-square.png",
              fresh / "mouse60-avatars/avatar-write-first-light.png",
              fresh / "upgrades/mac59" / captures[0]["filename"]]
    for path in images:
        name = path.relative_to(fresh).as_posix()
        need(name in archives["fresh"]["archiveMembers"] and path.is_file() and not path.is_symlink()
             and path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"), "Verified fresh native PNG missing")
        exact(plain_identity(path), archives["fresh"]["archiveMembers"][name], "fresh original PNG digest")
    report = {"schema": SCHEMA, "passed": True, "source": SOURCE, "sourceTree": SOURCE_TREE,
              "sourceRun": SOURCE_RUN, "sourceAttempt": SOURCE_ATTEMPT,
              "publisher": args.publisher_sha, "publisherTree": args.publisher_tree,
              "repository": REPO, "run": args.run, "attempt": args.attempt,
              "checkedAt": datetime.now(timezone.utc).isoformat(), "auditHelper": C.identity(Path(__file__)),
              "commonHelper": C.identity(args.common), "workflowSha256": WORKFLOW_SHA,
              "acceptedSourceReviewSHA256": SOURCE_REVIEW_SHA, "acceptedSourceMapsSHA256": SOURCE_ARCHIVES_SHA,
              "originalPublisherFiles": originals, "allFiveSameAttemptJobsSuccessful": True,
              "allRequiredStepsSuccessful": True, "allFourPublisherArchiveDigestsCrcAndMemberBytesVerified": True,
              "artifacts": {kind: artifact_pin(record) for kind, record in records.items()},
              "preparedRawSourceMembersEqualAcceptedSource": True, "sourceNativeReaders": "PASS",
              "freshNativeReaders": "PASS", "freshNativeInventoryFiles": 48, "freshNativeSourceFiles": 73,
              "freshActual59UpgradeRawRecords": 20, "archivedUpgradeReceiptTypeExact": True,
              "freshPublisherInstallVerified": True, "publicReleaseVerified": True,
              "allPublicAssetsFullBytesVerified": True, "publicProofArchivesMatchCompleteOriginalMemberMaps": True,
              "allPredecessorSnapshotsAndUnrelatedRegistryLeavesPreserved": True,
              "archivedWebsiteRawMetadataAndVisiblePagesVerified": True,
              "liveWebsiteOriginalReaderPassed": True, "androidPreparationAnchor": android["anchor"],
              "androidReviewBinding": C.read_json(args.android_review_proof),
              "publicationReceipt": plain_identity(receipt_path), "macosPublished": anchor,
              "passiveObservation": observation,
              "selectedPngFiles": [{"path": path.relative_to(output).as_posix(), **plain_identity(path)} for path in images],
              "physicalUserDeviceVerified": False, "physicalPhoneVerified": False, "physicalTVVerified": False,
              "fullAcceptance": False, "nativeExecutionPerformedByAudit": False, "publicationPerformedByAudit": False,
              "releasePinActivatedByAudit": False,
              "scope": "Read-only replay of the completed exact publisher run, raw native archives, release bytes and current website."}
    C.write_json(output / "macos-published-anchor.json", anchor)
    stage_reports(output, report, images)
    print("MOUSE60_MAC_PUBLICATION_AUDIT_PASS " + json.dumps(
        {"publisher": args.publisher_sha, "run": args.run, "attempt": args.attempt,
         "source": SOURCE, "reportSHA256": sha(output / "mac-publication-review.json"),
         "anchorSHA256": sha(output / "macos-published-anchor.json")}, separators=(",", ":")), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--publisher", type=Path, required=True)
    parser.add_argument("--publisher-sha", required=True)
    parser.add_argument("--publisher-tree", required=True)
    parser.add_argument("--run", type=int, required=True)
    parser.add_argument("--attempt", type=int, required=True)
    parser.add_argument("--source-review", type=Path, required=True)
    parser.add_argument("--android-review-proof", type=Path, required=True)
    parser.add_argument("--common", type=Path, default=Path(__file__).with_name("mouse660-source-audit-macos.py"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    need(re.fullmatch(r"[0-9a-f]{40}", args.publisher_sha) and re.fullmatch(r"[0-9a-f]{40}", args.publisher_tree)
         and args.run > 0 and args.attempt > 0, "Exact publisher commit/tree/run/attempt required")
    need(args.common.is_file() and not args.common.is_symlink() and sha(args.common) == COMMON_SHA,
         "Previously reviewed common audit helper bytes required")
    global C
    C = load_module(args.common.resolve(), "mac_source21_audit_common")
    try:
        audit(args)
    except BaseException as error:
        if getattr(args, "output_created_by_audit", False) and args.output.is_dir():
            result = {"schema": SCHEMA, "passed": False, "source": SOURCE, "publisher": args.publisher_sha,
                      "run": args.run, "attempt": args.attempt, "error": str(error)[:2000],
                      "nativeExecutionPerformedByAudit": False, "publicationPerformedByAudit": False}
            C.write_json(args.output / "mac-publication-review.json", result)
            # A failed rerun can never leave a seemingly accepted anchor output.
            anchor = args.output / "macos-published-anchor.json"
            if anchor.is_file() and not anchor.is_symlink():
                anchor.unlink()
            emit(args.output / "mac-publication-review.json", args.output, "JSON")
        raise


if __name__ == "__main__":
    main()
