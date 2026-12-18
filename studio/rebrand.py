#!/usr/bin/env python3
"""Apply the rsm branding on top of upstream VectorCraft.

Only user-visible text is rebranded; crate names, file formats and other internals keep their
upstream names so `git merge upstream/main` stays easy. The script is idempotent: after merging
upstream, resolve any conflicts in favour of upstream and run it again.

    python3 studio/rebrand.py
"""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = 'rsm'
# Our release version: the app and its updater report it (CARGO_PKG_VERSION), so it must match the
# release tag (v<VERSION>). Raise it before tagging; upstream's own version is replaced.
VERSION = '1.2.2'
REPO = 'https://github.com/7mz410/CreativeStudio-rsm'
SITE = 'https://studio.creative.ps'
# Persisted names that saved preferences and files refer to; renaming them would break those.
KEEP = ('VectorCraft Default', 'VectorCraft Templates', 'VectorCraft Generic CMYK', '%VectorCraft_',
        'VectorCraft_Legacy', 'VectorCraft editing data', 'VectorCraft.portable', 'VectorCraftData',
        'the VectorCraft authors')
# Messages users see outside the UI crate (errors, warnings, command and MCP descriptions): every
# literal is renamed, KEEP aside. Files holding metadata or persisted names get EXT_FILES pairs instead.
VISIBLE = [
    'crates/mcp/src/backend.rs', 'crates/mcp/src/tools.rs',
    'apps/vectorcraft-cli/src/main.rs',
    'apps/vectorcraft/build.rs', 'apps/vectorcraft/src/gpu.rs', 'apps/vectorcraft/src/portal_save.rs',
    'apps/vectorcraft/src/mac_save_format.rs',
    'apps/vectorcraft-web/src/api.rs', 'apps/vectorcraft-web/src/web.rs',
    'crates/metafile/src/import.rs', 'crates/svg/src/import/files.rs', 'crates/color/src/palette_io.rs',
    'crates/effects/src/lib.rs', 'crates/pdf/src/presets.rs',
    # Tests that expect those messages.
    'crates/engine/src/tests/placed_document.rs',
    'crates/engine/src/cmd/fileio/tests_exportas.rs', 'crates/engine/src/cmd/fileio/tests_psdlayers.rs',
    'crates/engine/src/cmd/fileio/tests_screens.rs', 'crates/engine/src/cmd/findfiles/tests.rs',
    'crates/engine/src/tests/prefs_file.rs', 'crates/eps/src/import/tests_native.rs', 'crates/engine/src/tests/saveoptions.rs', 'crates/engine/src/tests/rasterfilters.rs',
    'crates/engine/src/tests/textimport.rs', 'crates/eps/src/import/ai/tests.rs',
    'crates/eps/src/import/tests_generators.rs', 'crates/metafile/src/tests/import.rs',
    'crates/cad/src/hpgl/tests.rs', 'crates/color/src/palette_io/tests.rs',
    'crates/engine/src/cmd/fileio/tests_cdr.rs', 'crates/engine/src/cmd/fileio/tests_cmx.rs', 'crates/engine/src/tests/colormgmt.rs',
]
VISIBLE_DIRS = ['crates/color/src/palette_io', 'crates/engine/src/cmd', 'crates/eps/src/import', 'crates/metafile/src/import', 'crates/cad/src/hpgl']
# Upstream turned these folders' mod.rs into a file beside them.
VISIBLE += ['crates/engine/src/cmd.rs', 'crates/eps/src/import.rs']
# interp.rs answers PostScript's `product` with the upstream name.
NOT_VISIBLE = {'crates/eps/src/import/interp.rs'}
# The CLI's own name in its help and messages.
CLI = 'apps/vectorcraft-cli/src/main.rs'

# Exact replacements, applied before the general rename.
SPECIFIC = {
    'crates/engine/src/cmd/findfiles/walk.rs': [
        ("VectorCraft doesn't search", "rsm doesn't search"),
    ],
    'crates/engine/src/cmd/help.rs': [
        ('pub const WEBSITE_URL: &str = "https://getartcraft.com";', f'pub const WEBSITE_URL: &str = "{SITE}";'),
        ('format!("{WEBSITE_URL}/apps/{APP_ID}")', 'WEBSITE_URL.to_string()'),
        ('format!("https://github.com/storytold/{APP_ID}")', f'"{REPO}".to_string()'),
        ('"Join Our Discord"', '"Upstream Community on Discord"'),
        ('the ArtCraft community Discord', 'the upstream ArtCraft community Discord'),
        ('"ArtCraft Website"', '"Creative Studio Project"'),
        ('["url"], "https://getartcraft.com/apps/vectorcraft");', f'["url"], "{SITE}");'),
        ('["url"], "https://github.com/storytold/vectorcraft");', f'["url"], "{REPO}");'),
        ('["website"], "https://getartcraft.com");', f'["website"], "{SITE}");'),
    ],
    'crates/engine/src/cmd/fileio/formats.rs': [
        ('label: "VectorCraft",', f'label: "{NAME}",'),
        ('label: "VectorCraft Template",', f'label: "{NAME} Template",'),
        ('extensions: &[vectorcraft_format::EXTENSION, vectorcraft_format::LEGACY_EXTENSION],',
         'extensions: &[vectorcraft_format::STUDIO_EXTENSION, vectorcraft_format::EXTENSION, vectorcraft_format::LEGACY_EXTENSION],'),
        ('pub const OPEN_EXTS: &[&str] = &[\n    "vectorcraft",', 'pub const OPEN_EXTS: &[&str] = &[\n    "rsm",\n    "vectorcraft",'),
        ('pub const PLACE_EXTS: &[&str] = &[\n    "vectorcraft",', 'pub const PLACE_EXTS: &[&str] = &[\n    "rsm",\n    "vectorcraft",'),
    ],
    'crates/ui-egui/src/place.rs': [
        ('let native = ["vectorcraft", vectorcraft_format::LEGACY_EXTENSION, "vctemplate"];',
         'let native = ["rsm", "vectorcraft", vectorcraft_format::LEGACY_EXTENSION, "vctemplate"];'),
    ],
    'crates/ui-egui/src/io.rs': [
        ('const TEMPLATE_EXTS: &[&str] = &["vctemplate", "ait", "vectorcraft", "drawcraft"];',
         'const TEMPLATE_EXTS: &[&str] = &["vctemplate", "ait", "rsm", "vectorcraft", "drawcraft"];'),
    ],
    'crates/ui-egui/src/community.rs': [
        # No separate ArtCraft website link: website and app page both lead to the Studio site.
        ("pub fn link_urls(app: &mut VectorcraftApp) -> [(&'static str, String); 3] {", "pub fn link_urls(app: &mut VectorcraftApp) -> [(&'static str, String); 2] {"),
        ('[(tl!("ArtCraft website"), url("website")), (tl!("Creative Studio Website"), url("appPage"))', '[(tl!("Creative Studio Website"), url("appPage"))'),
        ('["ArtCraft website", "Creative Studio Website", "Source code on GitHub"]', '["Creative Studio Website", "Source code on GitHub"]'),
        ('''                "https://getartcraft.com",
                "https://getartcraft.com/apps/vectorcraft",
                "https://github.com/storytold/vectorcraft"''',
         f'''                "{SITE}",
                "{SITE}",
                "{REPO}"'''),
    ],
    # Updates come from our own releases: upstream's would offer VectorCraft in place of rsm.
    # Updates: upstream's UPDATE_APP (lib.rs) checks our own repository's releases.
    'crates/ui-egui/src/lib.rs#update': [
        ('    ..craft::update::suite::VECTORCRAFT\n',
         f'    developer: "Creative Studio",\n    ..craft::update::app::App::new("{NAME}", "{NAME}", "Vector illustration", "{REPO.removeprefix("https://github.com/")}")\n'),
    ],
    # shortcut: upstream's panel docking (panel_docking.rs) replaced dock.rs; the docked panels don't flip sides in Arabic yet.
    'crates/ui-egui/src/credits.rs': [
        ('"Part of ArtCraft. MIT OR Apache-2.0.',
         '"Based on VectorCraft by the ArtCraft team. MIT OR Apache-2.0.'),
    ],
}
# Creative Studio saves documents as `.rsm` (the same contents as `.vectorcraft`, which still opens), with
# its own document icon in Finder. Applied as is, without the general rename.
EXT_FILES = {
    'crates/format/src/lib.rs': [
        (' sniff,\n};\n',
         ' sniff,\n};\n'
         '/// rsm saves documents as `.rsm` (the same contents as `.vectorcraft`).\n'
         'pub const STUDIO_EXTENSION: &str = "rsm";\n'),
        ('    ext.eq_ignore_ascii_case(EXTENSION) || ext.eq_ignore_ascii_case(LEGACY_EXTENSION)',
         '    ext.eq_ignore_ascii_case(STUDIO_EXTENSION) || ext.eq_ignore_ascii_case(EXTENSION) || ext.eq_ignore_ascii_case(LEGACY_EXTENSION)'),
        # The document's generator field stays; the errors are renamed.
        ('"not a VectorCraft file: {0}"', f'"not a {NAME} file: {{0}}"'),
        # Its tests read the renamed error (upstream wraps these in plain and raw literals).
        ('"not a VectorCraft file: format is `x`"', f'"not a {NAME} file: format is `x`"'),
        ('r#"not a VectorCraft file: invalid type: string', f'r#"not a {NAME} file: invalid type: string'),
        ('m.starts_with("not a VectorCraft file: missing field', f'm.starts_with("not a {NAME} file: missing field'),
        ('Some("not a VectorCraft file: format is `svg`")', f'Some("not a {NAME} file: format is `svg`")'),
        ('m.starts_with("not a VectorCraft file: invalid type")', f'm.starts_with("not a {NAME} file: invalid type")'),
        ('newer than this VectorCraft supports', f'newer than this {NAME} supports'),
        (': VectorCraft writes versions', f': {NAME} writes versions'),
        ('unpacks to more than VectorCraft reads', f'unpacks to more than {NAME} reads'),
    ],
    'crates/engine/src/cmd/package.rs': [
        ('format!("{stem}.{}", vectorcraft_format::EXTENSION)', 'format!("{stem}.{}", vectorcraft_format::STUDIO_EXTENSION)'),
    ],
    'packaging/macos/Info.plist.in': [
        ('<string>VectorCraft Document</string>', '<string>rsm Document</string>'),
        ('<string>VectorCraft Template</string>', '<string>rsm Template</string>'),
        # Our own document type: a type shared with other VectorCraft builds lets Finder show their icon.
        ('ai.storyteller.vectorcraft.document', 'ps.creative.studio.rsm.document'),
        ('<key>UTTypeIconFile</key>\n      <string>VectorCraft</string>', '<key>UTTypeIconFile</key>\n      <string>rsm-document</string>'),
        ('<array><string>vectorcraft</string><string>drawcraft</string></array>',
         '<array><string>rsm</string><string>vectorcraft</string><string>drawcraft</string></array>'),
    ],
    'xtask/src/bundle.rs': [
        ('.map_err(|e| format!("copy icon: {e}"))?;\n',
         '.map_err(|e| format!("copy icon: {e}"))?;\n'
         '    std::fs::copy(root.join("assets/app-icon/rsm-document.icns"), app.join("Resources/rsm-document.icns"))\n'
         '        .map_err(|e| format!("copy document icon: {e}"))?;\n'),
        ('"<array><string>vectorcraft</string><string>drawcraft</string></array>"',
         '"<array><string>rsm</string><string>vectorcraft</string><string>drawcraft</string></array>"'),
    ],
    'apps/vectorcraft-cli/src/perf.rs': [
        ('outln!("VectorCraft performance budgets', f'outln!("{NAME} performance budgets'),
    ],
    'apps/vectorcraft-cli/tests/it/fileio.rs': [
        ('out.contains("vectorcraft-cli perf [--paths N]', f'out.contains("{NAME}-cli perf [--paths N]'),
    ],
    'apps/vectorcraft-cli/tests/it/cli.rs': [
        ('err.contains("vectorcraft-cli: step 0 (-h):")', f'err.contains("{NAME}-cli: step 0 (-h):")'),
    ],
    # serverInfo's name and the tool prefix stay "vectorcraft".
    'crates/mcp/src/server.rs': [
        ('const INSTRUCTIONS: &str = "VectorCraft is', f'const INSTRUCTIONS: &str = "{NAME} is'),
        ('"title": "VectorCraft"', f'"title": "{NAME}"'),
    ],
    'apps/vectorcraft/src/main.rs': [
        # The prefs folder and eframe's app id keep "VectorCraft"; the window title and messages don't.
        ('restart VectorCraft"', f'restart {NAME}"'),
        ('so VectorCraft started again', f'so {NAME} started again'),
        ('The last start of VectorCraft ended', f'The last start of {NAME} ended'),
        ('Opens the VectorCraft desktop app', f'Opens the {NAME} desktop app'),
        ('use vectorcraft-cli:\n  vectorcraft-cli --help', f'use {NAME}-cli:\n  {NAME}-cli --help'),
    ],
    'crates/engine/src/cmd/fileio/tests.rs': [
        ('        exts,\n        [\n            "vectorcraft",', '        exts,\n        [\n            "rsm",'),
    ],
    # Packaging: the names a user sees (the app folder in the .dmg, the volume name, the Linux menu
    # entry). Bundle and binary names inside the packages stay as upstream has them.
    'packaging/macos/package.sh': [
        # The document icon the Info.plist names, and the CLI (MCP) inside the app, under our name.
        ('cp "$ROOT/assets/app-icon/vectorcraft.icns" "$APP/Contents/Resources/VectorCraft.icns"\n',
         'cp "$ROOT/assets/app-icon/vectorcraft.icns" "$APP/Contents/Resources/VectorCraft.icns"\n'
         'cp "$ROOT/assets/app-icon/rsm-document.icns" "$APP/Contents/Resources/rsm-document.icns"\n'
         'cp "$WORK/bin/vectorcraft-cli" "$APP/Contents/MacOS/rsm-cli"\n'),
        ('sign --options runtime --entitlements "$HERE/entitlements.plist" "$APP/Contents/MacOS/VectorCraft"\n',
         'sign --options runtime --entitlements "$HERE/entitlements.plist" "$APP/Contents/MacOS/rsm-cli"\n'
         'sign --options runtime --entitlements "$HERE/entitlements.plist" "$APP/Contents/MacOS/VectorCraft"\n'),
        ('VectorCraft.app', 'rsm.app'),
        ('-volname "VectorCraft"', '-volname "rsm"'),
    ],
    # The DMG window: DS_Store finds the background through the volume name, so generate.py must
    # match package.sh's -volname. Rerun packaging/macos/dmg/generate.py after a change here.
    'packaging/macos/dmg/generate.py': [
        ('VOLUME = "VectorCraft"', f'VOLUME = "{NAME}"'),
        ('ICONS = {"VectorCraft.app":', f'ICONS = {{"{NAME}.app":'),
    ],
    'packaging/macos/dmg/background.svg': [
        ('fill="#0b0b0c">VectorCraft</text>', f'fill="#0b0b0c">{NAME}</text>'),
        # The upstream cover crop is made for its dragon; ours is the whole icon on the navy panel.
        ('<rect width="232" height="400" fill="#e8573f"/><g transform="translate(-62.5,-31.0) scale(1.05)">',
         '<rect width="232" height="400" fill="#0d2d3f"/><g transform="translate(36,120) scale(0.3125)">'),
    ],
    'packaging/linux/ai.storyteller.vectorcraft.desktop': [
        ('Name=VectorCraft\n', 'Name=rsm\n'),
    ],
    'packaging/linux/ai.storyteller.vectorcraft.metainfo.xml.in': [
        ('<name>VectorCraft</name>', '<name>rsm</name>'),
    ],
}
# Tests that expect the names native saves suggest: their `.vectorcraft` file names become `.rsm`.
EXT_TESTS = {
    'crates/engine/src/tests/links.rs',
    'crates/engine/src/cmd/fileio/tests_affinity.rs',
    'crates/engine/src/tests/package.rs',
    'crates/engine/src/tests/save.rs',
    'crates/engine/src/tests/saveoptions.rs',
    'crates/engine/src/cmd/addons/document/tests.rs',
    'crates/ui-egui/src/dialogs/save_options.rs',
    'crates/ui-egui/src/dialogs/save_options/tests.rs',
    'crates/ui-egui/src/addons/document/tests.rs',
    'crates/ui-egui/src/dialogs/tests_package.rs',
    'crates/ui-egui/src/tests/nativeoptions.rs',
    'crates/ui-egui/src/tests/saveext.rs',
    'crates/engine/src/cmd/fileio/tests.rs',
    'crates/engine/src/cmd/fileio/tests_batch.rs',
    'apps/vectorcraft-cli/tests/it/fileio.rs',
    'crates/ui-egui/src/tests/picks.rs',
}
for _t in EXT_TESTS:
    EXT_FILES.setdefault(_t, [])
# Exact replacements inside string literals and catalogs, before the general rename.
LITERALS = [
    ('VectorCraft on getartcraft.com', 'Creative Studio Website'),
    (f'{NAME} Website', 'Creative Studio Website'),
    ('ArtCraft Website', 'Creative Studio Project'),
    ('Join Our Discord', 'Upstream Community on Discord'),
]
# Catalog rows for strings the rebranded UI no longer shows.
DROPPED_ROWS = {'ArtCraft website'}
# The About credit line must keep naming VectorCraft.
CREDIT = 'Based on VectorCraft by the ArtCraft team'

STRING = re.compile(r'"(?:[^"\\\n]|\\.)*"')
# String constants that run over several lines (STRING stops at the line's end).
CONST_STRING = re.compile(r'(?m)^ *(?:pub(?:\([a-z]+\))? )?const [A-Z_]+: &str = "(?:[^"\\]|\\[\s\S])*"')


def rename(text: str) -> str:
    for a, b in LITERALS:
        text = text.replace(a, b)
    if CREDIT in text or any(k in text for k in KEEP):
        return text
    return text.replace('VectorCraft', NAME)


SPECIFIC.setdefault('apps/vectorcraft/tests/it/help.rs', []).append(
    ('assert!(stdout.contains("vectorcraft-cli"),', f'assert!(stdout.contains("{NAME}-cli"),'))
SPECIFIC.setdefault('apps/vectorcraft/src/tests.rs', []).append(
    ('    ("vectorcraft", "application/x-vectorcraft"),\n', '    ("rsm", "application/x-vectorcraft"),\n    ("vectorcraft", "application/x-vectorcraft"),\n'))
# Agent first: "Let AI agents use this window" is on until the person turns it off (loopback only).
SPECIFIC.setdefault('apps/vectorcraft/src/agent_settings.rs', []).extend([
    ('let Some(saved) = read_saved(dir) else { return (AgentSettings::default(), false) };',
     'let Some(saved) = read_saved(dir) else { return (AgentSettings::default(), true) };'),
    ('let connect_agents = saved.get(CONNECT_AGENTS).and_then(Value::as_bool).unwrap_or(false);',
     'let connect_agents = saved.get(CONNECT_AGENTS).and_then(Value::as_bool).unwrap_or(true);'),
])
# Help › AI Agents… opens Preferences › AI Integrations (upstream's agent switch and folders).
SPECIFIC.setdefault('crates/ui-egui/src/menus/run.rs', []).append((
    '        "help.about" => {\n            crate::credits::open(app);\n            Ok(Value::Null)\n        }\n',
    '        "help.about" => {\n            crate::credits::open(app);\n            Ok(Value::Null)\n        }\n'
    '        "help.agents" => {\n            crate::prefs_dialog::open(app, Some(crate::agents::PAGE));\n            Ok(Value::Null)\n        }\n'))
SPECIFIC.setdefault('crates/ui-egui/src/menus/tree.rs', []).append((
    '                c("Search Commands…", "help.commandPalette"),\n                Sep,\n',
    '                c("Search Commands…", "help.commandPalette"),\n                Sep,\n                c("AI Agents…", "help.agents"),\n'))
SPECIFIC.setdefault('crates/mcp/src/ui_catalog.rs', []).append((
    f'    ("help.about", "About {NAME}", "", "{{}}"),\n',
    f'    ("help.about", "About {NAME}", "", "{{}}"),\n    ("help.agents", "AI Agents…", "", "{{}} opens Preferences › AI Integrations: let AI agents use this window, their folders and port"),\n'))
# Its tests: nothing saved, or a file from before the setting, reads as on.
SPECIFIC['apps/vectorcraft/src/agent_settings.rs'].extend([
    ('        assert_eq!(read_agents(dir.path()), (AgentSettings::default(), false));\n        let mut settings',
     '        assert_eq!(read_agents(dir.path()), (AgentSettings::default(), true));\n        let mut settings'),
    ('        assert_eq!(read_agents(dir.path()), (AgentSettings::default(), false));\n        std::fs::write(dir.path().join(SETTINGS_FILE), r#"{"whenAppClosed"',
     '        assert_eq!(read_agents(dir.path()), (AgentSettings::default(), true));\n        std::fs::write(dir.path().join(SETTINGS_FILE), r#"{"whenAppClosed"'),
    ('            (r#"{"controlPort": 7979}"#, false),', '            (r#"{"controlPort": 7979}"#, true),'),
    ('            (r#"{"controlPort": 7979, "connectAgents": "yes"}"#, false),', '            (r#"{"controlPort": 7979, "connectAgents": "yes"}"#, true),'),
])
# Applied as is (no general rename): the prefs folder names there keep "VectorCraft".
EXT_FILES.setdefault('apps/vectorcraft/src/profile_root.rs', []).append(
    ('assert_eq!(spec.display_name, "VectorCraft");', f'assert_eq!(spec.display_name, "{NAME}");'))
# help.agents is a UI command too (menus/ui_commands.rs), as in the MCP catalog.
SPECIFIC.setdefault('crates/ui-egui/src/menus/ui_commands.rs', []).append(SPECIFIC['crates/mcp/src/ui_catalog.rs'][-1])
# About lists two links (community.rs above).
SPECIFIC.setdefault('crates/ui-egui/src/chrome/tests.rs', []).append(
    ('for name in ["ArtCraft website", "Creative Studio Website", "Source code on GitHub"] {', 'for name in ["Creative Studio Website", "Source code on GitHub"] {'))
# Our releases name their installers rsm-<version>-…; the updater's test reads those names.
EXT_FILES.setdefault('crates/ui-egui/src/updates_ui.rs', []).extend([
    ('let universal = "vectorcraft-99.0.0-macos-universal.dmg";', f'let universal = "{NAME}-99.0.0-macos-universal.dmg";'),
    ('let intel = "vectorcraft-99.0.0-macos-x86_64.dmg";', f'let intel = "{NAME}-99.0.0-macos-x86_64.dmg";'),
    ('let silicon = "vectorcraft-99.0.0-macos-aarch64.dmg";', f'let silicon = "{NAME}-99.0.0-macos-aarch64.dmg";'),
])
SPECIFIC.setdefault('crates/ui-egui/src/chrome/tests.rs', []).append(
    ('["https://getartcraft.com", "https://getartcraft.com/apps/vectorcraft", "https://github.com/storytold/vectorcraft"]', f'["{SITE}", "{REPO}"]'))
# Tests upstream added that read the renamed name.
for rel, a in (('crates/mcp/src/resources.rs', '"# VectorCraft command API reference\\n"'),
               ('crates/svg/tests/it/image_orientation.rs', '"is not an image VectorCraft reads"'),
               ('crates/ui-egui/tests/safe_mode.rs', '"VectorCraft");')):
    SPECIFIC.setdefault(rel, []).append((a, a.replace('VectorCraft', NAME)))
# The suggested name is `Untitled-1.rsm`, so the other-case test types `.RSM`.
SPECIFIC.setdefault('crates/ui-egui/src/tests/saveext.rs', []).append(('"/art/Untitled-1.VECTORCRAFT"', '"/art/Untitled-1.RSM"'))
# The command palette finds Preferences by the app's name.
SPECIFIC.setdefault('crates/ui-egui/src/palette/search.rs', []).append(('"vectorcraft settings pref"', f'"{NAME} settings pref"'))
# Upstream split some files (sync 2026-11-14): rules move with the text they match.
MOVED = [
    ('crates/ui-egui/src/io.rs', 'const TEMPLATE_EXTS', 'crates/ui-egui/src/io/open.rs'),
    ('crates/ui-egui/src/lib.rs', '    /// The macOS menu bar', 'crates/ui-egui/src/services.rs'),
    ('crates/ui-egui/src/lib.rs', '    pub fn with_control', 'crates/ui-egui/src/app.rs'),
    ('crates/ui-egui/src/lib.rs', '        dialogs::show(self', 'crates/ui-egui/src/app.rs'),
    ('crates/ui-egui/src/lib.rs', '        i18n::set_current(lang)', 'crates/ui-egui/src/app.rs'),
    ('crates/ui-egui/src/widgets.rs', '    let bx = Rect::from_min_size', 'crates/ui-egui/src/widgets/toggles.rs'),
    ('crates/ui-egui/src/menus.rs', '    ("help.about"', 'crates/mcp/src/ui_catalog.rs'),
    ('crates/ui-egui/src/menus.rs', '        "help.about" =>', 'crates/ui-egui/src/menus/run.rs'),
    ('crates/ui-egui/src/menus.rs', '                c("Search Commands', 'crates/ui-egui/src/menus/tree.rs'),
]
SPECIFIC.setdefault('crates/ui-egui/src/lib.rs', []).extend(SPECIFIC.pop('crates/ui-egui/src/lib.rs#update'))
for old, start, new in MOVED:
    keep, move = [], []
    for pair in SPECIFIC.get(old, []):
        (move if pair[0].startswith(start) else keep).append(pair)
    SPECIFIC[old] = keep
    SPECIFIC.setdefault(new, []).extend(move)


for start, new in (('restart VectorCraft"', 'apps/vectorcraft/src/app.rs'),):
    old = 'apps/vectorcraft/src/main.rs'
    EXT_FILES.setdefault(new, []).extend(p for p in EXT_FILES[old] if p[0].startswith(start))
    EXT_FILES[old] = [p for p in EXT_FILES[old] if not p[0].startswith(start)]


def rebrand_rust(path: Path) -> bool:
    src = path.read_text(encoding='utf-8')
    out = src
    for a, b in SPECIFIC.get(path.relative_to(ROOT).as_posix(), []):
        if not b or b not in out:  # some replacements contain what they replace
            if a not in out and rename(a) not in out:
                print(f'MISSING in {path.relative_to(ROOT)}: {a[:70]!r}')
            out = out.replace(a, b)
    lit = (lambda t: rename(t).replace('vectorcraft-cli', f'{NAME}-cli')) if path == ROOT / CLI else rename
    out = CONST_STRING.sub(lambda m: lit(m.group(0)), out)
    out = STRING.sub(lambda m: lit(m.group(0)), out)
    if out != src:
        path.write_text(out, encoding='utf-8')
    return out != src


def source_strings() -> set:
    """Every string literal in the rebranded sources, without quotes."""
    found = set()
    for p in RUST_FILES() + [ROOT / r for r in EXT_FILES if r.endswith('.rs') and 'test' not in r and (ROOT / r).exists()]:
        found.update(m.group(0)[1:-1] for m in STRING.finditer(p.read_text(encoding='utf-8')))
    return found


def rebrand_catalog(path: Path, sources: set) -> bool:
    # Rows are `context<TAB>English<TAB>translation`. A row is renamed only when its renamed English
    # text is a string the rebranded sources use; rows for other crates' messages keep matching them.
    src = path.read_text(encoding='utf-8')
    rows = []
    for line in src.split('\n'):
        cells = line.split('\t')
        if len(cells) >= 3 and not line.startswith('#') and cells[1] in DROPPED_ROWS:
            continue
        if len(cells) >= 3 and not line.startswith('#'):
            renamed = rename(cells[1])
            # Plural rows hold every English form, `|`-separated: each must be a source string.
            if renamed != cells[1] and all(form in sources for form in renamed.split('|')):
                line = '\t'.join([cells[0], renamed, *(rename(c) for c in cells[2:])])
            # Upstream's "VectorCraft on getartcraft.com" translations name a site we don't link.
            if line.split('\t')[1] == 'Creative Studio Website' and 'getartcraft.com' in line:
                line = '\t'.join([cells[0], 'Creative Studio Website', 'Creative Studio'])
        rows.append(line)
    out = '\n'.join(rows)
    if out != src:
        path.write_text(out, encoding='utf-8')
    return out != src


def rebrand_plist(path: Path) -> bool:
    src = path.read_text(encoding='utf-8')
    out = re.sub(r'(<key>CFBundle(?:Display)?Name</key>\s*<string>)VectorCraft(</string>)', rf'\g<1>{NAME}\2', src)
    out = out.replace('<string>ai.storyteller.vectorcraft</string>', '<string>ps.creative.studio.rsm</string>')
    if out != src:
        path.write_text(out, encoding='utf-8')
    return out != src


def RUST_FILES():
    visible = {ROOT / p for p in VISIBLE}
    for d in VISIBLE_DIRS:
        visible.update(p for p in (ROOT / d).rglob('*.rs')
                       if 'test' not in p.name and p.relative_to(ROOT).as_posix() not in NOT_VISIBLE)
    ui = set((ROOT / 'crates/ui-egui/src').rglob('*.rs'))
    engine = {ROOT / p for p in SPECIFIC if p.startswith(('crates/', 'apps/')) and p.endswith('.rs') and (ROOT / p).exists()}
    return [p for p in sorted(ui) + sorted((engine | visible) - ui) if p.exists() or print(f'GONE: {p.relative_to(ROOT)}')]


def set_version() -> bool:
    toml = ROOT / 'Cargo.toml'
    src = toml.read_text(encoding='utf-8')
    out = re.sub(r'(\[workspace\.package\]\nversion = )"[^"]+"', f'\\1"{VERSION}"', src, count=1)
    if out == src:
        return False
    toml.write_text(out, encoding='utf-8')
    # Cargo.lock lists the workspace crates' versions too (release builds use --locked).
    subprocess.run(['cargo', 'update', '--workspace', '--offline', '-q'], cwd=ROOT, check=False)
    return True


def main():
    if set_version():
        print(f'version {VERSION}')
    changed = []
    for p in RUST_FILES():
        if rebrand_rust(p):
            changed.append(p)
    sources = source_strings()
    # Rows for Creative Studio's own UI strings (studio/i18n/<lang>.tsv; Arabic comes from ar-work).
    for extra in sorted((ROOT / 'studio/i18n').glob('*.tsv')):
        cat = ROOT / 'crates/ui-egui/src/i18n' / extra.name
        src = cat.read_text(encoding='utf-8')
        keys = {tuple(l.split('\t')[:2]) for l in src.split('\n') if not l.startswith('#')}
        rows = [l for l in extra.read_text(encoding='utf-8').split('\n') if l and tuple(l.split('\t')[:2]) not in keys]
        if rows:
            cat.write_text(src.rstrip('\n') + '\n' + '\n'.join(rows) + '\n', encoding='utf-8')
            changed.append(cat)
    for p in sorted((ROOT / 'crates/ui-egui/src/i18n').glob('*.tsv')):
        if rebrand_catalog(p, sources):
            changed.append(p)
    web = ROOT / 'apps/vectorcraft-web/index.html'
    html = web.read_text(encoding='utf-8')
    branded = html.replace('<title>VectorCraft</title>', f'<title>{NAME}</title>').replace('Loading VectorCraft&hellip;', f'Loading {NAME}&hellip;')\
        .replace('apple-mobile-web-app-title" content="VectorCraft"', f'apple-mobile-web-app-title" content="{NAME}"')
    if branded != html:
        web.write_text(branded, encoding='utf-8')
        changed.append(web)
    if rebrand_plist(ROOT / 'packaging/macos/Info.plist.in'):
        changed.append(ROOT / 'packaging/macos/Info.plist.in')
    for rel, pairs in EXT_FILES.items():
        path = ROOT / rel
        if not path.exists():
            print(f'GONE (extension rules): {rel}')
            continue
        src = path.read_text(encoding='utf-8')
        out = src
        for a, b in pairs:
            # 7rrek renames the constant on top of this; don't add a second one.
            if a.startswith('pub const LEGACY_EXTENSION') and 'pub const STUDIO_EXTENSION' in out:
                continue
            if not b or b not in out:
                if a not in out:
                    print(f'MISSING in {rel}: {a[:70]!r}')
                out = out.replace(a, b)
        if rel in EXT_TESTS:
            # The PDF attachment's internal name keeps the upstream format name (crates/pdf EDITING_FILE).
            out = out.replace('vectorcraft-editing.vectorcraft', '\x00EDITING\x00')
            out = re.sub(r'\.vectorcraft\b(?!_)', '.rsm', out)
            out = out.replace('\x00EDITING\x00', 'vectorcraft-editing.vectorcraft')
        if out != src:
            path.write_text(out, encoding='utf-8')
            changed.append(path)
    for p in changed:
        print('rebranded', p.relative_to(ROOT))
    # Shorter names can let rustfmt join lines; keep `cargo fmt --check` green.
    if any(p.suffix == '.rs' for p in changed):
        subprocess.run(['cargo', 'fmt', '--all'], cwd=ROOT, check=True)


if __name__ == '__main__':
    main()


# Creative Studio: the app's Arabic name in its Arabic interface (studio/arabic_names.py).
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import arabic_names  # noqa: E402
for _p in arabic_names.apply(ROOT, NAME, "رسم"):
    print("rebranded", _p.relative_to(ROOT))
