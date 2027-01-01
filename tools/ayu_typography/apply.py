#!/usr/bin/env python3
"""Apply Lunelle typography after release/unified-settings overlays, without network access."""
import argparse
import subprocess
from pathlib import Path

PIN = "4334a025cfdfcbf10ed5d98d5f07914797e7c19f"
ASSETS = Path(__file__).resolve().parent
PREFS = "submodules/TelegramUIPreferences/Sources/PresentationThemeSettings.swift"
PD = "submodules/TelegramPresentationData/Sources/PresentationData.swift"
CHAT = "submodules/TelegramPresentationData/Sources/ChatPresentationData.swift"
MENU = "submodules/SettingsUI/Sources/LunelleSettingsController.swift"
UNIT = "submodules/TelegramPresentationData/Tests/LunelleTypographyTests.swift"

def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"Expected exactly one match for {old!r}; found {s.count(old)}")
    return s.replace(old, new)

def updated_prefs(s):
    s = once(s, "public struct PresentationChatBubbleSettings: Codable, Equatable {",
        '''// These names are built-in iOS fonts only. There is no file import or font download.
public enum LunelleCodeTypeface: Int32, CaseIterable, Hashable {
    case native = 0
    case menlo = 1
    case courier = 2

    public var localPostScriptName: String? {
        switch self {
        case .native: return nil
        case .menlo: return "Menlo-Regular"
        case .courier: return "CourierNewPSMT"
        }
    }

    public var isAvailableOnDevice: Bool {
        guard let name = self.localPostScriptName else { return true }
        return UIFont(name: name, size: 17.0) != nil
    }
}

public struct PresentationChatBubbleSettings: Codable, Equatable {
    public var lunelleCodeTypeface: LunelleCodeTypeface = .native''')
    s = once(s, '        self.serifMessageFont = (try container.decodeIfPresent', '''        self.lunelleCodeTypeface = LunelleCodeTypeface(rawValue: try container.decodeIfPresent(Int32.self, forKey: "lunelleCodeFace1") ?? 0) ?? .native
        self.serifMessageFont = (try container.decodeIfPresent''')
    return once(s, '        if self.serifMessageFont {', '''        if self.lunelleCodeTypeface != .native {
            try container.encode(self.lunelleCodeTypeface.rawValue, forKey: "lunelleCodeFace1")
        }
        if self.serifMessageFont {''')

def updated_pd(s):
    s = once(s,"    public var serifMessageText: Bool\n","    public var serifMessageText: Bool\n    public var lunelleCodeTypeface: LunelleCodeTypeface = .native\n")
    anchor = "serifMessageText: settings.serifMessageFont)\n"
    return once(s,anchor,anchor+"        self.lunelleCodeTypeface = settings.lunelleCodeTypeface\n")

def updated_chat(s):
    return once(s, "        self.messageFixedFont = Font.monospace(baseFontSize)", """        self.messageFixedFont = chatBubbleCorners.lunelleCodeTypeface.localPostScriptName
            .flatMap { UIFont(name: $0, size: baseFontSize) } ?? Font.monospace(baseFontSize)""")

CASES = '''        case ayuTypeSerif(String, Bool)
        case ayuTypeFont(String, LunelleCodeTypeface, Bool, String, Bool)
        case ayuTypeTuning(String, Bool)
'''
ACTIONS = '''        case let .ayuTypeSerif(title, enabled):
            return ItemListSwitchItem(presentationData: presentationData, systemStyle: .glass, title: title, value: enabled, sectionId: section, style: .blocks, updated: { value in
                let _ = updatePresentationThemeSettingsInteractively(accountManager: model.context.sharedContext.accountManager, { settings in
                    var result = settings
                    result.chatBubbleSettings.serifMessageFont = value
                    return result
                }).start()
            })
        case let .ayuTypeFont(title, face, selected, label, available):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, enabled: available, label: label, labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .none, action: {
                guard !selected, available else { return }
                let _ = updatePresentationThemeSettingsInteractively(accountManager: model.context.sharedContext.accountManager, { settings in
                    var result = settings
                    result.chatBubbleSettings.lunelleCodeTypeface = face
                    return result
                }).start()
            })
        case let .ayuTypeTuning(title, fontSize):
            return ItemListDisclosureItem(presentationData: presentationData, systemStyle: .glass, icon: nil, title: title, label: "", labelStyle: .text, sectionId: section, style: .blocks, disclosureStyle: .arrow, action: { [model] in
                let manager = model.context.sharedContext.accountManager
                let _ = (manager.sharedData(keys: Set([ApplicationSpecificSharedDataKeys.presentationThemeSettings]))
                |> take(1) |> deliverOnMainQueue).start(next: { [weak model] view in
                    guard let model else { return }
                    let settings = view.entries[ApplicationSpecificSharedDataKeys.presentationThemeSettings]?.get(PresentationThemeSettings.self) ?? .defaultSettings
                    if fontSize {
                        model.push?(TextSizeSelectionController(context: model.context, presentationThemeSettings: settings))
                    } else {
                        model.push?(BubbleSettingsController(context: model.context, presentationThemeSettings: settings))
                    }
                })
            })
'''
ROWS = '''        entries.append(LunelleSettingsEntry(stableId: 810, section: 81, content: .header(tr("ТЕКСТ И ПУЗЫРИ", "TEXT AND BUBBLES"))))
        entries.append(LunelleSettingsEntry(stableId: 811, section: 81, content: .ayuTypeSerif(tr("Шрифт сообщений New York", "New York message text"), pd.chatBubbleCorners.serifMessageText)))
        for face in LunelleCodeTypeface.allCases {
            let title: String
            switch face {
            case .native: title = tr("Код: системный шрифт", "Code: system font")
            case .menlo: title = tr("Код: Menlo", "Code: Menlo")
            case .courier: title = tr("Код: Courier New", "Code: Courier New")
            }
            let selected = pd.chatBubbleCorners.lunelleCodeTypeface == face
            let available = face.isAvailableOnDevice
            let status = !available ? tr("Недоступен", "Unavailable") : (selected ? tr("Выбран", "Selected") : "")
            entries.append(LunelleSettingsEntry(stableId: 812 + face.rawValue, section: 81, content: .ayuTypeFont(title, face, selected, status, available)))
        }
        entries.append(LunelleSettingsEntry(stableId: 815, section: 81, content: .ayuTypeTuning(tr("Размер текста и предпросмотр", "Text size and preview"), true)))
        entries.append(LunelleSettingsEntry(stableId: 816, section: 81, content: .ayuTypeTuning(tr("Форма пузырей и предпросмотр", "Bubble shape and preview"), false)))
        entries.append(LunelleSettingsEntry(stableId: 817, section: 81, content: .footer(tr("Шрифт кода применяется к моноширинному тексту в сообщениях. Размер текста и форма пузырей меняются в стандартных настройках Telegram.", "The code font applies to monospace text in messages. Text size and bubble shape use Telegram’s standard controls."))))
'''
def updated_menu(s):
    for module in ("TelegramCore", "TelegramUIPreferences"):
        if f"import {module}\n" not in s:
            s = once(s, "import TelegramPresentationData\n", f"import TelegramPresentationData\nimport {module}\n")
    s = once(s, "        case footer(String)", CASES+"        case footer(String)")
    s = once(s, "        case let .footer(text):", ACTIONS+"        case let .footer(text):")
    return once(s, "        let controllerState = ItemListControllerState(", ROWS+"        let controllerState = ItemListControllerState(")

def planned(root):
    # Resolve every anchor before any write. Refuse double application.
    out = {}
    for path, transform in [(PREFS,updated_prefs),(PD,updated_pd),(CHAT,updated_chat),(MENU,updated_menu)]:
        original = (root/path).read_text()
        if 'LunelleCodeTypeface' in original or 'ayuTypeTuning' in original or 'lunelleCodeTypeface' in original:
            raise ValueError(f"Unexpected prior typography patch at {path}")
        out[root/path] = transform(original)
    if (root/UNIT).exists(): raise ValueError(f"Existing file: {UNIT}")
    out[root/UNIT] = (ASSETS/"LunelleTypographyTests.swift").read_text()
    return out

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("--check", action="store_true", help="Validate sources without writing")
    args = parser.parse_args()
    root = args.upstream.resolve()
    sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],text=True).strip()
    if sha != PIN: raise SystemExit("Unexpected Telegram-iOS HEAD; revalidate before applying: "+sha)
    out = planned(root)
    if not args.check:
        for path, source in out.items(): path.write_text(source)
    print(("Validated" if args.check else "Applied") + " Lunelle typography; %d files." % len(out))

if __name__ == "__main__": main()

