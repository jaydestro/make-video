"""Optional Python 3.10+ helper for Azure public-cloud Foundry audio.

Uses Microsoft Entra ID through Azure CLI by default (recommended), or an API key
read from an environment variable when the account allows key authentication.
Import and --help are offline. Nothing installs tools, logs in, changes Azure
resources, prints keys, or selects a defaults profile. Only synthesize can
request inference, and each invocation requires --approve-synthesis.
"""

import argparse
import base64
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import wave


ARM_VERSION = "2024-10-01"
SPEECH_VERSION = "2025-03-01-preview"
AUDIENCE = "https://cognitiveservices.azure.com"
KEY_ENV = "AZURE_OPENAI_API_KEY"


class FoundryError(Exception):
    pass


def subscription_from_id(account_id):
    match = re.fullmatch(
        r"/subscriptions/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})"
        r"/resourceGroups/[A-Za-z0-9_.()-]+"
        r"/providers/Microsoft\.CognitiveServices/accounts/[A-Za-z0-9-]+",
        account_id,
    )
    if not match:
        raise FoundryError(
            "Expected an account ARM ID: /subscriptions/UUID/resourceGroups/NAME/"
            "providers/Microsoft.CognitiveServices/accounts/NAME."
        )
    return match.group(1)


def run_az(arguments, failure):
    executable = shutil.which("az")
    if not executable:
        raise FoundryError(
            "Setup needed: Azure CLI is missing. Install it separately, then run "
            "az login. This optional helper does not require gh, Bicep, or azd."
        )
    try:
        result = subprocess.run(
            [executable, *arguments, "--only-show-errors"],
            capture_output=True, text=True, encoding="utf-8", timeout=90, check=False,
        )
    except Exception:
        raise FoundryError(failure) from None
    if result.returncode:
        raise FoundryError(failure)
    return result.stdout


def arm_get(resource_id, subscription, failure):
    url = ("https://management.azure.com" + urllib.parse.quote(resource_id, safe="/")
           + "?api-version=" + ARM_VERSION)
    raw = run_az(
        ["rest", "--method", "GET", "--url", url,
         "--subscription", subscription, "--output", "json"],
        failure,
    )
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        raise FoundryError("Azure CLI returned invalid management-plane JSON.") from None
    if not isinstance(data, dict) or str(data.get("id", "")).lower() != resource_id.lower():
        raise FoundryError("Azure returned a different or unidentified resource; refusing to continue.")
    return data


def openai_endpoint(properties):
    endpoints = properties.get("endpoints") or {}
    if not isinstance(endpoints, dict):
        raise FoundryError("Setup needed: account OpenAI endpoints are unavailable.")
    endpoint = endpoints.get("OpenAI Language Model Instance API")
    if not endpoint:
        subdomain = properties.get("customSubDomainName")
        if not isinstance(subdomain, str) or not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", subdomain
        ):
            raise FoundryError("Setup needed: account has no usable OpenAI endpoint or custom subdomain.")
        endpoint = f"https://{subdomain}.openai.azure.com"
    return trusted_endpoint(endpoint)


def trusted_endpoint(endpoint):
    if not isinstance(endpoint, str) or not re.fullmatch(
        r"https://[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.openai\.azure\.com/?",
        endpoint, flags=re.IGNORECASE,
    ):
        raise FoundryError(
            "Refusing an untrusted OpenAI endpoint. Expected an HTTPS account host "
            "under openai.azure.com, without credentials, port, path, query, or fragment."
        )
    return endpoint.rstrip("/").lower()


def validate_deployment(deployment):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", deployment):
        raise FoundryError("Use a deployment name of 1-64 letters, digits, underscores, dots, or hyphens.")


def validate_key_env(name):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", name):
        raise FoundryError("Use an environment variable name such as AZURE_OPENAI_API_KEY for --api-key-env.")


def read_api_key(name):
    validate_key_env(name)
    key = os.environ.get(name, "")
    if not key:
        raise FoundryError(
            f"Set {name} to the account's API key in this environment, or use Microsoft Entra ID. "
            "Never paste keys into chat. Nothing was requested."
        )
    if not re.fullmatch(r"[\x21-\x7e]{16,512}", key):
        raise FoundryError(f"{name} does not contain a usable API key value. Nothing was requested.")
    return key


def credential_markers(credential):
    raw = credential.encode("ascii")
    quoted = urllib.parse.quote(credential, safe="")
    quoted_lower = re.sub(r"%[0-9A-F]{2}", lambda match: match.group().lower(), quoted)
    return {
        raw,
        credential.encode("utf-16le"),
        credential.encode("utf-16be"),
        raw.hex().encode("ascii"),
        raw.hex().upper().encode("ascii"),
        base64.b64encode(raw).rstrip(b"="),
        base64.urlsafe_b64encode(raw).rstrip(b"="),
        quoted.encode("ascii"),
        quoted_lower.encode("ascii"),
        json.dumps(credential, ensure_ascii=True)[1:-1].encode("ascii"),
    }


def inspect_target(account_id, deployment):
    subscription = subscription_from_id(account_id)
    validate_deployment(deployment)
    report = {}
    try:
        account = arm_get(
            account_id, subscription,
            "Could not read the account. Run az login and verify the subscription, "
            "account ARM ID, and management-plane read permission (for example Reader).",
        )
        properties = account.get("properties") or {}
        if not isinstance(properties, dict):
            raise FoundryError("Azure returned invalid account properties.")
        local_auth_disabled = properties.get("disableLocalAuth")
        if local_auth_disabled is not None and not isinstance(local_auth_disabled, bool):
            raise FoundryError("Azure returned invalid account authentication metadata.")
        report["account"] = {"disableLocalAuth": local_auth_disabled}
        endpoint = openai_endpoint(properties)
        report["account"]["endpoint_validated"] = True
        target = arm_get(
            account_id + "/deployments/" + deployment, subscription,
            "Setup needed: could not read the intended deployment. Verify it exists "
            "in this account, and check az login and management-plane read permission. "
            "A gpt-4o-mini-tts deployment must be provisioned separately.",
        )
        properties = target.get("properties") or {}
        if not isinstance(properties, dict) or not isinstance(properties.get("model"), dict):
            raise FoundryError("Setup needed: deployment model metadata is unavailable.")
        model = properties["model"]
        version = model.get("version")
        report["deployment"] = {
            "model_matches": model.get("name") == "gpt-4o-mini-tts",
            "version_present": isinstance(version, str) and bool(version.strip()),
            "ready": properties.get("provisioningState") == "Succeeded",
        }
        if not report["deployment"]["model_matches"] or not report["deployment"]["version_present"]:
            raise FoundryError("Setup needed: expected gpt-4o-mini-tts with an ARM-reported model version.")
        if not report["deployment"]["ready"]:
            raise FoundryError("Setup needed: the intended deployment must reach Succeeded before synthesis.")
        report["management_checks_passed"] = True
        report["inference_tested"] = False
        return subscription, endpoint
    finally:
        if report:
            print(json.dumps(report, indent=2))


def doctor(render_tools=False, auth="entra", key_env=KEY_ENV):
    report = {
        "python": {"version": sys.version.split()[0], "minimum": "3.10",
                   "supported": sys.version_info >= (3, 10)},
        "auth": auth,
        "azure_cli": {"available": bool(shutil.which("az"))},
    }
    cli = report["azure_cli"]
    if auth == "key":
        validate_key_env(key_env)
        present = bool(os.environ.get(key_env))
        report["api_key"] = {"environment_variable": key_env, "present": present,
                             "note": "Presence only; the value is never printed or validated against Azure."}
        if not present:
            report["api_key"]["action"] = (f"Set {key_env} in this environment yourself, "
                                           "or use Microsoft Entra ID. Never paste keys into chat.")
        cli["required_for_key_auth"] = False
        auth_ready = present
    else:
        cli["session_present"] = False
        if cli["available"]:
            try:
                raw = run_az(
                    ["account", "show", "--query", "{id:id,environmentName:environmentName}",
                     "--output", "json"],
                    "No usable Azure CLI account context. Run az login "
                    "(or az login --use-device-code), then rerun doctor.",
                )
                account = json.loads(raw)
                if not isinstance(account, dict) or not account.get("id"):
                    raise ValueError
                cli["session_present"] = True
                cli["public_cloud"] = account.get("environmentName") == "AzureCloud"
                cli["note"] = "Cached account context only; token validity and inference access are not tested."
                if not cli["public_cloud"]:
                    cli["action"] = "This helper supports Azure public cloud (AzureCloud) only."
            except (FoundryError, ValueError, TypeError):
                cli["action"] = "Run az login (or az login --use-device-code), then rerun doctor."
        else:
            cli["action"] = "Install Azure CLI separately, then run az login. No automatic installation or login."
        auth_ready = cli.get("public_cloud", False)
    if render_tools:
        report["optional_video_render_tools"] = {
            "required_for_foundry_audio": False,
            "ffmpeg": bool(shutil.which("ffmpeg")),
            "ffprobe": bool(shutil.which("ffprobe")),
        }
    ready = report["python"]["supported"] and auth_ready
    report["local_prerequisites_ready"] = ready
    print(json.dumps(report, indent=2))
    return 0 if ready else 1


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        if response is not None:
            response.close()
        raise FoundryError("Refusing HTTP redirect; no credential will be forwarded to another URL.")


def http_failure(status, auth="entra"):
    if not isinstance(status, int) or not 100 <= status <= 999:
        return "Speech request returned an invalid HTTP status; no automatic retry was made."
    if auth == "key":
        actions = {
            401: "Verify that the API key belongs to this account and endpoint.",
            403: "Key authentication may be disabled on this account, or network access is restricted. "
                 "Use Microsoft Entra ID or get approval before changing account settings.",
        }
    else:
        actions = {
            401: f"Run az login and verify the token audience is {AUDIENCE}.",
            403: "Verify the caller's inference role (for example Cognitive Services OpenAI User) "
                 "and account network access. Role changes must be approved separately.",
        }
    actions.update({
        404: "Verify the account endpoint, deployment name, and speech API version.",
        429: "Check deployment quota and rate limits; no automatic retry was made.",
    })
    if 300 <= status < 400:
        return "Refusing HTTP redirect; no credential will be forwarded to another URL."
    return f"Speech HTTP {status}: " + actions.get(
        status, "Check service availability and the selected API version; no automatic retry was made."
    )


def validate_wav(data):
    try:
        if (len(data) < 12 or data[:4] != b"RIFF" or data[8:12] != b"WAVE"
                or int.from_bytes(data[4:8], "little") + 8 != len(data)):
            raise ValueError
        with wave.open(io.BytesIO(data), "rb") as audio:
            frames = audio.getnframes()
            frame_size = audio.getnchannels() * audio.getsampwidth()
            if not frames or audio.getframerate() <= 0:
                raise ValueError
            if len(audio.readframes(frames + 1)) != frames * frame_size:
                raise ValueError
            return frames / audio.getframerate()
    except (ValueError, EOFError, RuntimeError, wave.Error):
        raise FoundryError("Speech returned an invalid, empty, unsupported, or truncated WAV; no output saved.") from None


def synthesize(args):
    if not args.approve_synthesis:
        raise FoundryError("Synthesis may incur charges. Explicit --approve-synthesis is required for this run.")
    if os.path.lexists(args.out):
        raise FoundryError("Output already exists; choose a fresh WAV path. Nothing was requested.")
    if not args.out.parent.is_dir():
        raise FoundryError("Output parent directory does not exist. Create it before requesting synthesis.")
    try:
        text = args.text_file.read_bytes().decode("utf-8")
    except (OSError, UnicodeError):
        raise FoundryError("Could not read the UTF-8 text file. Nothing was requested.") from None
    if not text.strip():
        raise FoundryError("The text file is empty. Nothing was requested.")
    if not re.fullmatch(r"[a-z][a-z0-9_-]*", args.voice):
        raise FoundryError("Use a built-in voice ID supported by the deployment, for example alloy.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:-preview)?", args.api_version):
        raise FoundryError("Use an explicit speech API version such as 2025-03-01-preview.")
    if args.auth == "key":
        if args.account_id or not args.endpoint:
            raise FoundryError("Key auth uses --endpoint https://NAME.openai.azure.com instead of --account-id.")
        validate_deployment(args.deployment)
        endpoint = trusted_endpoint(args.endpoint)
        credential = read_api_key(args.api_key_env)
        headers = {"api-key": credential}
    else:
        if args.endpoint or not args.account_id:
            raise FoundryError("Microsoft Entra auth uses --account-id; the endpoint is read from Azure.")
        subscription, endpoint = inspect_target(args.account_id, args.deployment)
        credential = run_az(
            ["account", "get-access-token", "--subscription", subscription,
             "--resource", AUDIENCE, "--query", "accessToken", "-o", "tsv"],
            "Could not obtain an inference token. Run az login and verify access to the target subscription.",
        ).strip()
        if not re.fullmatch(r"[A-Za-z0-9._~-]+", credential):
            raise FoundryError("Azure CLI returned no usable inference token. Run az login and retry explicitly.")
        headers = {"Authorization": "Bearer " + credential}
    markers = credential_markers(credential)
    text_bytes = text.encode("utf-8")
    if any(marker in text_bytes for marker in markers):
        raise FoundryError("Narration text contains the active credential. Nothing was requested.")
    arguments = (
        args.account_id, args.endpoint, args.deployment, args.voice, args.api_version,
        args.api_key_env, args.text_file, args.out,
    )
    if any(marker in str(value).encode("utf-8") for value in arguments if value is not None
           for marker in markers):
        raise FoundryError("A command argument contains the active credential. Nothing was requested.")
    url = (endpoint + "/openai/deployments/" + urllib.parse.quote(args.deployment, safe="")
           + "/audio/speech?" + urllib.parse.urlencode({"api-version": args.api_version}))
    url_bytes, endpoint_bytes = url.encode("ascii"), endpoint.encode("ascii")
    # Hostnames are canonicalized to lowercase, but URL paths remain case-sensitive.
    if any(marker in url_bytes or marker.lower() in endpoint_bytes for marker in markers):
        raise FoundryError("The request URL contains the active credential. Nothing was requested.")
    request = urllib.request.Request(
        url, method="POST",
        headers={**headers, "Content-Type": "application/json"},
        data=json.dumps({"model": args.deployment, "voice": args.voice,
                         "input": text, "response_format": "wav"}).encode("utf-8"),
    )
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=120) as response:
            if response.status != 200:
                raise FoundryError(http_failure(response.status, args.auth))
            data = response.read()
    except urllib.error.HTTPError as error:
        message = http_failure(error.code, args.auth)
        try:
            error.close()
        except Exception:
            pass
        raise FoundryError(message) from None
    except FoundryError:
        raise
    except Exception:
        raise FoundryError(
            "Speech request failed. Check HTTPS connectivity and account network access. "
            "No automatic retry was made; verify usage before retrying."
        ) from None
    if not isinstance(data, bytes):
        raise FoundryError("Speech returned an invalid response; no output saved.")
    if any(marker in data for marker in markers):
        raise FoundryError(
            "Speech WAV contained the active credential; no output saved. Verify usage before retrying."
        )
    seconds = validate_wav(data)
    created = False
    saved = False
    try:
        with args.out.open("xb") as output:
            created = True
            if output.write(data) != len(data):
                raise OSError("Incomplete WAV write")
        saved = True
    except Exception:
        raise FoundryError(
            "Could not save WAV without overwriting an existing file. "
            "Check the output path and verify usage before retrying."
        ) from None
    finally:
        if created and not saved:
            try:
                args.out.unlink()
            except OSError:
                pass
    print(f"Saved validated WAV: {args.out} ({seconds:.3f}s).")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    diagnose = commands.add_parser("doctor", help="Offline tool and cached Azure CLI session or API-key variable checks")
    diagnose.add_argument("--render-tools", action="store_true", help="Also report optional ffmpeg/ffprobe")
    check = commands.add_parser("check", help="Read account/deployment metadata with Azure CLI only; no inference or audio")
    say = commands.add_parser("synthesize", help="Explicitly approved, potentially billable speech request")
    check.add_argument("--account-id", required=True, help="Full Cognitive Services account ARM ID")
    say.add_argument("--account-id", help="Entra auth: full Cognitive Services account ARM ID")
    for target in (check, say):
        target.add_argument("--deployment", required=True, help="Existing gpt-4o-mini-tts deployment name")
    for target in (diagnose, say):
        target.add_argument("--auth", choices=("entra", "key"), default="entra",
                            help="Microsoft Entra ID via Azure CLI (default, recommended) or an API key")
        target.add_argument("--api-key-env", default=KEY_ENV,
                            help="Key auth: environment variable holding the key (default: %(default)s); never printed")
    say.add_argument("--endpoint", help="Key auth: account endpoint https://NAME.openai.azure.com")
    say.add_argument("--voice", default="alloy", help="Built-in voice ID (default: alloy); service validates availability")
    say.add_argument("--text-file", type=Path, required=True, help="Nonempty UTF-8 input; text is sent unchanged")
    say.add_argument("--out", type=Path, required=True, help="Fresh WAV path in an existing directory")
    say.add_argument("--approve-synthesis", action="store_true", help="Approve this run's potentially billable request")
    say.add_argument("--api-version", default=SPEECH_VERSION,
                     help="Speech REST version (default: %(default)s); requires live runtime confirmation")
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            return doctor(args.render_tools, args.auth, args.api_key_env)
        if args.command == "check":
            inspect_target(args.account_id, args.deployment)
        else:
            synthesize(args)
        return 0
    except FoundryError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except Exception:
        print("Error: Unexpected helper failure. No automatic retry was made; verify usage before retrying.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
