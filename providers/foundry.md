# Hosted narration: Microsoft Foundry

Local models cost nothing per speech request and can run offline. Choose Foundry if you prefer a managed model to installing voice weights. Foundry bills usage to your Azure subscription. No account is needed to play this repo's [six local samples](../examples/voices/README.md).

## Install and sign in

In agent chat, use **`/make-video foundry`** or say **"Set up Foundry for narration."** This configures the provider; paid speech still requires separate permission. Use `/make-video onboarding` when you also want the workspace readiness and narrated-video proof.

For Foundry narration on your computer, install **Azure CLI** and sign in with **Microsoft Entra ID**. The bundled helper also needs **Python 3.10+**, with no extra Python packages. Azure CLI is `az`; GitHub CLI (`gh`), Azure Developer CLI (`azd`), Bicep, and local voice-model downloads are not required.

| Platform | Azure CLI setup |
| --- | --- |
| Windows | `winget install --exact --id Microsoft.AzureCLI`, then reopen the terminal. See [Windows installation](https://learn.microsoft.com/cli/azure/install-azure-cli-windows). |
| macOS | With Homebrew: `brew update && brew install azure-cli`. See [macOS installation](https://learn.microsoft.com/cli/azure/install-azure-cli-macos). |
| Linux | Follow the [official instructions for your distribution](https://learn.microsoft.com/cli/azure/install-azure-cli-linux), including Microsoft's package repository. Do not assume a distribution's default `apt` repository contains Azure CLI. |

Ask the agent to help with missing dependencies; it must ask before installing them. Install Python from [python.org](https://www.python.org/downloads/) or your OS package manager only if needed. FFmpeg/ffprobe and fonts are needed for the standard **video renderer**, not for the speech API itself.

Run these commands in the same environment that will generate narration:

```text
az version
az login
az account show --query "{subscription:name,id:id,tenant:tenantId}" --output json
```

Complete sign-in yourself in your approved browser. For a specific tenant, use `az login --tenant <tenant-id>`. On a headless host that permits interactive device sign-in, use `az login --use-device-code`. Never paste credentials or access tokens into chat. An existing valid login can be reused; do not log in again unnecessarily.

If you have multiple subscriptions, onboarding asks which to use and passes its ID explicitly in later operations. A GitHub login is not an Azure login. A hosted worker cannot use your laptop's login: it needs its own approved Entra connection, such as a configured workload identity. An authenticated Azure MCP tool can handle management without local CLI login, but using this Python helper still requires the worker's authenticated Azure CLI.

## What onboarding needs from you

An Azure account alone is not enough. After sign-in, the agent discovers resources and asks only unanswered choices, one at a time:

1. **Target:** tenant/subscription, reuse or create a Foundry account, and a region if creating one. Existing endpoints and deployment IDs are discovered rather than typed from memory.
2. **Permission to fill the gaps:** the proposed account/deployment, model version, capacity, required role assignment and `Owner` tag if creating resources. An account plus a TTS deployment suffices; no project or voice agent is needed.
3. **Permission to test:** exact sample text ("Hello, world!" for onboarding), voice, expected cost and budget. This is separate from permission to provision and does not authorize full narration.

The agent verifies provider registration, model availability, quota, network reachability and permissions. Provisioning requires resource-management access; inference requires `Cognitive Services OpenAI User` scoped to the account. Role assignments require separate RBAC permission. If you lack it, onboarding supplies the administrator with the principal, account scope and requested role; it does not ask everyone to become subscription Owner.

New accounts use `AIServices`, SKU `S0`, a custom subdomain and `disableLocalAuth: true`. Existing shared networking/authentication settings are not changed without separate approval. No key-based fallback is allowed. Saving preferences never saves a token or future spending permission.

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

For a standalone installation, the agent resolves the actual installed folder; no clone is necessary. `doctor` checks tools and the existing CLI session. `check` reads the selected account/deployment without sending speech. Neither installs software, logs in, creates resources, assigns roles, or proves that inference will succeed.

After approval, put the exact authorized text in a UTF-8 file in a fresh private workspace directory and run:

```powershell
py .github\skills\make-video\scripts\foundry.py synthesize --account-id "<account-ARM-ID>" --deployment "<deployment-name>" --voice alloy --text-file ".local\foundry-v1\text.txt" --out ".local\foundry-v1\narration.wav" --approve-synthesis
```

On macOS/Linux use `python3` and forward-slash paths. Choose a voice supported by the selected model; `alloy` is an example, not a Speech HD voice. The approval flag records an operator decision for this invocation; it is **not a billing cap**. The helper uses Azure CLI to obtain an Entra token in memory, derives the OpenAI endpoint from ARM, sends one exact-text speech request, validates the WAV, and refuses to overwrite an existing take. It does not retry billed requests automatically. The CLI helper currently targets Azure public cloud and `gpt-4o-mini-tts`; use another explicitly verified route for other clouds or models.

If a call fails, distinguish missing sign-in, incorrect tenant/subscription, missing deployment, inference-role propagation, network restrictions and quota. Do not fix a 403 by enabling key authentication or opening a shared account's firewall.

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
2. Reuse an existing compatible model deployment when possible. For new infrastructure follow **Set up Foundry for narration** in the skill. Use the resource's Azure OpenAI endpoint, the **deployment name**, Microsoft Entra authentication, and a scoped inference role. No keys belong in the repository or handoff.
3. Before sending text, agree what can leave the machine and whether authorization covers an audition, full narration, or both. Follow the [text-to-speech quickstart](https://learn.microsoft.com/azure/ai-foundry/openai/text-to-speech-quickstart) for the deployed model's SDK/API version. Request a supported audio format, decode the file and verify speech before sending the full script. Align captions to the measured audio; do not assume the speech response contains word boundaries.
4. Keep the billable deployment, voice, delivery settings, pronunciation decisions and estimated or reported usage in the private project. Preserve validated audio between retries.

**Another provider?** Supply a local, non-secret documentation file: service and endpoint, supported models/voice IDs and locales, authentication mechanism (not credentials), supported output and timing formats, limits, data handling, licensing and price. The skill uses those instructions as reference, not consent to install software, send the script or spend money.
