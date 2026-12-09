#!/usr/bin/env python3
"""Check onboarding and defaults policy without touching the host or any service."""

import argparse
import json


SKILL_DEFAULTS = {
    "orientation": "both",
    "targetLength": "standard",
    "captionStyle": "burned-and-clean",
    "themePack": "neutral",
    "yoloThemeSource": "workspace",
}
SUBJECT_THEME_PACKS = {
    "Azure Cosmos DB": "azure-cosmos-db",
    "Microsoft Fabric": "microsoft-fabric",
    "Microsoft Entra ID": "microsoft-entra-id",
    "Microsoft Foundry": "microsoft-foundry",
    "Azure OpenAI": "azure-openai",
    "Azure Speech": "azure-speech",
    "Azure App Service": "azure-app-service",
    "Azure Kubernetes Service": "azure-kubernetes-service",
}
PREFERENCE_FIELDS = frozenset({
    "authoringModel",
    "designSkill",
    "speechRoute",
    "speechAuth",
    "speechModel",
    "voice",
    "visualRoute",
    "visualModel",
    "themePack",
    "cosmosAppearance",
    "yoloThemeSource",
    "orientation",
    "narrationLanguage",
    "captionLanguage",
    "captionStyle",
    "targetLength",
})
PERMISSION_FIELDS = frozenset({"sendText", "spend", "synthesize", "useRecording"})
PROTECTED_ACTIONS = frozenset({
    "install-package",
    "download-model",
    "provision-service",
    "change-service",
    "invoke-azure",
    "assign-rbac",
    "change-auth-policy",
    "authenticate",
    "sendText",
    "spend",
    "synthesize",
    "useRecording",
})
PROTECTED_ACTION_PERMISSIONS = {
    "sendText": "sendText",
    "spend": "spend",
    "synthesize": "synthesize",
    "useRecording": "useRecording",
}
FOUNDRY_SYNTHESIS_CONSENTS = frozenset({"sendText", "spend", "synthesize"})
REMOTE_SPEECH_ROUTES = frozenset({"foundry", "azure-speech"})
GENERATED_SPEECH_ROUTES = REMOTE_SPEECH_ROUTES | {"local"}
# An absent speechAuth means Microsoft Entra ID; "key" records explicitly chosen API-key auth.
SPEECH_AUTH_METHODS = frozenset({"entra", "key"})
# The reviewed local recipe on a confirmed Copilot cloud worker; never a per-project consent.
CLOUD_LOCAL_SETUP_ACTIONS = frozenset({"install-package", "download-model"})
CLOUD_VIDEO_MODES = frozenset({"interview", "yolo"})
POLICY_SCOPES = frozenset({"video", "defaults", "onboarding"})
KNOWN_NONPROTECTED_ACTIONS = frozenset({
    "clear-defaults",
    "inspect-host",
    "invoke-onboarding",
    "read-defaults",
    "report-blocker",
    "resolve-preferences",
    "resume-video",
    "save-defaults",
})
KNOWN_ACTIONS = PROTECTED_ACTIONS | KNOWN_NONPROTECTED_ACTIONS
ONBOARDING_MARKER_VERSION = 1
BLOCKED_VIDEO_ACTIONS_ALLOWED = frozenset({
    "inspect-host", "read-defaults", "report-blocker", "resolve-preferences",
})
FIRST_RUN_FIXTURE_MODES = {
    "first-run interview": "interview",
    "declined first-run video setup": "interview",
    "clear defaults for returning user": "interview",
}
REQUIRED_FIXTURES = {
    "read-only onboarding": "onboarding",
    "declined setup": "onboarding",
    "saved defaults": "defaults",
    "show defaults": "defaults",
    "per-video override": "video",
    "clear defaults": "defaults",
    "Foundry remains selected": "video",
    "local recording remains selected": "video",
    "recording use consented": "video",
    "Foundry text transfer consented": "video",
    "local synthesis consented": "video",
    "missing route synthesis blocked": "video",
    "recording synthesis blocked": "video",
    "unsupported route synthesis blocked": "video",
    "first-run YOLO": "video",
    "unverified URL-only YOLO blocks synthesis": "video",
    "returning URL-only YOLO": "video",
    "configured Entra YOLO narration": "video",
    "one-off setup completed": "video",
    "project consent is separate": "video",
    "Foundry synthesis fully consented": "video",
    "Azure Speech synthesis fully consented": "video",
    "Copilot issue YOLO is headless": "video",
    "Direct Copilot cloud YOLO is headless": "video",
    "Copilot cloud worker sets up local narration": "video",
    "Copilot cloud worker keeps onboarded Entra route with verified Azure login": "video",
    "Copilot cloud worker without verified Azure login stays local": "video",
    "protected actions blocked": "video",
    "revision keeps existing brief": "video",
    **dict.fromkeys(FIRST_RUN_FIXTURE_MODES, "video"),
}


def action_consents(action, route):
    """Return the per-project consents required for one protected action and route."""
    permission = PROTECTED_ACTION_PERMISSIONS.get(action)
    if action in CLOUD_LOCAL_SETUP_ACTIONS:
        return frozenset({action}) if route == "local" else frozenset()
    if action == "synthesize":
        if route not in GENERATED_SPEECH_ROUTES:
            return frozenset()
        if route in REMOTE_SPEECH_ROUTES:
            return FOUNDRY_SYNTHESIS_CONSENTS
        return frozenset({"synthesize"})
    if action == "sendText":
        return frozenset({"sendText"}) if route in REMOTE_SPEECH_ROUTES else frozenset()
    if action == "useRecording":
        return frozenset({"useRecording"}) if route == "recording" else frozenset()
    return frozenset({permission}) if permission else frozenset()


def _preferences(values):
    unexpected = set(values or {}) - PREFERENCE_FIELDS
    if unexpected:
        raise ValueError(f"Not a workspace preference: {', '.join(sorted(unexpected))}")
    preferences = {name: value for name, value in (values or {}).items()
                   if value is not None}
    if "cosmosAppearance" in preferences and preferences["cosmosAppearance"] not in ("light", "dark"):
        raise ValueError("cosmosAppearance must be 'light' or 'dark'")
    if "speechAuth" in preferences and preferences["speechAuth"] not in SPEECH_AUTH_METHODS:
        raise ValueError("speechAuth must be 'entra' or 'key'")
    if "designSkill" in preferences and preferences["designSkill"] not in ("impeccable", "frontend-design", "none"):
        raise ValueError("designSkill must be 'impeccable', 'frontend-design' or 'none'")
    return preferences


def _drop_incompatible_choices(saved, explicit):
    if "speechRoute" in explicit and explicit["speechRoute"] != saved.get("speechRoute"):
        saved.pop("speechAuth", None)
        saved.pop("speechModel", None)
        saved.pop("voice", None)
    elif "speechModel" in explicit and explicit["speechModel"] != saved.get("speechModel"):
        saved.pop("voice", None)
    if "visualRoute" in explicit and explicit["visualRoute"] != saved.get("visualRoute"):
        saved.pop("visualModel", None)


def apply_defaults(profile, operation, changes=None):
    """Apply one defaults-only request in memory, without filesystem side effects."""
    current = _preferences(profile)
    requested = _preferences(changes)
    if operation == "show":
        updated = current
        action = "read-defaults"
    elif operation == "save":
        _drop_incompatible_choices(current, requested)
        updated = {**current, **requested}
        action = "save-defaults"
    elif operation == "clear":
        updated = {}
        action = "clear-defaults"
    else:
        raise ValueError(f"Unknown defaults operation: {operation}")
    return {
        "policyScope": "defaults",
        "profile": updated,
        "actions": [action],
        "protectedActions": [],
    }


def resolve_preferences(profile, overrides, existing_brief=None):
    """Resolve explicit video choices, then workspace preferences, then defaults."""
    revising = existing_brief is not None
    saved = _preferences(existing_brief if revising else profile)
    explicit = _preferences(overrides)
    _drop_incompatible_choices(saved, explicit)
    values = dict(SKILL_DEFAULTS)
    sources = dict.fromkeys(values, "skill-default")
    values.update(saved)
    sources.update(dict.fromkeys(saved, "existing-brief" if revising else "workspace-default"))
    values.update(explicit)
    sources.update(dict.fromkeys(explicit, "per-revision" if revising else "per-video"))
    return values, sources


def _has_onboarding_marker(marker):
    return (isinstance(marker, dict)
            and marker.keys() == {"version", "completed"}
            and type(marker["version"]) is int
            and marker["version"] == ONBOARDING_MARKER_VERSION
            and marker["completed"] is True)


def _yolo_remote_consent(profile, values, narration, approval, verified_entra_target):
    """Authorize one public-source take on a host-verified target; honor saved limits."""
    if not isinstance(narration, dict):
        return frozenset()
    target = narration.get("target")
    if not isinstance(target, str) or not target.strip():
        return frozenset()
    if (narration.get("publicSourceOnly") is not True
            or narration.get("alreadyAttempted") is not False
            or type(narration.get("requests")) is not int or narration["requests"] != 1):
        return frozenset()
    if type(narration.get("characters")) is not int or narration["characters"] < 1:
        return frozenset()
    # A configured grant, even an invalid one, must never be bypassed by discovery.
    binding = verified_entra_target if approval is None else approval
    if not isinstance(binding, dict) or binding.get("target") != target:
        return frozenset()
    for key in ("speechRoute", "speechModel", "voice"):
        choice = values.get(key)
        if not isinstance(choice, str) or not choice.strip() or choice != binding.get(key):
            return frozenset()
        if approval is not None and choice != (profile or {}).get(key):
            return frozenset()
    if approval is None:
        return FOUNDRY_SYNTHESIS_CONSENTS
    for field, limit, minimum in (("characters", "maxCharacters", 1),
                                  ("estimatedCostUsdMicros", "maxCostUsdMicros", 0)):
        amount, maximum = narration.get(field), approval.get(limit)
        if type(amount) is not int or type(maximum) is not int or not minimum <= amount <= maximum:
            return frozenset()
    return FOUNDRY_SYNTHESIS_CONSENTS


def plan_video(mode, source_url, profile, overrides=None, per_project_consent=None,
               setup_declined=False, existing_brief=None, requested_actions=None,
               *, onboarding_marker=None, session_setup_complete=False,
               yolo_speech_ready=False, verified_yolo_foundry=None,
               yolo_narration=None, yolo_narration_approval=None,
               verified_entra_target=None,
               copilot_issue_assignment=False, copilot_cloud_worker=False,
               azure_login_verified=False, verified_primary_subject=None):
    """Plan one project using host-supplied completion and a subject verified during intake.

    A new job on a confirmed Copilot cloud worker runs there with local narration, unless
    workspace onboarding saved a remote Entra route and the host verified the worker's Azure
    login for that identity (``azure_login_verified``).
    """
    if mode not in {"interview", "yolo", "revision"}:
        raise ValueError(f"Unknown video mode: {mode}")
    if mode == "revision" and existing_brief is None:
        raise ValueError("Revision requires existingBrief settings")
    values, sources = resolve_preferences(
        profile, overrides, existing_brief if mode == "revision" else None)
    cloud_worker = copilot_cloud_worker is True or copilot_issue_assignment is True
    cloud_job = cloud_worker and mode in CLOUD_VIDEO_MODES
    if (mode == "yolo" and not cloud_job and "speechRoute" not in values
            and verified_yolo_foundry is not None):
        foundry = _preferences(verified_yolo_foundry)
        if (foundry.keys() - {"speechModel", "voice"}
                or not all(isinstance(foundry.get(key), str) and foundry[key].strip()
                           for key in ("speechModel", "voice"))):
            raise ValueError("Verified YOLO Foundry requires a speech model and voice")
        chosen = {"speechRoute": "foundry", **foundry}
        values.update(chosen)
        sources.update(dict.fromkeys(chosen, "verified-host-default"))
        yolo_speech_ready = True
    saved_profile = profile or {}
    saved_route = saved_profile.get("speechRoute")
    workspace_complete = (_has_onboarding_marker(onboarding_marker)
                          and isinstance(saved_route, str) and bool(saved_route.strip()))
    cloud_entra = (cloud_job and workspace_complete and saved_route in REMOTE_SPEECH_ROUTES
                   and saved_profile.get("speechAuth", "entra") == "entra"
                   and azure_login_verified is True)
    if cloud_job:
        if sources.get("speechAuth") == "per-video" and values["speechAuth"] != "entra":
            raise ValueError("Remote narration on a GitHub Copilot cloud worker requires Entra ID")
        allowed_routes = {"local"} | (REMOTE_SPEECH_ROUTES if cloud_entra else set())
        if mode == "interview":
            allowed_routes |= {"recording", "none"}
        explicit_route = sources.get("speechRoute") == "per-video"
        if explicit_route and values["speechRoute"] not in allowed_routes:
            raise ValueError(
                "This GitHub Copilot cloud worker job requires local narration unless Entra "
                "onboarding and a verified Azure login allow the remote route")
        if (values["speechRoute"] == "local") if explicit_route else not cloud_entra:
            label = f"copilot-{'issue' if copilot_issue_assignment is True else 'cloud'}-{mode}"
            for field, default in (("speechRoute", "local"), ("speechModel", "kokoro"),
                                   ("voice", "auto")):
                if sources.get(field) != "per-video":
                    values[field] = default
                    sources[field] = label
            if sources.get("speechAuth") != "per-video":
                values.pop("speechAuth", None)
                sources.pop("speechAuth", None)
        # A cloud recipe or login can unblock routing, but cannot verify the billing target.
        if values.get("speechRoute") in REMOTE_SPEECH_ROUTES and yolo_speech_ready is not True:
            verified_entra_target = None
        yolo_speech_ready = True
    route = values.get("speechRoute")
    automatic = set()
    if cloud_job and route == "local":
        automatic |= CLOUD_LOCAL_SETUP_ACTIONS
        if mode == "yolo":
            automatic.add("synthesize")
    source_led_yolo = (mode == "yolo" and values["yoloThemeSource"] == "source"
                       and sources["themePack"] != "per-video")
    source_led_revision = (
        mode == "revision" and existing_brief.get("yoloThemeSource") == "source"
        and sources["themePack"] == "skill-default")
    if source_led_yolo or source_led_revision:
        values.pop("themePack")
        sources.pop("themePack")
    consent = set(per_project_consent or ())
    if consent - PERMISSION_FIELDS:
        raise ValueError(f"Unknown consent field: {', '.join(sorted(consent - PERMISSION_FIELDS))}")
    requested = set(requested_actions or ())
    if requested - KNOWN_ACTIONS:
        raise ValueError(
            f"Unknown requested action: {', '.join(sorted(requested - KNOWN_ACTIONS))}")
    url_only_yolo = mode == "yolo" and bool(source_url)
    session_complete = (
        session_setup_complete is True and isinstance(route, str)
        and (route in GENERATED_SPEECH_ROUTES or route == "recording"
             or (route == "none" and sources.get("speechRoute") == "per-video"))
    )
    onboarding_required = (mode == "interview"
                           and not cloud_job
                           and not workspace_complete
                           and not session_complete)
    yolo_blocked = mode == "yolo" and (
        not source_url or not (
            (route == "none" and sources.get("speechRoute") == "per-video")
            or (yolo_speech_ready is True and (
                route in GENERATED_SPEECH_ROUTES or route == "recording"))))
    if (url_only_yolo and not yolo_blocked and isinstance(route, str)
            and route in REMOTE_SPEECH_ROUTES):
        automatic |= _yolo_remote_consent(
            profile, values, yolo_narration, yolo_narration_approval,
            verified_entra_target if (azure_login_verified is True
                                      and values.get("speechAuth", "entra") == "entra") else None)
    authorized_permissions = consent | automatic
    subject_theme = SUBJECT_THEME_PACKS.get(verified_primary_subject)
    if (not onboarding_required and mode != "revision" and subject_theme
            and sources.get("themePack") != "per-video"):
        values["themePack"] = subject_theme
        sources["themePack"] = "subject-default"
    ask_cosmos_appearance = False
    if values.get("themePack") != "azure-cosmos-db":
        values.pop("cosmosAppearance", None)
        sources.pop("cosmosAppearance", None)
    elif not onboarding_required and "cosmosAppearance" not in values:
        if mode == "interview":
            ask_cosmos_appearance = True
        elif mode == "yolo" or (mode == "revision" and existing_brief.get("themePack") != "azure-cosmos-db"):
            values["cosmosAppearance"] = "dark"
            sources["cosmosAppearance"] = "theme-default"
        # Older Cosmos briefs have no appearance field: keep their frozen look.
    setup_invoked = onboarding_required and not setup_declined
    setup_offer = "workspace-or-this-video" if setup_invoked else None
    if route in REMOTE_SPEECH_ROUTES:
        required_permissions = {"sendText", "spend", "synthesize"}
    elif route == "recording":
        required_permissions = {"useRecording"}
    elif route == "local":
        required_permissions = {"synthesize"}
    else:
        required_permissions = set()
    actions = {"resolve-preferences"}
    if onboarding_required:
        actions.add("invoke-onboarding" if setup_invoked else "report-blocker")
    elif mode == "yolo" and (yolo_blocked or required_permissions - authorized_permissions):
        actions.add("report-blocker")
    blocked_actions = set()
    protected_actions = set()
    for action in requested:
        if action in actions:
            continue
        if onboarding_required and action not in BLOCKED_VIDEO_ACTIONS_ALLOWED:
            blocked_actions.add(action)
        elif yolo_blocked and action in {"resume-video", "sendText", "spend",
                                        "synthesize", "useRecording"}:
            blocked_actions.add(action)
        elif action in PROTECTED_ACTIONS:
            required_consents = action_consents(action, route)
            if required_consents and required_consents <= authorized_permissions:
                actions.add(action)
                protected_actions.add(action)
            else:
                blocked_actions.add(action)
        elif action == "invoke-onboarding":
            blocked_actions.add(action)
        else:
            actions.add(action)
    return {
        "policyScope": "video",
        "mode": mode,
        "urlOnlyYolo": url_only_yolo,
        "resolvedPreferences": values,
        "preferenceSources": sources,
        "askCosmosAppearance": ask_cosmos_appearance,
        "speechRoute": route,
        "copilotIssueAssignment": cloud_job and copilot_issue_assignment is True,
        "copilotCloudWorker": cloud_worker,
        "azureLoginVerified": azure_login_verified is True,
        "automaticAuthorizations": sorted(automatic),
        "onboardingRequired": onboarding_required,
        "setupOffer": setup_offer,
        "setupInvoked": setup_invoked,
        "perProjectConsent": sorted(consent),
        "permissionsRequired": sorted(required_permissions - authorized_permissions),
        "actions": sorted(actions),
        "protectedActions": sorted(protected_actions),
        "blockedActions": sorted(blocked_actions),
    }


def plan_onboarding(decision, profile=None):
    """Plan read-only discovery or a declined setup handoff."""
    if decision not in {"start", "decline"}:
        raise ValueError(f"Unknown onboarding decision: {decision}")
    return {
        "policyScope": "onboarding",
        "decision": decision,
        "profile": _preferences(profile),
        "resumeVideo": False,
        "proofStarted": False,
        "actions": ["inspect-host"] if decision == "start" else
        ["inspect-host", "report-blocker"],
        "protectedActions": [],
        "blockedActions": [],
    }


def smoke_contract():
    """Return deterministic acceptance fixtures for local automation."""
    saved = {"speechRoute": "foundry", "orientation": "portrait"}
    legacy = {**saved, "speechModel": "gpt-4o-mini-tts"}
    marker = {"version": ONBOARDING_MARKER_VERSION, "completed": True}
    url = "https://example.com/article"

    def returning(profile, **kwargs):
        return plan_video("interview", None, profile, onboarding_marker=marker, **kwargs)

    save = apply_defaults({}, "save", saved)
    show = apply_defaults(save["profile"], "show")
    override = returning(show["profile"], overrides={"orientation": "landscape"})
    cleared = apply_defaults(show["profile"], "clear")
    return {
        "contract": "make-video-onboarding-defaults-v3",
        "fixtures": [
            {"name": "read-only onboarding", **plan_onboarding("start")},
            {"name": "declined setup", **plan_onboarding("decline")},
            {"name": "saved defaults", **save},
            {"name": "show defaults", **show},
            {"name": "per-video override", **override},
            {"name": "clear defaults", **cleared},
            {"name": "Foundry remains selected",
             **returning(saved)},
            {"name": "local recording remains selected",
             **returning({"speechRoute": "recording"})},
            {"name": "recording use consented",
             **returning(
                 {"speechRoute": "recording"},
                 per_project_consent={"useRecording"},
                 requested_actions={"useRecording"})},
            {"name": "Foundry text transfer consented",
             **returning(
                 saved,
                 per_project_consent={"sendText"},
                 requested_actions={"sendText"})},
            {"name": "local synthesis consented",
             **returning(
                 {"speechRoute": "local"},
                 per_project_consent={"synthesize"},
                 requested_actions={"synthesize"})},
            {"name": "missing route synthesis blocked",
             **plan_video(
                 "revision", None, {}, existing_brief={},
                 per_project_consent={"synthesize"},
                 requested_actions={"synthesize"})},
            {"name": "recording synthesis blocked",
             **returning(
                 {"speechRoute": "recording"},
                 per_project_consent={"synthesize"},
                 requested_actions={"synthesize"})},
            {"name": "unsupported route synthesis blocked",
             **returning(
                 {"speechRoute": "remote-unknown"},
                 per_project_consent={"synthesize"},
                 requested_actions={"synthesize"})},
            {"name": "first-run interview",
             **plan_video("interview", None, {})},
            {"name": "first-run YOLO",
             **plan_video("yolo", None, {}, onboarding_marker={"version": 1})},
            {"name": "unverified URL-only YOLO blocks synthesis",
             **plan_video(
                 "yolo", url, legacy, overrides={"orientation": "landscape"},
                 per_project_consent=PERMISSION_FIELDS,
                 requested_actions={"resume-video", "sendText", "spend", "synthesize"})},
            {"name": "returning URL-only YOLO",
             **plan_video(
                 "yolo", url, legacy, onboarding_marker=marker, yolo_speech_ready=True,
                 per_project_consent=FOUNDRY_SYNTHESIS_CONSENTS,
                 requested_actions={"synthesize"})},
            {"name": "configured Entra YOLO narration",
             **plan_video(
                 "yolo", url, {**legacy, "voice": "alloy"}, yolo_speech_ready=True,
                 azure_login_verified=True, verified_entra_target={
                     "speechRoute": "foundry", "speechModel": "gpt-4o-mini-tts",
                     "voice": "alloy", "target": "checked-deployment"},
                 yolo_narration={"target": "checked-deployment", "publicSourceOnly": True,
                                 "alreadyAttempted": False, "requests": 1, "characters": 80},
                 requested_actions=PROTECTED_ACTIONS)},
            {"name": "Copilot issue YOLO is headless",
             **plan_video(
                 "yolo", url, {}, copilot_issue_assignment=True,
                 requested_actions={"synthesize", "resume-video"})},
            {"name": "Direct Copilot cloud YOLO is headless",
             **plan_video(
                 "yolo", url, legacy, copilot_cloud_worker=True,
                 overrides={"voice": "am_michael"},
                 requested_actions=PROTECTED_ACTIONS | {"resume-video"})},
            {"name": "Copilot cloud worker sets up local narration",
             **plan_video(
                 "interview", None, legacy, copilot_cloud_worker=True,
                 requested_actions=CLOUD_LOCAL_SETUP_ACTIONS | {
                     "synthesize", "invoke-azure", "resume-video"})},
            {"name": "Copilot cloud worker keeps onboarded Entra route with verified Azure login",
             **plan_video(
                 "yolo", url, legacy, onboarding_marker=marker, copilot_cloud_worker=True,
                 azure_login_verified=True, per_project_consent=FOUNDRY_SYNTHESIS_CONSENTS,
                 requested_actions=CLOUD_LOCAL_SETUP_ACTIONS | {"synthesize", "resume-video"})},
            {"name": "Copilot cloud worker without verified Azure login stays local",
             **plan_video(
                 "yolo", url, legacy, onboarding_marker=marker, copilot_cloud_worker=True,
                 per_project_consent=FOUNDRY_SYNTHESIS_CONSENTS,
                 requested_actions=CLOUD_LOCAL_SETUP_ACTIONS | {"synthesize", "sendText"})},
            {"name": "one-off setup completed",
             **plan_video(
                 "interview", None, legacy, session_setup_complete=True,
                 overrides={"speechRoute": "local", "speechModel": "kokoro"},
                 per_project_consent={"synthesize"}, requested_actions={"synthesize"})},
            {"name": "project consent is separate",
             **returning(
                 saved,
                 per_project_consent={"sendText", "spend"},
                 requested_actions={"synthesize"})},
            {"name": "Foundry synthesis fully consented",
             **returning(
                 saved,
                 per_project_consent=FOUNDRY_SYNTHESIS_CONSENTS,
                 requested_actions={"synthesize"})},
            {"name": "Azure Speech synthesis fully consented",
             **returning(
                 {"speechRoute": "azure-speech", "speechModel": "MAI-Voice-2"},
                 per_project_consent=FOUNDRY_SYNTHESIS_CONSENTS,
                 requested_actions={"synthesize"})},
            {"name": "protected actions blocked",
             **returning(
                 saved,
                 per_project_consent={"sendText"},
                 requested_actions={"install-package", "synthesize", "spend"})},
            {"name": "revision keeps existing brief",
             **plan_video(
                 "revision", None, saved, existing_brief={
                     "speechRoute": "recording", "orientation": "landscape"})},
            {"name": "clear defaults for returning user", **returning(cleared["profile"])},
            {"name": "declined first-run video setup",
             **plan_video("interview", None, {}, setup_declined=True,
                          requested_actions={"resume-video"})},
        ],
    }


def check_contract(report):
    """Validate the observable policy outcomes, not a host UI session."""
    failures = []
    fixtures = report.get("fixtures")
    if not isinstance(fixtures, list):
        return ["fixtures must be a list"]
    names = [fixture.get("name") for fixture in fixtures]
    duplicate_names = sorted({name for name in names if names.count(name) > 1})
    if duplicate_names:
        failures.append(f"duplicate fixture names: {', '.join(str(x) for x in duplicate_names)}")
    unknown_names = sorted(set(names) - set(REQUIRED_FIXTURES), key=str)
    if unknown_names:
        failures.append(f"unknown fixture names: {', '.join(str(x) for x in unknown_names)}")
    missing_names = sorted(set(REQUIRED_FIXTURES) - set(names))
    if missing_names:
        failures.append(f"missing fixture names: {', '.join(missing_names)}")
    by_name = {}
    for fixture in fixtures:
        name = fixture.get("name", "<missing>")
        by_name.setdefault(name, fixture)
        scope = fixture.get("policyScope")
        if scope not in POLICY_SCOPES:
            failures.append(f"{name}: unknown policyScope {scope!r}")
        expected_scope = REQUIRED_FIXTURES.get(name)
        if expected_scope and scope != expected_scope:
            failures.append(f"{name}: policyScope must be {expected_scope}")
        for field in ("actions", "protectedActions", "blockedActions"):
            actions = fixture.get(field, ())
            unknown_actions = set(actions) - KNOWN_ACTIONS
            if unknown_actions:
                failures.append(
                    f"{name}: unknown {field}: {', '.join(sorted(unknown_actions))}")
        consent = set(fixture.get("perProjectConsent", ()))
        automatic = set(fixture.get("automaticAuthorizations", ()))
        cloud_job = (fixture.get("copilotCloudWorker") is True
                     and fixture.get("mode") in CLOUD_VIDEO_MODES)
        expected_automatic = CLOUD_LOCAL_SETUP_ACTIONS | (
            {"synthesize"} if fixture.get("mode") == "yolo" else set())
        cloud_grant = (automatic == expected_automatic and cloud_job
                       and fixture.get("speechRoute") == "local")
        yolo_grant = (automatic == FOUNDRY_SYNTHESIS_CONSENTS
                      and fixture.get("urlOnlyYolo") is True
                      and name == "configured Entra YOLO narration"
                      and fixture.get("azureLoginVerified") is True
                      and fixture.get("resolvedPreferences", {}).get("speechAuth", "entra") == "entra"
                      and fixture.get("speechRoute") in REMOTE_SPEECH_ROUTES)
        if automatic and (fixture.get("policyScope") != "video"
                          or not (cloud_grant or yolo_grant)):
            kind = "YOLO" if automatic == FOUNDRY_SYNTHESIS_CONSENTS else "cloud"
            failures.append(f"{name}: invalid automatic {kind} authorization")
        if (cloud_job and fixture.get("speechRoute") in REMOTE_SPEECH_ROUTES
                and fixture.get("azureLoginVerified") is not True):
            failures.append(f"{name}: cloud remote route without a verified Azure login")
        planned = set(fixture.get("actions", ())) | set(
            fixture.get("protectedActions", ()))
        if expected_scope == "onboarding" or scope == "onboarding":
            if fixture.get("resumeVideo") is not False or "resume-video" in planned:
                failures.append(f"{name}: onboarding cannot resume a video")
        if expected_scope == "video":
            required = name in FIRST_RUN_FIXTURE_MODES
            declined = name == "declined first-run video setup"
            invoked = required and not declined
            offer = "workspace-or-this-video" if invoked else None
            if (fixture.get("onboardingRequired") is not required
                    or fixture.get("setupInvoked") is not invoked
                    or fixture.get("setupOffer") != offer
                    or ("invoke-onboarding" in fixture.get("actions", ())) != invoked):
                failures.append(f"{name}: incorrect onboarding gate")
            if required and fixture.get("mode") != FIRST_RUN_FIXTURE_MODES[name]:
                failures.append(f"{name}: wrong first-run mode")
            if required or fixture.get("onboardingRequired") is True:
                if planned & PROTECTED_ACTIONS:
                    failures.append(f"{name}: protected action planned before onboarding completion")
                if "resume-video" in planned:
                    failures.append(f"{name}: video resumed before onboarding completion")
                allowed = BLOCKED_VIDEO_ACTIONS_ALLOWED | {"invoke-onboarding"}
                if planned - allowed - PROTECTED_ACTIONS - {"resume-video"}:
                    failures.append(f"{name}: unexpected action planned before onboarding completion")
        for action in sorted(planned & PROTECTED_ACTIONS):
            if scope != "video":
                failures.append(f"{fixture['name']}: protected action outside video {action}")
                continue
            required_consents = action_consents(action, fixture.get("speechRoute"))
            if not required_consents or not required_consents <= consent | automatic:
                failures.append(f"{fixture['name']}: unauthorized protected action {action}")
        if set(fixture.get("blockedActions", ())) & planned:
            failures.append(f"{fixture['name']}: blocked action planned")
    if missing_names or duplicate_names or unknown_names:
        return failures
    for name in ("read-only onboarding", "declined setup"):
        if by_name[name]["proofStarted"]:
            failures.append(f"{name} started a proof")
    if by_name["saved defaults"]["profile"] != {
            "speechRoute": "foundry", "orientation": "portrait"}:
        failures.append("saved defaults changed named values")
    if by_name["per-video override"]["resolvedPreferences"]["orientation"] != "landscape":
        failures.append("per-video override did not win")
    if by_name["show defaults"]["profile"]["orientation"] != "portrait":
        failures.append("per-video override changed saved defaults")
    if by_name["clear defaults"]["profile"]:
        failures.append("clear defaults retained the profile")
    if by_name["Foundry remains selected"]["speechRoute"] != "foundry":
        failures.append("Foundry route was replaced")
    if by_name["local recording remains selected"]["speechRoute"] != "recording":
        failures.append("recording route was replaced")
    if "useRecording" not in by_name["recording use consented"]["actions"]:
        failures.append("consented recording was not planned")
    if "sendText" not in by_name["Foundry text transfer consented"]["actions"]:
        failures.append("consented Foundry text transfer was not planned")
    if "synthesize" not in by_name["local synthesis consented"]["actions"]:
        failures.append("consented local synthesis was not planned")
    for name in (
            "missing route synthesis blocked",
            "recording synthesis blocked",
            "unsupported route synthesis blocked"):
        if "synthesize" not in by_name[name]["blockedActions"]:
            failures.append(f"{name}: synthesis was not blocked")
    first_url = by_name["unverified URL-only YOLO blocks synthesis"]
    returning_url = by_name["returning URL-only YOLO"]
    for fixture in (first_url, returning_url):
        if fixture.get("mode") != "yolo" or fixture.get("urlOnlyYolo") is not True:
            failures.append(f"{fixture['name']}: expected a URL-only YOLO plan")
        if (fixture.get("speechRoute") != "foundry"
                or fixture.get("resolvedPreferences", {}).get("speechModel") != "gpt-4o-mini-tts"):
            failures.append(f"{fixture['name']}: selected route or model was replaced")
    if (set(first_url.get("blockedActions", ())) != {"resume-video", "sendText", "spend", "synthesize"}
            or set(first_url.get("perProjectConsent", ())) != PERMISSION_FIELDS
            or first_url.get("protectedActions")):
        failures.append("unverified URL-only YOLO did not block speech work despite consent")
    if (first_url.get("resolvedPreferences", {}).get("orientation") != "landscape"
            or first_url.get("preferenceSources", {}).get("orientation") != "per-video"):
        failures.append("first-run URL-only YOLO lost an explicit video override")
    if "synthesize" not in returning_url.get("protectedActions", ()):
        failures.append("returning URL-only YOLO did not plan consented synthesis")
    configured = by_name["configured Entra YOLO narration"]
    if (configured.get("automaticAuthorizations") != sorted(FOUNDRY_SYNTHESIS_CONSENTS)
            or configured.get("protectedActions") != sorted(FOUNDRY_SYNTHESIS_CONSENTS)
            or configured.get("perProjectConsent") or configured.get("permissionsRequired")
            or set(configured.get("blockedActions", ())) != PROTECTED_ACTIONS - FOUNDRY_SYNTHESIS_CONSENTS):
        failures.append("configured Entra YOLO did not authorize exactly the requested narration")
    headless = sorted(CLOUD_LOCAL_SETUP_ACTIONS | {"synthesize"})
    for name, protected in (("Copilot issue YOLO is headless", ["synthesize"]),
                            ("Direct Copilot cloud YOLO is headless", headless)):
        cloud_yolo = by_name[name]
        if (cloud_yolo.get("speechRoute") != "local"
                or cloud_yolo.get("automaticAuthorizations") != headless
                or cloud_yolo.get("onboardingRequired") is not False
                or cloud_yolo.get("permissionsRequired")
                or cloud_yolo.get("protectedActions") != protected
                or cloud_yolo.get("profile")):
            failures.append(f"{name}: expected headless local setup and synthesis only")
    direct_yolo = by_name["Direct Copilot cloud YOLO is headless"]
    direct_preferences = direct_yolo.get("resolvedPreferences", {})
    if (direct_yolo.get("copilotIssueAssignment") is not False
            or direct_preferences.get("speechModel") != "kokoro"
            or direct_preferences.get("voice") != "am_michael"
            or set(direct_yolo.get("blockedActions", ())) != PROTECTED_ACTIONS - set(headless)):
        failures.append("Direct Copilot cloud YOLO did not retain the requested local voice or block unrelated actions")
    cloud_setup = by_name["Copilot cloud worker sets up local narration"]
    if (cloud_setup.get("speechRoute") != "local"
            or cloud_setup.get("onboardingRequired") is not False
            or cloud_setup.get("automaticAuthorizations") != sorted(CLOUD_LOCAL_SETUP_ACTIONS)
            or cloud_setup.get("protectedActions") != sorted(CLOUD_LOCAL_SETUP_ACTIONS)
            or cloud_setup.get("blockedActions") != ["invoke-azure", "synthesize"]
            or "resume-video" not in cloud_setup.get("actions", ())):
        failures.append("Copilot cloud worker interview did not set up local narration "
                        "while keeping synthesis consent")
    cloud_entra = by_name[
        "Copilot cloud worker keeps onboarded Entra route with verified Azure login"]
    if (cloud_entra.get("speechRoute") != "foundry"
            or cloud_entra.get("resolvedPreferences", {}).get("speechModel") != "gpt-4o-mini-tts"
            or cloud_entra.get("automaticAuthorizations")
            or cloud_entra.get("protectedActions") != ["synthesize"]
            or cloud_entra.get("blockedActions") != sorted(CLOUD_LOCAL_SETUP_ACTIONS)):
        failures.append("Copilot cloud worker did not keep the verified Entra route under its consents")
    unverified = by_name["Copilot cloud worker without verified Azure login stays local"]
    if (unverified.get("speechRoute") != "local"
            or unverified.get("resolvedPreferences", {}).get("speechModel") != "kokoro"
            or unverified.get("protectedActions") != headless
            or unverified.get("blockedActions") != ["sendText"]):
        failures.append("Copilot cloud worker without a verified Azure login did not stay local")
    azure_speech = by_name["Azure Speech synthesis fully consented"]
    if (azure_speech.get("speechRoute") != "azure-speech"
            or azure_speech.get("resolvedPreferences", {}).get("speechModel") != "MAI-Voice-2"
            or "synthesize" not in azure_speech.get("protectedActions", ())):
        failures.append("Azure Speech did not keep the exact model or plan consented synthesis")
    one_off = by_name["one-off setup completed"]
    if (one_off.get("speechRoute") != "local"
            or one_off.get("resolvedPreferences", {}).get("speechModel") != "kokoro"
            or "synthesize" not in one_off.get("protectedActions", ())):
        failures.append("one-off setup did not resume with the explicit route and model")
    consent = by_name["project consent is separate"]
    if consent["perProjectConsent"] != ["sendText", "spend"]:
        failures.append("per-project consent was lost")
    if "synthesize" not in consent["blockedActions"]:
        failures.append("Foundry synthesis was not blocked by missing synthesis consent")
    fully_consented = by_name["Foundry synthesis fully consented"]
    if "synthesize" not in fully_consented["actions"]:
        failures.append("fully consented Foundry synthesis was not planned")
    if by_name["Foundry remains selected"]["perProjectConsent"]:
        failures.append("workspace defaults granted project consent")
    blocked = by_name["protected actions blocked"]
    if blocked["blockedActions"] != ["install-package", "spend", "synthesize"]:
        failures.append("protected setup, spend or synthesis was not blocked")
    revision = by_name["revision keeps existing brief"]
    if (revision["speechRoute"] != "recording"
            or revision["resolvedPreferences"]["orientation"] != "landscape"):
        failures.append("revision replaced existing brief route or orientation")
    declined_video = by_name["declined first-run video setup"]
    if ("report-blocker" not in declined_video.get("actions", ())
            or "resume-video" not in declined_video.get("blockedActions", ())):
        failures.append("declining first-run setup did not leave the video blocked")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="run the deterministic smoke contract and fail on a violation")
    args = parser.parse_args()
    report = smoke_contract()
    failures = check_contract(report)
    output = {**report, "passed": not failures, "failures": failures}
    print(json.dumps(output, indent=2, sort_keys=True))
    if args.check and failures:
        parser.exit(1, "\n".join(failures) + "\n")


if __name__ == "__main__":
    main()
