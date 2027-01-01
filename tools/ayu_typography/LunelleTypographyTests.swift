import Foundation
import UIKit
import XCTest
import Display
import TelegramUIPreferences
import TelegramPresentationData

final class LunelleTypographyTests: XCTestCase {
    func testOldSettingsAndUnknownFutureValues() throws {
        let blank = try JSONDecoder().decode(PresentationChatBubbleSettings.self, from: Data("{}".utf8))
        XCTAssertEqual(blank.lunelleCodeTypeface, .native)
        let future = try JSONDecoder().decode(PresentationChatBubbleSettings.self, from: Data(#"{"lunelleCodeFace1":99}"#.utf8))
        XCTAssertEqual(future.lunelleCodeTypeface, .native)
        let encoded = try JSONEncoder().encode(blank)
        let fields = try XCTUnwrap(JSONSerialization.jsonObject(with: encoded) as? [String: Any])
        XCTAssertNil(fields["lunelleCodeFace1"])
    }

    func testPersistAndRenderAtAllChatSizes() throws {
        let base = defaultPresentationData()
        for face in LunelleCodeTypeface.allCases {
            for serif in [true, false] {
                for bubbles in [true, false] {
                    var stored = PresentationChatBubbleSettings.default
                    stored.lunelleCodeTypeface = face
                    stored.bubbleMode = bubbles
                    stored.serifMessageFont = serif
                    let decoded = try JSONDecoder().decode(PresentationChatBubbleSettings.self, from: JSONEncoder().encode(stored))
                    XCTAssertEqual(stored, decoded)
                    let corners = PresentationChatBubbleCorners(settings: decoded)
                    XCTAssertEqual(corners.lunelleCodeTypeface, face)
                    XCTAssertEqual(corners.serifMessageText, serif)
                    for size in PresentationFontSize.allCases {
                        let pd = ChatPresentationData(
                            theme: ChatPresentationThemeData(theme: base.theme, wallpaper: base.chatWallpaper),
                            fontSize: size, strings: base.strings, dateTimeFormat: base.dateTimeFormat,
                            nameDisplayOrder: base.nameDisplayOrder, disableAnimations: true, largeEmoji: true,
                            chatBubbleCorners: corners
                        )
                        let point = size.baseDisplaySize
                        let expected = face.localPostScriptName.flatMap { UIFont(name: $0, size: point) } ?? Font.monospace(point)
                        XCTAssertEqual(pd.messageFixedFont.fontName, expected.fontName)
                        XCTAssertEqual(pd.messageFixedFont.pointSize, expected.pointSize)
                        XCTAssertEqual(pd.messageFont.fontName, Font.regular(point).fontName)
                        XCTAssertEqual(pd.messageBoldFont.fontName, Font.bold(point).fontName)
                        XCTAssertEqual(pd.messageEmojiFont, Font.regular(53))
                        XCTAssertEqual(pd.messageTextFonts != nil, serif)
                    }
                }
            }
        }
    }
}
