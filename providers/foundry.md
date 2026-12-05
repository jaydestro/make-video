# Hosted narration: Microsoft Foundry

Local models cost nothing per speech request and can run offline. Choose Foundry if you prefer a managed model to installing voice weights. Foundry bills usage to your Azure subscription. No account is needed to play this repo's [six local samples](../examples/voices/README.md).

Discovery, onboarding and video production do not install packages, sign in, create resources, assign roles or change shared security settings. Missing setup is a separate, explicitly authorized operator task. Permission for setup, text transfer, a sample and a full take are distinct.

## Install and sign in

In agent chat, use **`/make-video foundry`** or say **"Set up Foundry for narration."** The agent checks the existing route and presents an operator handoff for missing setup; paid speech still requires separate permission. Use `/make-video onboarding` when you also want the workspace readiness and narrated-video proof.

For Foundry narration on your computer, the agent uses an existing **Microsoft Entra ID** session by default. For Entra, the bundled helper needs **Python 3.10+** and Azure CLI. Direct connections and HTTP proxies need no extra Python packages; HTTPS and SOCKS proxies have the requirements described [below](#management-connectivity). If you explicitly specify API-key authentication, see the [key procedure](#use-an-api-key-instead); it does not require Azure CLI. Azure CLI is `az`; GitHub CLI (`gh`), Azure Developer CLI (`azd`), Bicep, and local voice-model downloads are not required. For `az` and curl, the helper ignores empty PATH entries and directories resolving to the current directory, including aliases. Windows requires explicit absolute PATH directories; POSIX also accepts explicit relative directories such as `./.venv/bin` when they resolve elsewhere. Relative entries change with the working directory: only configure them where the resulting directories are trusted, especially when working in an untrusted project. When PATH is unset, POSIX searches absolute non-current directories from Python's `os.defpath`; Windows does not search defaults. An explicitly empty PATH disables lookup on both platforms. Configured PATH executables are operator-trusted, not signature-verified.

The following installation and sign-in steps are **operator-only**, after approval of the host, source, scope and any costs. The video agent reports missing dependencies but does not execute these steps or answer privilege prompts.

| Platform | Azure CLI setup |
| --- | --- |
| Windows | `winget install --exact --id Microsoft.AzureCLI`, then reopen the terminal. See [Windows installation](https://learn.microsoft.com/cli/azure/install-azure-cli-windows). |
| macOS | With Homebrew: `brew update && brew install azure-cli`. See [macOS installation](https://learn.microsoft.com/cli/azure/install-azure-cli-macos). |
| Linux | Follow the [official instructions for your distribution](https://learn.microsoft.com/cli/azure/install-azure-cli-linux), including Microsoft's package repository. Do not assume a distribution's default `apt` repository contains Azure CLI. |

The operator can install Python from [python.org](https://www.python.org/downloads/) or an approved OS package source only if needed. FFmpeg/ffprobe and fonts are needed for the standard **video renderer**, not for the speech API itself.

Run these commands in the same environment that will generate narration:

```text
az version
az login
az account show --query "{subscription:name,id:id,tenant:tenantId}" --output json
```

Complete sign-in yourself in your approved browser. For a specific tenant, use `az login --tenant <tenant-id>`. On a headless host that permits interactive device sign-in, use `az login --use-device-code`. Never paste credentials or access tokens into chat. An existing valid login can be reused; do not log in again unnecessarily.

If you have multiple subscriptions, onboarding asks which to use and passes its ID explicitly in later operations. A GitHub login is not an Azure login. A hosted worker cannot use your laptop's login: it needs its own approved Entra connection, such as a configured workload identity, or an API key stored as a worker secret. An authenticated Azure MCP tool can handle management without local CLI login, but using this Python helper with Entra still requires the worker's authenticated Azure CLI.

### Use an API key instead

If your account allows key authentication and you prefer it, copy a key from the account's **Keys and Endpoint** page in the Azure portal. Set it in the environment that runs narration without saving it in shell history:

```powershell
# PowerShell 7
$env:AZURE_OPENAI_API_KEY = Read-Host "API key" -MaskInput
```

```sh
# macOS / Linux
read -rs AZURE_OPENAI_API_KEY && export AZURE_OPENAI_API_KEY
```

Azure CLI isn't needed for key authentication. Then tell the agent to use it, for example `Use my API key for Foundry narration.` The agent uses Entra unless you specify a key, even when the variable is set. Never paste the key into chat; the agent records only that you specified a key and the variable name. Accounts with `disableLocalAuth: true`, including those an operator creates for Entra, reject keys.

## What onboarding needs from you

An Azure account alone is not enough. After sign-in, the agent discovers resources and asks only unanswered choices, one at a time:

1. **Target:** tenant/subscription, an existing Foundry account, calling identity and spend limit. Existing endpoints and deployment IDs are discovered rather than typed from memory.
2. **Operator handoff for gaps:** identify the exact tenant, subscription, resource group, region, account, principal, account-scoped role, model version, capacity, tags and expected cost. An account plus a TTS deployment suffices; no project or voice agent is needed. The video agent does not create resources or assign roles, even when the user has permission.
3. **Permission to test:** exact sample text ("Hello, world!" for onboarding), voice, expected cost and budget. This is separate from permission to provision and does not authorize full narration.

The agent checks the existing route where access permits; successful discovery does not prove inference. Provisioning requires resource-management access; inference with Entra requires `Cognitive Services OpenAI User` scoped to the account, while an API key needs no role. Role assignments require separate RBAC permission. The operator receives the principal, account scope and requested role; onboarding does not request subscription Owner.

For approved new accounts, the operator uses `AIServices`, SKU `S0`, a custom subdomain and, unless you specify API-key auth, `disableLocalAuth: true` at creation. Preserve existing shared networking and authentication settings; never change them as a workaround. The agent never switches to a key on its own. Saving preferences never saves a key, token or future spending permission.

## Cross-platform helper

The helper is included at `scripts/foundry.py` inside the installed skill. These examples run from this **repository's root**:

```powershell
# Windows
py .github\skills\make-video\scripts\foundry.py doctor
py .github\skills\make-video\scripts\foundry.py check --account-id "<account-ARM-ID>" --deployment "<deployment-name>"
```

```sh
# macOS / Linux
python3 .github/skills/make-video/scripts/foundry.py doctor
python3 .github/skills/make-video/scripts/foundry.py check --account-id "<account-ARM-ID>" --deployment "<deployment-name>"
```

For a standalone installation, the agent resolves the actual installed folder; no clone is necessary. `doctor` checks tools and the existing CLI session. For key auth it reports `api_key.selection` as `default` or `custom`, key presence, readiness, and generic setup guidance when needed. It no longer echoes the selected environment-variable name or value: `selection` replaces the previous `environment_variable` and `name_withheld` fields. It does not search unrelated environment values for secrets. Argument errors show generic usage rather than echoing invalid values, but never put keys or tokens in arguments: process listings and shell history can expose them before the helper runs.

`check` reads the selected account/deployment without sending speech and reports location, local-auth status, deployment name, model, version and state. After endpoint validation it reports `endpoint_check_passed` and `endpoint_public_cloud` instead of the raw account endpoint. Synthesis still uses the validated endpoint internally. The helper rejects unexpected objects or arrays in the reported scalar fields and uses the same in-memory management token for the reads, refusing metadata containing that known token in raw or common encoded forms. It cannot identify unrelated unknown secrets embedded in other retained metadata. Neither command installs software, logs in, creates resources, assigns roles, or proves that inference will succeed.

### Management connectivity

The management phase of Entra `check` and `synthesize` uses HTTPS GETs to the fixed public-cloud Azure management host and refuses redirects. The helper honors HTTPS proxy and bypass settings. Direct connections and HTTP proxies use the Python standard library. For HTTPS or SOCKS proxies, management first uses `requests` and, for SOCKS, its SOCKS dependencies. If these are unavailable, it can use an existing curl 7.52.0 or later with HTTPS and the necessary proxy support; on Windows it must be a native executable. The helper passes the management credential and selected proxy configuration through stdin, not command arguments or files, disables curl's user configuration, and does not follow redirects or retry. Curl runs in a uniquely created, automatically cleaned working directory; an unavailable or uncleanable directory causes an error. If no compatible transport exists, it stops without a management request.

For management reads, `REQUESTS_CA_BUNDLE` and `CURL_CA_BUNDLE` are supported; the curl fallback also honors `SSL_CERT_FILE`, and applies a configured CA file to both the server and an HTTPS proxy. The curl fallback refuses CA-directory-only configurations rather than silently ignoring them. Certificate verification remains enabled, but curl's default trust store can differ from Azure CLI's bundled certificate store. Custom proxy authentication, CA directories and other enterprise settings are not guaranteed to behave like `az rest`. `doctor` does not test connectivity.

The speech request has no curl fallback: an HTTPS proxy requires `requests` in the helper's Python environment, and SOCKS also requires its SOCKS dependencies, such as `requests[socks]`. Thus `check` can succeed while synthesis stops before sending speech. The `requests`-based speech route honors `REQUESTS_CA_BUNDLE` and `CURL_CA_BUNDLE`; standard-library speech uses Python's default trust settings. Refer any package installation to an authorized operator.

After approval, put the exact authorized text in a UTF-8 file in a fresh private workspace directory and run:

```powershell
py .github\skills\make-video\scripts\foundry.py synthesize --account-id "<account-ARM-ID>" --deployment "<deployment-name>" --voice alloy --text-file ".local\foundry-v1\text.txt" --out ".local\foundry-v1\narration.wav" --approve-synthesis
```

On macOS/Linux use `python3` and forward-slash paths. Choose a voice supported by the selected model; `alloy` is an example, not a Speech HD voice. The approval flag records an operator decision for this invocation; it is **not a billing cap**. The helper reserves a fresh output before authentication, derives the OpenAI endpoint from ARM, sends one exact-text speech request, validates the WAV, and refuses a path that already exists. Use a private output directory because concurrent writers are not locked out. It checks metadata, request URLs, narration and WAV data against the known active management and inference credentials in raw or common encoded forms; this does not detect every encoding or other secrets. A successful management report is held until the inference credential is known, so a failed inference-token acquisition may omit it. It attempts to remove unchanged placeholders and matching partial files; a hard stop or filesystem denial can leave files behind. A rejected response may still have incurred charges; verify usage before retrying. It does not retry billed requests automatically. The CLI helper currently targets Azure public cloud and `gpt-4o-mini-tts`; use another explicitly verified route for other clouds or models.

With an API key, run `doctor --auth key`, then replace `--account-id` with the key options. `check` needs Entra, so confirm the deployment's model in the portal:

```powershell
py .github\skills\make-video\scripts\foundry.py synthesize --auth key --endpoint "https://<account>.openai.azure.com" --deployment "<deployment-name>" --voice alloy --text-file ".local\foundry-v1\text.txt" --out ".local\foundry-v1\narration.wav" --approve-synthesis
```

The helper reads the key from `AZURE_OPENAI_API_KEY` (or the variable named by `--api-key-env`), sends it only to the trusted `openai.azure.com` endpoint, and never prints it.

If a call fails, distinguish missing sign-in, incorrect tenant/subscription, missing deployment, inference-role propagation, a rejected or disabled key, network restrictions and quota. Refer required setup to the operator; do not fix a 403 by enabling key authentication or opening a shared account's firewall.

For the onboarding video in this checkout, pass the successful WAV to `py scripts\prereqs.py --wav <path>` (Unix: `python3 scripts/prereqs.py --wav <path>`). This bypasses Kokoro and creates a new five-second proof. Audio decode and video checks do not replace listening review; report each separately.

## Hear voices before committing

| Where | What to try |
| --- | --- |
| [Foundry portal](https://ai.azure.com/) | Playground (or Playgrounds) → Speech → Voice Gallery. Filter by locale and HD where available. Play examples or try your own non-sensitive text. |
| [Speech Studio](https://speech.microsoft.com/) | Open **Audio Content Creation** to try Azure Speech voices, supported styles, and SSML. |
| [Language and voice support](https://learn.microsoft.com/azure/ai-services/speech-service/language-support#text-to-speech-voices) | Look up Speech voices by locale, including HD voices, and follow the sample links where offered. |
| [Quick text-to-speech demo](https://azure.microsoft.com/products/ai-services/text-to-speech/) | Use **Try it** where offered for a quick comparison. |

These are **Azure Speech** listening surfaces. A Speech HD voice or SSML style is not an Azure OpenAI voice ID. To hear the *actual* Foundry OpenAI narrator, audition one sentence on your selected deployment using one of that model's supported built-in voices.

## Connect a Foundry deployment

1. Select the Azure tenant, subscription, resource, region, calling identity and spend limit. Preselect **`gpt-4o-mini-tts`** for hosted narration; verify model availability, voice choices, quota and current [Azure OpenAI pricing](https://azure.microsoft.com/pricing/details/cognitive-services/openai-service/) first. If unavailable, explain the alternatives rather than switching regions or purchasing capacity.
2. Reuse an existing compatible model deployment when possible. For new infrastructure follow **Set up Foundry for narration** in the skill. Use the resource's Azure OpenAI endpoint, the **deployment name**, and Microsoft Entra authentication with a scoped inference role (the default), or an API key you specify, read from an environment variable. Keys never belong in the repository or handoff.
3. Before sending text, agree what can leave the machine and whether authorization covers an audition, full narration, or both. Follow the [text-to-speech quickstart](https://learn.microsoft.com/azure/ai-foundry/openai/text-to-speech-quickstart) for the deployed model's SDK/API version. Request a supported audio format, decode the file and verify speech before sending the full script. Align captions to the measured audio; do not assume the speech response contains word boundaries.
4. Keep the billable deployment, voice, delivery settings, pronunciation decisions and estimated or reported usage in the private project. Preserve validated audio between retries.

**Another provider?** Supply a local, non-secret documentation file: service and endpoint, supported models/voice IDs and locales, authentication mechanism (not credentials), supported output and timing formats, limits, data handling, licensing and price. The skill uses those instructions as reference, not consent to install software, send the script or spend money.
