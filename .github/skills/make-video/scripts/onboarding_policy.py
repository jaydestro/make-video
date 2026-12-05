#!/usr/bin/env python3
"""Check onboarding and defaults policy without touching the host or any service."""

import argparse
import json


SKILL_DEFAULTS = {
    "orientation": "both",
    "targetLength": "standard",
    "captionStyle": "burned-and-clean",
}
PREFERENCE_FIELDS = frozenset({
    "speechRoute",
    "voice",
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
GENERATED_SPEECH_ROUTES = frozenset({"foundry", "local"})
POLICY_SCOPES = frozenset({"video", "defaults", "onboarding"})
KNOWN_NONPROTECTED_ACTIONS = frozenset({
    "clear-defaults",
    "inspect-host",
    "read-defaults",
    "report-blocker",
    "resolve-preferences",
    "resume-video",
    "save-defaults",
})
KNOWN_ACTIONS = PROTECTED_ACTIONS | KNOWN_NONPROTECTED_ACTIONS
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
    "URL-only YOLO skips setup": "video",
    "project consent is separate": "video",
    "Foundry synthesis fully consented": "video",
    "protected actions blocked": "video",
    "revision keeps existing brief": "video",
    "clear then just this video": "video",
}


def action_consents(action, route):
    """Return the per-project consents required for one protected action and route."""
    permission = PROTECTED_ACTION_PERMISSIONS.get(action)
    if action == "synthesize":
        if route not in GENERATED_SPEECH_ROUTES:
            return frozenset()
        if route == "foundry":
            return FOUNDRY_SYNTHESIS_CONSENTS
        return frozenset({"synthesize"})
    if action == "sendText":
        return frozenset({"sendText"}) if route == "foundry" else frozenset()
    if action == "useRecording":
        return frozenset({"useRecording"}) if route == "recording" else frozenset()
    return frozenset({permission}) if permission else frozenset()


def _preferences(values):
    unexpected = set(values or {}) - PREFERENCE_FIELDS
    if unexpected:
        raise ValueError(f"Not a workspace preference: {', '.join(sorted(unexpected))}")
    return {name: value for name, value in (values or {}).items()
            if value is not None}


def apply_defaults(profile, operation, changes=None):
    """Apply one defaults-only request in memory, without filesystem side effects."""
    current = _preferences(profile)
    requested = _preferences(changes)
    if operation == "show":
        updated = current
        action = "read-defaults"
    elif operation == "save":
        updated = dict(current)
        updated.update(requested)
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
    if existing_brief is not None:
        existing = _preferences(existing_brief)
        explicit = _preferences(overrides)
        values = dict(SKILL_DEFAULTS)
        sources = dict.fromkeys(values, "skill-default")
        values.update(existing)
        sources.update(dict.fromkeys(existing, "existing-brief"))
        values.update(explicit)
        sources.update(dict.fromkeys(explicit, "per-revision"))
        return values, sources
    saved = _preferences(profile)
    explicit = _preferences(overrides)
    values = dict(SKILL_DEFAULTS)
    sources = dict.fromkeys(values, "skill-default")
    values.update(saved)
    sources.update(dict.fromkeys(saved, "workspace-default"))
    values.update(explicit)
    sources.update(dict.fromkeys(explicit, "per-video"))
    return values, sources


def plan_video(mode, source_url, profile, overrides=None, per_project_consent=None,
               setup_declined=False, existing_brief=None, requested_actions=None):
    """Resolve one project's policy without executing narration, setup or spending."""
    if mode not in {"interview", "yolo", "revision"}:
        raise ValueError(f"Unknown video mode: {mode}")
    if mode == "revision" and existing_brief is None:
        raise ValueError("Revision requires existingBrief settings")
    values, sources = resolve_preferences(
        profile, overrides, existing_brief if mode == "revision" else None)
    consent = set(per_project_consent or ())
    if consent - PERMISSION_FIELDS:
        raise ValueError(f"Unknown consent field: {', '.join(sorted(consent - PERMISSION_FIELDS))}")
    requested = set(requested_actions or ())
    if requested - KNOWN_ACTIONS:
        raise ValueError(
            f"Unknown requested action: {', '.join(sorted(requested - KNOWN_ACTIONS))}")
    url_only_yolo = mode == "yolo" and bool(source_url)
    setup_invoked = False
    setup_offer = None
    if not url_only_yolo and mode != "revision" and not profile and not setup_declined:
        setup_offer = "workspace-or-this-video"
    route = values.get("speechRoute")
    if route == "foundry":
        required_permissions = {"sendText", "spend", "synthesize"}
    elif route == "recording":
        required_permissions = {"useRecording"}
    elif route == "local":
        required_permissions = {"synthesize"}
    else:
        required_permissions = set()
    actions = ["resolve-preferences"]
    blocked_actions = []
    protected_actions = []
    for action in requested:
        if action in PROTECTED_ACTIONS:
            required_consents = action_consents(action, route)
            if required_consents and required_consents <= consent:
                actions.append(action)
                protected_actions.append(action)
            else:
                blocked_actions.append(action)
        else:
            actions.append(action)
    return {
        "policyScope": "video",
        "mode": mode,
        "urlOnlyYolo": url_only_yolo,
        "resolvedPreferences": values,
        "preferenceSources": sources,
        "speechRoute": route,
        "setupOffer": setup_offer,
        "setupInvoked": setup_invoked,
        "perProjectConsent": sorted(consent),
        "permissionsRequired": sorted(required_permissions - consent),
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
        "resumeVideo": decision == "decline",
        "proofStarted": False,
        "actions": ["inspect-host"] if decision == "start" else
        ["inspect-host", "report-blocker", "resume-video"],
        "protectedActions": [],
        "blockedActions": [],
    }


def smoke_contract():
    """Return deterministic acceptance fixtures for local automation."""
    saved = {"speechRoute": "foundry", "orientation": "portrait"}
    save = apply_defaults({}, "save", saved)
    show = apply_defaults(save["profile"], "show")
    override = plan_video("interview", None, show["profile"],
                          {"orientation": "landscape"})
    cleared = apply_defaults(show["profile"], "clear")
    just_this_video = plan_video(
        "interview", None, cleared["profile"], setup_declined=True)
    return {
        "contract": "make-video-onboarding-defaults-v1",
        "fixtures": [
            {"name": "read-only onboarding", **plan_onboarding("start")},
            {"name": "declined setup", **plan_onboarding("decline")},
            {"name": "saved defaults", **save},
            {"name": "show defaults", **show},
            {"name": "per-video override", **override},
            {"name": "clear defaults", **cleared},
            {"name": "Foundry remains selected",
             **plan_video("interview", None, saved)},
            {"name": "local recording remains selected",
             **plan_video("interview", None, {"speechRoute": "recording"})},
            {"name": "recording use consented",
             **plan_video(
                 "interview", None, {"speechRoute": "recording"},
                 per_project_consent={"useRecording"},
                 requested_actions={"useRecording"})},
            {"name": "Foundry text transfer consented",
             **plan_video(
                 "interview", None, saved,
                 per_project_consent={"sendText"},
                 requested_actions={"sendText"})},
            {"name": "local synthesis consented",
             **plan_video(
                 "interview", None, {"speechRoute": "local"},
                 per_project_consent={"synthesize"},
                 requested_actions={"synthesize"})},
            {"name": "missing route synthesis blocked",
             **plan_video(
                 "interview", None, {},
                 per_project_consent={"synthesize"},
                 requested_actions={"synthesize"})},
            {"name": "recording synthesis blocked",
             **plan_video(
                 "interview", None, {"speechRoute": "recording"},
                 per_project_consent={"synthesize"},
                 requested_actions={"synthesize"})},
            {"name": "unsupported route synthesis blocked",
             **plan_video(
                 "interview", None, {"speechRoute": "remote-unknown"},
                 per_project_consent={"synthesize"},
                 requested_actions={"synthesize"})},
            {"name": "URL-only YOLO skips setup",
             **plan_video("yolo", "https://example.com/article", saved)},
            {"name": "project consent is separate",
             **plan_video(
                 "interview", None, saved,
                 per_project_consent={"sendText", "spend"},
                 requested_actions={"synthesize"})},
            {"name": "Foundry synthesis fully consented",
             **plan_video(
                 "interview", None, saved,
                 per_project_consent=FOUNDRY_SYNTHESIS_CONSENTS,
                 requested_actions={"synthesize"})},
            {"name": "protected actions blocked",
             **plan_video(
                 "interview", None, saved,
                 per_project_consent={"sendText"},
                 requested_actions={"install-package", "synthesize", "spend"})},
            {"name": "revision keeps existing brief",
             **plan_video(
                 "revision", None, saved, existing_brief={
                     "speechRoute": "recording", "orientation": "landscape"})},
            {"name": "clear then just this video", **just_this_video},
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
        planned = set(fixture.get("actions", ())) | set(
            fixture.get("protectedActions", ()))
        for action in sorted(planned & PROTECTED_ACTIONS):
            if scope != "video":
                failures.append(f"{fixture['name']}: protected action outside video {action}")
                continue
            required_consents = action_consents(action, fixture.get("speechRoute"))
            if not required_consents or not required_consents <= consent:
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
    url = by_name["URL-only YOLO skips setup"]
    if not url["urlOnlyYolo"] or url["setupInvoked"] or url["setupOffer"]:
        failures.append("URL-only YOLO invoked or offered setup")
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
    if by_name["clear then just this video"]["setupOffer"]:
        failures.append("cleared setup was offered again after Just this video")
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
