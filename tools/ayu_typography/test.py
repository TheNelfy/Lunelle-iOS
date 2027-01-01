#!/usr/bin/env python3
"""Offline source regression checks on a built overlay tree (no account or network)."""
import argparse
from pathlib import Path
import re
import apply

def verify(root):
    prefs, pd, chat, menu = [(root / p).read_text() for p in (apply.PREFS, apply.PD, apply.CHAT, apply.MENU)]
    assert prefs.count('forKey: "lunelleCodeFace1"') == 2
    assert 'case .menlo: return "Menlo-Regular"' in prefs and 'case .courier: return "CourierNewPSMT"' in prefs
    assert "?? .native" in prefs
    assert "var lunelleCodeTypeface: LunelleCodeTypeface = .native" in pd
    assert "self.lunelleCodeTypeface = settings.lunelleCodeTypeface" in pd
    assert "chatBubbleCorners.lunelleCodeTypeface.localPostScriptName" in chat
    assert "self.messageEmojiFont = Font.regular(53.0)" in chat
    assert "self.messageBoldFont = Font.bold(baseFontSize)" in chat
    assert "self.messageTextFonts = ChatPresentationData.messageTextFonts(serif: chatBubbleCorners.serifMessageText" in chat
    assert menu.count("case ayuTypeTuning(")==1 and menu.count("case let .ayuTypeTuning(")==1
    assert menu.count("case let .ayuTypeFont(")==1 and "LunelleCodeTypeface.allCases" in menu
    # Xcode 27.1 rejects a nested weak capture of an implicitly strong outer reference.
    assert menu.count("disclosureStyle: .arrow, action: { [model] in\n                let manager = model.context.sharedContext.accountManager") == 1
    assert "start(next: { [weak model] view in" in menu
    for x in ("result.chatBubbleSettings.serifMessageFont = value", "result.chatBubbleSettings.lunelleCodeTypeface = face",
            "TextSizeSelectionController(context: model.context", "BubbleSettingsController(context: model.context",
            "enabled: available", "let selected = pd.chatBubbleCorners.lunelleCodeTypeface == face"):
        assert x in menu, x
    ids = re.findall(r'stableId: (\d+), section: 81,', menu)
    assert ids == ['810','811','815','816','817']
    assert menu.count('stableId: 812 + face.rawValue, section: 81') == 1
    text = (root/"submodules/TelegramUI/Components/Chat/ChatMessageTextBubbleContentNode/Sources/ChatMessageTextBubbleContentNode.swift").read_text()
    assert 'fixedFont: item.presentationData.messageFixedFont' in text
    entities = (root/"submodules/TextFormat/Sources/StringWithAppliedEntities.swift").read_text()
    assert 'font = fixedFont' in entities
    x=(root/apply.UNIT).read_text()
    assert 'testOldSettingsAndUnknownFutureValues' in x and 'testPersistAndRenderAtAllChatSizes' in x
    print("PASS: persistence, font propagation, renderer, native routes and menu wiring source checks.")

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("upstream",type=Path);verify(p.parse_args().upstream)
