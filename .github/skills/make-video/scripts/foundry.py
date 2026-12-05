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
import ssl
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import wave


ARM_VERSION = "2024-10-01"
ARM_ORIGIN = "https://management.azure.com"
SPEECH_VERSION = "2025-03-01-preview"
AUDIENCE = "https://cognitiveservices.azure.com"
KEY_ENV = "AZURE_OPENAI_API_KEY"


class FoundryError(Exception):
    pass


class ProxyDependencyMissing(FoundryError):
    pass


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        markers = set()
        names = {KEY_ENV}
        arguments = getattr(self, "source_arguments", ())
        for index, value in enumerate(arguments):
            option, separator, attached = value.partition("=")
            if option.startswith("--") and len(option) > 2 and "--api-key-env".startswith(option):
                name = attached if separator else arguments[index + 1] if index + 1 < len(arguments) else ""
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", name):
                    names.add(name)
        for name in names:
            remember_credential(markers, os.environ.get(name, ""))
        guarded_print(self.format_usage().rstrip(), markers, sys.stderr, "usage: foundry.py COMMAND [options]")
        guarded_print("Error: invalid arguments; use --help for valid options.",
                      markers, sys.stderr, "Invalid arguments.")
        self.exit(2)


def subscription_from_id(account_id):
    match = re.fullmatch(
        r"/subscriptions/([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})"
        r"/resourceGroups/(?!\.{1,2}/)[A-Za-z0-9_.()-]+"
        r"/providers/Microsoft\.CognitiveServices/accounts/[A-Za-z0-9-]+",
        account_id,
    )
    if not match:
        raise FoundryError(
            "Expected an account ARM ID: /subscriptions/UUID/resourceGroups/NAME/"
            "providers/Microsoft.CognitiveServices/accounts/NAME."
        )
    return match.group(1)


def credential_executable(name):
    if name not in ("az", "curl"):
        raise ValueError("Unsupported credential executable.")
    try:
        cwd = Path.cwd().resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if os.name != "nt":
        suffixes = [""]
    elif name == "curl":
        suffixes = [".exe"]
    else:
        allowed = {".com", ".exe", ".bat", ".cmd"}
        suffixes = [suffix.lower() for suffix in
                    (os.environ.get("PATHEXT") or ".COM;.EXE;.BAT;.CMD").split(os.pathsep)
                    if suffix.lower() in allowed]
    configured_path = os.environ.get("PATH")
    default_path = configured_path is None and os.name != "nt"
    search_path = os.defpath if default_path else (configured_path or "")
    for entry in search_path.split(os.pathsep):
        if os.name == "nt" and len(entry) >= 2 and entry[0] == entry[-1] == '"':
            entry = entry[1:-1]
        if not entry:
            continue
        path = Path(entry)
        if not path.is_absolute():
            if os.name == "nt" or default_path:
                continue
            path = cwd / path
        try:
            directory = path.resolve(strict=True)
            if not directory.is_dir() or directory == cwd:
                continue
            for suffix in suffixes:
                candidate = (directory if os.name == "nt" else path) / (name + suffix)
                if candidate.is_file() and os.access(candidate, os.X_OK):
                    return str(candidate.resolve(strict=True) if os.name == "nt" else candidate)
        except (OSError, RuntimeError, ValueError):
            continue
    return None


def run_az(arguments, failure):
    executable = credential_executable("az")
    if not executable:
        raise FoundryError(
            "Setup needed: Azure CLI is missing. Refer installation and authentication "
            "to an authorized operator. This helper does not require gh, Bicep, or azd."
        )
    try:
        result = subprocess.run(
            [executable, *arguments, "--only-show-errors"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=90, check=False,
        )
    except Exception:
        raise FoundryError(failure) from None
    if result.returncode:
        raise FoundryError(failure)
    return result.stdout


def management_tenant(subscription):
    raw = run_az(
        ["account", "show", "--subscription", subscription,
         "--query", "{id:id,tenantId:tenantId,environmentName:environmentName}", "-o", "json"],
        "Could not read the selected Azure CLI account. Verify the identity and subscription; "
        "refer authentication setup to the operator.",
    )
    try:
        context = json.loads(raw)
    except (ValueError, TypeError):
        raise FoundryError("Azure CLI returned an invalid account context.") from None
    if (not isinstance(context, dict) or not isinstance(context.get("id"), str)
            or context["id"].lower() != subscription.lower()
            or not isinstance(context.get("tenantId"), str) or not context["tenantId"]):
        raise FoundryError("Azure CLI returned a different or unidentified subscription or tenant.")
    if context.get("environmentName") != "AzureCloud":
        raise FoundryError("This helper supports Azure public cloud (AzureCloud) only.")
    return context["tenantId"]


def azure_token(subscription, tenant, resource_args, failure, known_markers=None):
    raw = run_az(
        ["account", "get-access-token", "--subscription", subscription, *resource_args,
         "--query", "{token:accessToken,subscription:subscription,tenant:tenant}", "-o", "json"],
        failure,
    )
    try:
        token = json.loads(raw)
    except (ValueError, TypeError):
        raise FoundryError(failure) from None
    if isinstance(token, dict):
        remember_credential(known_markers, token.get("token"))
    if (not isinstance(token, dict) or not isinstance(token.get("subscription"), str)
            or token["subscription"].lower() != subscription.lower()
            or not isinstance(token.get("tenant"), str) or token["tenant"].lower() != tenant.lower()
            or not isinstance(token.get("token"), str)
            or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token["token"])):
        raise FoundryError(failure)
    return token["token"]


def requests_for_proxy(proxy_scheme):
    try:
        import requests
    except ImportError:
        raise ProxyDependencyMissing(
            "This HTTPS or SOCKS proxy needs the optional requests package for safe HTTPS access; "
            "no request was made."
        ) from None

    if proxy_scheme.startswith("socks"):
        try:
            import socks  # noqa: F401
        except ImportError:
            raise ProxyDependencyMissing(
                "This SOCKS proxy needs the optional requests SOCKS dependencies for safe HTTPS access; "
                "no request was made."
            ) from None
    return requests


def proxy_settings(host, markers):
    proxies = urllib.request.getproxies()
    proxy = proxies.get("https") or proxies.get("all")
    if not proxy or urllib.request.proxy_bypass(host):
        return proxies, None
    if contains_credential(proxy.encode("utf-8"), markers):
        raise FoundryError("The proxy configuration contains an active credential; no request was made.")
    if "://" not in proxy:
        proxy = "http://" + proxy
    scheme = urllib.parse.urlsplit(proxy).scheme.lower()
    if scheme not in ("http", "https", "socks4", "socks4a", "socks5", "socks5h"):
        raise FoundryError("Unsupported proxy scheme; no request was made.")
    proxies["https"] = proxy
    return proxies, scheme


def _requests_arm_get(url, credential, failure, proxy_scheme):
    requests = requests_for_proxy(proxy_scheme)

    class Bearer(requests.auth.AuthBase):
        def __call__(self, request):
            request.headers["Authorization"] = "Bearer " + credential
            return request

    with requests.Session() as session:
        with session.get(url, auth=Bearer(), allow_redirects=False, timeout=90) as response:
            if 300 <= response.status_code < 400:
                raise FoundryError("Refusing HTTP redirect; no credential will be forwarded to another URL.")
            if response.status_code != 200:
                raise FoundryError(failure)
            return response.content


def _curl_config_value(value):
    if not isinstance(value, str) or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise FoundryError("Invalid proxy or CA configuration; no management request was made.")
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _curl_arm_get(url, credential, failure, proxy, scheme, dependency):
    markers = credential_markers(credential)
    if not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", credential):
        raise FoundryError("Invalid management credential; no management request was made.")
    if contains_credential(url.encode("utf-8"), markers) or contains_credential(proxy.encode("utf-8"), markers):
        raise FoundryError("The proxy or management URL contains an active credential; no request was made.")
    proxy_config = _curl_config_value(proxy)
    bundle = (os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("CURL_CA_BUNDLE")
              or os.environ.get("SSL_CERT_FILE"))
    if bundle:
        if contains_credential(bundle.encode("utf-8"), markers):
            raise FoundryError("The CA configuration contains an active credential; no request was made.")
        bundle = os.path.abspath(bundle)
        if contains_credential(bundle.encode("utf-8"), markers):
            raise FoundryError("The CA configuration contains an active credential; no request was made.")
    if (bundle and os.path.isdir(bundle)) or (not bundle and os.environ.get("SSL_CERT_DIR")):
        raise FoundryError("The curl fallback requires a CA bundle file, not a CA directory.")
    bundle_config = _curl_config_value(bundle) if bundle else None
    executable = credential_executable("curl")
    if not executable:
        raise FoundryError(f"{dependency} A compatible curl is unavailable.")
    if os.name != "nt":
        executable = str(Path(executable).resolve())
    if os.name == "nt" and Path(executable).suffix.lower() != ".exe":
        raise FoundryError("A native curl executable is required; no management request was made.")
    allowed = {
        "PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "HOME", "USERPROFILE",
        "LANG", "LC_ALL", "LC_CTYPE", "OPENSSL_CONF", "OPENSSL_MODULES",
        "CURL_SSL_BACKEND", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "SSL_CERT_FILE", "SSL_CERT_DIR",
        "PROGRAMDATA", "LOCALAPPDATA", "APPDATA", "TEMP", "TMP", "TMPDIR", "ALLUSERSPROFILE",
        "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "COMMONPROGRAMFILES",
        "COMMONPROGRAMFILES(X86)", "COMMONPROGRAMW6432", "PUBLIC", "HOMEDRIVE", "HOMEPATH",
        "COMSPEC", "PATHEXT",
    }
    environment = {name: value for name, value in os.environ.items() if name.upper() in allowed}
    if (contains_credential(executable.encode("utf-8"), markers)
            or any(contains_credential(name.encode("utf-8"), markers)
                   or contains_credential(value.encode("utf-8", "surrogateescape"), markers)
                   for name, value in environment.items())):
        raise FoundryError("The curl environment contains an active credential; no request was made.")
    version_command = [executable, "--disable", "--version"]
    if any(contains_credential(argument.encode("utf-8"), markers) for argument in version_command):
        raise FoundryError("Curl arguments contain an active credential; no request was made.")
    try:
        with tempfile.TemporaryDirectory(prefix="foundry-arm-curl-") as cwd:
            if contains_credential(cwd.encode("utf-8", "surrogateescape"), markers):
                raise FoundryError("The curl working directory contains an active credential; no request was made.")
            options = dict(capture_output=True, check=False, env=environment, cwd=cwd)
            try:
                version = subprocess.run(version_command, stdin=subprocess.DEVNULL, timeout=10, **options)
            except Exception:
                raise FoundryError("Could not run a compatible curl; no management request was made.") from None
            if version.returncode != 0 or not isinstance(version.stdout, bytes):
                raise FoundryError("Could not run a compatible curl; no management request was made.")
            match = re.match(rb"curl (\d+)\.(\d+)\.(\d+)(?:\s|$)", version.stdout)
            protocols = re.search(rb"(?m)^Protocols:\s*(.*)$", version.stdout)
            features = re.search(rb"(?m)^Features:\s*(.*)$", version.stdout)
            if (not match or tuple(int(part) for part in match.groups()) < (7, 52, 0)
                    or not protocols or b"https" not in protocols.group(1).lower().split()
                    or not features or b"SSL" not in features.group(1).split()
                    or (scheme == "https" and b"HTTPS-proxy" not in features.group(1).split())):
                raise FoundryError("Installed curl cannot safely support this proxy; no management request was made.")
            config = (f'header = "Authorization: Bearer {credential}"\n'
                      f'header = "Accept: application/json"\nproxy = {proxy_config}\n')
            if bundle_config:
                config += f"cacert = {bundle_config}\n"
                if scheme == "https":
                    config += f"proxy-cacert = {bundle_config}\n"
            command = [
                executable, "--disable", "--config", "-", "--silent", "--show-error",
                "--proto", "=https", "--max-time", "90", "--retry", "0", "--max-redirs", "0",
                "--no-insecure", "--no-proxy-insecure", "--noproxy", "", "--globoff",
                "--write-out", r"\n%{http_code}", "--url", url,
            ]
            if any(contains_credential(argument.encode("utf-8"), markers) for argument in command):
                raise FoundryError("Curl arguments contain an active credential; no request was made.")
            try:
                result = subprocess.run(command, input=config.encode("utf-8"), timeout=95, **options)
            except Exception:
                raise FoundryError(
                    "Curl management request failed; check proxy and TLS support. No retry was made."
                ) from None
            if result.returncode != 0 or not isinstance(result.stdout, bytes):
                raise FoundryError("Curl management request failed; check proxy and TLS support. No retry was made.")
            output = result.stdout
            if len(output) < 4 or output[-4:-3] != b"\n" or not output[-3:].isdigit():
                raise FoundryError("Curl returned an invalid management response; no retry was made.")
            status = int(output[-3:])
            if 300 <= status < 400:
                raise FoundryError("Refusing HTTP redirect; no credential will be forwarded to another URL.")
            if status != 200:
                raise FoundryError(failure)
            return output[:-4]
    except FoundryError:
        raise
    except Exception:
        raise FoundryError("Could not establish or clean an isolated curl working directory.") from None


def arm_request(url, credential, failure):
    try:
        target = urllib.parse.urlsplit(url)
        if target.scheme != "https" or target.netloc != "management.azure.com" or target.fragment:
            raise FoundryError("Refusing an untrusted Azure management endpoint.")
        proxies, scheme = proxy_settings("management.azure.com", credential_markers(credential))
        if scheme in ("https", "socks4", "socks4a", "socks5", "socks5h"):
            try:
                return _requests_arm_get(url, credential, failure, scheme)
            except ProxyDependencyMissing as missing:
                return _curl_arm_get(url, credential, failure, proxies["https"], scheme, missing)
        bundle = os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("CURL_CA_BUNDLE")
        if bundle and os.path.isdir(bundle):
            context = ssl.create_default_context(capath=bundle)
        else:
            context = ssl.create_default_context(cafile=bundle)
        request = urllib.request.Request(
            url, method="GET", headers={"Authorization": "Bearer " + credential, "Accept": "application/json"},
        )
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler(proxies), urllib.request.HTTPSHandler(context=context), NoRedirect()
        )
        with opener.open(request, timeout=90) as response:
            if isinstance(response.status, int) and 300 <= response.status < 400:
                raise FoundryError("Refusing HTTP redirect; no credential will be forwarded to another URL.")
            if response.status != 200:
                raise FoundryError(failure)
            return response.read()
    except urllib.error.HTTPError as error:
        is_redirect = isinstance(error.code, int) and 300 <= error.code < 400
        try:
            error.close()
        except Exception:
            pass
        if is_redirect:
            raise FoundryError("Refusing HTTP redirect; no credential will be forwarded to another URL.") from None
        raise FoundryError(failure) from None
    except FoundryError:
        raise
    except Exception:
        raise FoundryError(failure) from None


def arm_get(resource_id, credential, failure):
    url = ARM_ORIGIN + urllib.parse.quote(resource_id, safe="/") + "?api-version=" + ARM_VERSION
    markers = credential_markers(credential)
    if contains_credential(url.encode("ascii"), markers):
        raise FoundryError("The management request URL contains the active credential; nothing was requested.")
    raw = arm_request(url, credential, failure)
    if not isinstance(raw, bytes) or contains_credential(raw, markers):
        raise FoundryError("Azure management returned invalid data or reflected an active credential.")
    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        raise FoundryError("Azure returned invalid management-plane JSON.") from None
    normalized = json.dumps(data, ensure_ascii=True).encode("ascii")
    if contains_credential(normalized, markers):
        raise FoundryError("Azure management reflected an active credential.")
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


def read_api_key(name, known_markers=None):
    validate_key_env(name)
    key = os.environ.get(name, "")
    remember_credential(known_markers, key)
    if not key:
        hint = KEY_ENV if name == KEY_ENV else "the selected API-key environment variable"
        raise FoundryError(
            f"Set {hint} privately in this environment, or refer the blocker to the operator. "
            "Never paste keys into chat. Nothing was requested."
        )
    if not re.fullmatch(r"[\x21-\x7e]{16,512}", key):
        hint = KEY_ENV if name == KEY_ENV else "The selected API-key environment variable"
        raise FoundryError(f"{hint} does not contain a usable API key value. Nothing was requested.")
    return key


def credential_markers(credential):
    raw = credential.encode("utf-8")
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


def contains_credential(data, markers):
    if any(marker in data for marker in markers):
        return True
    if b"%" not in data:
        return False
    decoded = urllib.parse.unquote_to_bytes(data)
    return any(marker in decoded for marker in markers)


def remember_credential(markers, credential):
    if markers is None or not isinstance(credential, str) or not credential:
        return
    try:
        markers.update(credential_markers(credential))
    except UnicodeError:
        markers.add(json.dumps(credential, ensure_ascii=True)[1:-1].encode("ascii"))


def guarded_print(message, markers, stream, fallback):
    for candidate in (message, fallback):
        if candidate and not contains_credential(candidate.encode("utf-8"), markers):
            print(candidate, file=stream)
            return


def report_json(report, markers):
    shapes = {
        "account": {
            "location": (str, type(None)), "disableLocalAuth": (bool, type(None)),
            "endpoint_check_passed": (bool,), "endpoint_public_cloud": (bool,),
        },
        "deployment": {
            "name": (str,), "model": (str, type(None)), "version": (str, type(None)), "state": (str, type(None)),
        },
    }
    if not isinstance(report, dict) or set(report) - (set(shapes) | {"management_checks_passed", "inference_tested"}):
        raise FoundryError("Azure returned invalid management metadata; no invalid metadata was printed.")
    for section, fields in shapes.items():
        if section in report:
            data = report[section]
            if (not isinstance(data, dict) or set(data) - set(fields)
                    or any(not isinstance(value, fields[name]) for name, value in data.items())):
                raise FoundryError("Azure returned invalid management metadata; no invalid metadata was printed.")
    for field in ("management_checks_passed", "inference_tested"):
        if field in report and not isinstance(report[field], bool):
            raise FoundryError("Azure returned invalid management metadata; no invalid metadata was printed.")
    output = json.dumps(report, indent=2)
    if contains_credential(output.encode("utf-8"), markers):
        raise FoundryError("Azure management metadata reflected an active credential; no metadata was printed.")
    return output


def inspect_target(account_id, deployment, defer_on_success=False, known_markers=None):
    subscription = subscription_from_id(account_id)
    validate_deployment(deployment)
    tenant = management_tenant(subscription)
    credential = azure_token(
        subscription, tenant, ["--resource-type", "arm"],
        "Could not obtain an ARM token. Verify the selected subscription and tenant; "
        "refer authentication setup to the operator.",
        known_markers,
    )
    markers = credential_markers(credential)
    report = {}
    deferred = False
    try:
        account = arm_get(
            account_id, credential,
            "Could not read the account. Verify the identity, subscription, account ARM ID, "
            "account-scoped management-plane read permission, HTTPS proxy and CA trust; refer setup to the operator.",
        )
        properties = account.get("properties") or {}
        if not isinstance(properties, dict):
            raise FoundryError("Azure returned invalid account properties.")
        local_auth_disabled = properties.get("disableLocalAuth")
        if local_auth_disabled is not None and not isinstance(local_auth_disabled, bool):
            raise FoundryError("Azure returned invalid account authentication metadata.")
        report["account"] = {"location": account.get("location"), "disableLocalAuth": local_auth_disabled}
        endpoint = openai_endpoint(properties)
        endpoint_bytes = endpoint.encode("ascii")
        if any(marker.lower() in endpoint_bytes for marker in markers):
            report.clear()
            raise FoundryError("Azure management metadata reflected an active credential; no metadata was printed.")
        report["account"].update({"endpoint_check_passed": True, "endpoint_public_cloud": True})
        report_json(report, markers)
        target = arm_get(
            account_id + "/deployments/" + deployment, credential,
            "Setup needed: could not read the intended deployment. Verify it exists "
            "in this account and check management-plane read permission. Refer a missing "
            "gpt-4o-mini-tts deployment to the operator.",
        )
        properties = target.get("properties") or {}
        if not isinstance(properties, dict) or not isinstance(properties.get("model"), dict):
            raise FoundryError("Setup needed: deployment model metadata is unavailable.")
        model = properties["model"]
        version = model.get("version")
        report["deployment"] = {
            "name": deployment,
            "model": model.get("name"),
            "version": version,
            "state": properties.get("provisioningState"),
        }
        report_json(report, markers)
        if model.get("name") != "gpt-4o-mini-tts" or not isinstance(version, str) or not version.strip():
            raise FoundryError("Setup needed: expected gpt-4o-mini-tts with an ARM-reported model version.")
        if properties.get("provisioningState") != "Succeeded":
            raise FoundryError("Setup needed: the intended deployment must reach Succeeded before synthesis.")
        report["management_checks_passed"] = True
        report["inference_tested"] = False
        report_json(report, markers)
        deferred = defer_on_success
        return subscription, endpoint, tenant, credential, report
    finally:
        if report and not deferred:
            print(report_json(report, markers))


def doctor(render_tools=False, auth="entra", key_env=KEY_ENV, known_markers=None):
    report = {
        "python": {"version": sys.version.split()[0], "minimum": "3.10",
                   "supported": sys.version_info >= (3, 10)},
        "auth": auth,
        "azure_cli": {"available": bool(credential_executable("az"))},
    }
    cli = report["azure_cli"]
    markers = set()
    if auth == "key":
        validate_key_env(key_env)
        key_value = os.environ.get(key_env, "")
        present = bool(key_value)
        if present:
            remember_credential(markers, key_value)
            remember_credential(known_markers, key_value)
        report["api_key"] = {"selection": "default" if key_env == KEY_ENV else "custom", "present": present,
                             "note": "Presence only; the value is never printed or validated against Azure."}
        if not present:
            report["api_key"]["action"] = ("Set the selected API-key environment variable privately in this "
                                           "environment, or refer the blocker to the operator. "
                                           "Never paste keys into chat.")
        cli["required_for_key_auth"] = False
        auth_ready = present
    else:
        cli["session_present"] = False
        if cli["available"]:
            try:
                raw = run_az(
                    ["account", "show", "--query", "{id:id,environmentName:environmentName}",
                     "--output", "json"],
                    "No usable Azure CLI account context; refer authentication setup to the operator.",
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
                cli["action"] = "Refer authentication setup to an authorized operator, then rerun doctor."
        else:
            cli["action"] = ("Refer Azure CLI installation and authentication to an authorized operator. "
                             "No automatic installation or login.")
        auth_ready = cli.get("public_cloud", False)
    if render_tools:
        report["optional_video_render_tools"] = {
            "required_for_foundry_audio": False,
            "ffmpeg": bool(shutil.which("ffmpeg")),
            "ffprobe": bool(shutil.which("ffprobe")),
        }
    ready = report["python"]["supported"] and auth_ready
    report["local_prerequisites_ready"] = ready
    output = json.dumps(report, indent=2)
    if contains_credential(output.encode("utf-8"), markers):
        message = "Key metadata withheld."
        if not contains_credential(message.encode("utf-8"), markers):
            print(message, file=sys.stderr)
        return 1
    print(output)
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
                 "Report the blocker to the operator; do not change shared settings or switch authentication automatically.",
        }
    else:
        actions = {
            401: f"Verify the identity and token audience is {AUDIENCE}; refer authentication setup to the operator.",
            403: "Verify the caller's inference role (for example Cognitive Services OpenAI User) "
                 "and account network access. Refer setup to the operator; do not escalate or change shared settings.",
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


def _requests_speech_post(url, headers, payload, proxy_scheme, auth):
    requests = requests_for_proxy(proxy_scheme)

    class CredentialHeaders(requests.auth.AuthBase):
        def __call__(self, request):
            request.headers.update(headers)
            return request

    with requests.Session() as session:
        with session.post(
            url, auth=CredentialHeaders(), data=payload, headers={"Content-Type": "application/json"},
            allow_redirects=False, timeout=120,
        ) as response:
            if response.status_code != 200:
                raise FoundryError(http_failure(response.status_code, auth))
            return response.content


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


def matches_prefix(output, data, length):
    output.seek(0)
    for offset in range(0, length, 65536):
        size = min(65536, length - offset)
        if output.read(size) != data[offset:offset + size]:
            return False
    return True


def synthesize(args, known_markers=None):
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
    # Reserve before authentication so a known write denial cannot incur charges.
    try:
        output = args.out.open("x+b", buffering=0)
    except OSError:
        raise FoundryError("Could not reserve a fresh WAV output. Nothing was requested.") from None
    reserved = None
    completed = False
    writing = False
    try:
        with output:
            reserved = os.fstat(output.fileno())
            management_credential = None
            report = None
            if args.auth == "key":
                if args.account_id or not args.endpoint:
                    raise FoundryError("Key auth uses --endpoint https://NAME.openai.azure.com instead of --account-id.")
                validate_deployment(args.deployment)
                endpoint = trusted_endpoint(args.endpoint)
                credential = read_api_key(args.api_key_env, known_markers)
                headers = {"api-key": credential}
            else:
                if args.endpoint or not args.account_id:
                    raise FoundryError("Microsoft Entra auth uses --account-id; the endpoint is read from Azure.")
                subscription, endpoint, tenant, management_credential, report = inspect_target(
                    args.account_id, args.deployment, defer_on_success=True, known_markers=known_markers
                )
                credential = azure_token(
                    subscription, tenant, ["--resource", AUDIENCE],
                    "Could not obtain an inference token. Verify the target identity and subscription; "
                    "refer authentication setup to the operator.",
                    known_markers,
                )
                headers = {"Authorization": "Bearer " + credential}
            markers = credential_markers(credential)
            if management_credential:
                markers.update(credential_markers(management_credential))
            if report:
                endpoint_bytes = endpoint.encode("ascii")
                if any(marker.lower() in endpoint_bytes for marker in markers):
                    raise FoundryError(
                        "Azure management metadata reflected an active credential; no metadata was printed."
                    )
                print(report_json(report, markers))
            if contains_credential(text.encode("utf-8"), markers):
                raise FoundryError("Narration text contains the active credential. Nothing was requested.")
            arguments = (
                args.account_id, args.endpoint, args.deployment, args.voice, args.api_version,
                args.api_key_env, args.text_file, args.out,
            )
            if any(contains_credential(str(value).encode("utf-8"), markers)
                   for value in arguments if value is not None):
                raise FoundryError("A command argument contains the active credential. Nothing was requested.")
            url = (endpoint + "/openai/deployments/" + urllib.parse.quote(args.deployment, safe="")
                   + "/audio/speech?" + urllib.parse.urlencode({"api-version": args.api_version}))
            url_bytes, endpoint_bytes = url.encode("ascii"), endpoint.encode("ascii")
            # Hostnames are canonicalized to lowercase, but URL paths remain case-sensitive.
            if (contains_credential(url_bytes, markers)
                    or any(marker.lower() in endpoint_bytes for marker in markers)):
                raise FoundryError("The request URL contains the active credential. Nothing was requested.")
            payload = json.dumps({"model": args.deployment, "voice": args.voice,
                                  "input": text, "response_format": "wav"}).encode("utf-8")
            try:
                proxies, scheme = proxy_settings(urllib.parse.urlsplit(endpoint).hostname, markers)
                if scheme in ("https", "socks4", "socks4a", "socks5", "socks5h"):
                    data = _requests_speech_post(url, headers, payload, scheme, args.auth)
                else:
                    request = urllib.request.Request(
                        url, method="POST", headers={**headers, "Content-Type": "application/json"}, data=payload,
                    )
                    opener = urllib.request.build_opener(NoRedirect(), urllib.request.ProxyHandler(proxies))
                    with opener.open(request, timeout=120) as response:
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
            if contains_credential(data, markers):
                raise FoundryError(
                    "Speech WAV contained the active credential; no output saved. Verify usage before retrying."
                )
            seconds = validate_wav(data)
            current = os.stat(args.out, follow_symlinks=False)
            if (not os.path.samestat(reserved, current) or current.st_size != 0
                    or current.st_mtime_ns != reserved.st_mtime_ns):
                raise FoundryError("Output changed during the request; refusing overwriting.")
            writing = True
            if output.write(data) != len(data):
                raise OSError("Incomplete output write")
            # Another process can still open the reserved path; verify the bytes we wrote.
            if not matches_prefix(output, data, len(data)):
                writing = False
                raise FoundryError("Output changed while saving; refusing overwriting.")
            current = os.stat(args.out, follow_symlinks=False)
            if not os.path.samestat(reserved, current) or current.st_size != len(data):
                writing = False
                raise FoundryError("Output changed while saving; refusing overwriting.")
        completed = True
    except FoundryError:
        raise
    except Exception:
        raise FoundryError("Could not save the reserved WAV. Check the output path and request usage.") from None
    finally:
        if not completed and reserved is not None:
            try:
                current = os.stat(args.out, follow_symlinks=False)
                if os.path.samestat(reserved, current):
                    if writing and current.st_size <= len(data):
                        with args.out.open("rb") as partial:
                            matches = (os.path.samestat(reserved, os.fstat(partial.fileno()))
                                       and matches_prefix(partial, data, current.st_size))
                        after = os.stat(args.out, follow_symlinks=False)
                        if (matches and os.path.samestat(reserved, after)
                                and after.st_size == current.st_size
                                and after.st_mtime_ns == current.st_mtime_ns):
                            args.out.unlink()
                    elif not writing and current.st_size == 0 and current.st_mtime_ns == reserved.st_mtime_ns:
                        args.out.unlink()
            except OSError:
                pass
    guarded_print(f"Saved validated WAV: {args.out} ({seconds:.3f}s).", markers, sys.stdout, "Saved output.")


def main(argv=None):
    source_arguments = list(sys.argv[1:] if argv is None else argv)
    parser = SafeArgumentParser(prog="foundry.py", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    diagnose = commands.add_parser("doctor", help="Offline tool and cached Azure CLI session or API-key variable checks")
    diagnose.add_argument("--render-tools", action="store_true", help="Also report optional ffmpeg/ffprobe")
    check = commands.add_parser("check", help="Read account/deployment metadata from Azure; no inference or audio")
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
    for target in (parser, diagnose, check, say):
        target.source_arguments = source_arguments
    args = parser.parse_args(source_arguments)
    known_markers = set()
    try:
        if args.command == "doctor":
            return doctor(args.render_tools, args.auth, args.api_key_env, known_markers)
        if args.command == "check":
            inspect_target(args.account_id, args.deployment, known_markers=known_markers)
        else:
            synthesize(args, known_markers)
        return 0
    except FoundryError as error:
        guarded_print(f"Error: {error}", known_markers, sys.stderr, "Error: Output withheld.")
        return 1
    except Exception:
        guarded_print("Error: Unexpected helper failure. No automatic retry was made; verify usage before retrying.",
                      known_markers, sys.stderr, "Error: Output withheld.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
