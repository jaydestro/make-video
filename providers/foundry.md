# Hosted narration: Microsoft Foundry

Local models cost nothing per speech request and can run offline. Choose Foundry if you prefer a managed model to installing voice weights. Foundry bills usage to your Azure subscription. No account is needed to play this repo's [six local samples](../examples/voices/README.md).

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
