import Foundation

@main struct InlineChecks {
    static func main() {
        let bold = NSAttributedString.Key("bold"), url = NSAttributedString.Key("URL"), quote = NSAttributedString.Key("quote")
        let emoji = NSAttributedString.Key("custom-emoji")
        let text = NSMutableAttributedString(string: "🙂 АБВ\nQ")
        let range = NSRange(location: 3, length: 3)
        text.addAttribute(bold, value: true, range: NSRange(location: 0, length: text.length))
        text.addAttribute(url, value: "https://example.org/", range: range)
        text.addAttribute(quote, value: true, range: range)
        text.addAttribute(emoji, value: "sticker-id", range: NSRange(location: 0, length: 2))
        let result = lunelleClearingInlineMarks(text, range: range, keys: [bold])
        precondition(result.string == text.string)
        precondition(result.attribute(bold, at: 3, effectiveRange: nil) == nil && result.attribute(bold, at: 6, effectiveRange: nil) != nil)
        precondition((result.attribute(url, at: 4, effectiveRange: nil) as? String) == "https://example.org/")
        precondition(result.attribute(quote, at: 4, effectiveRange: nil) != nil)
        precondition((result.attribute(emoji, at: 0, effectiveRange: nil) as? String) == "sticker-id")
        precondition(text.attribute(bold, at: 3, effectiveRange: nil) != nil)
        for invalid in [NSRange(location: NSNotFound, length: 1), NSRange(location: 0, length: 0), NSRange(location: 2, length: Int.max)] {
            precondition(lunelleClearingInlineMarks(text, range: invalid, keys: [bold]) === text)
        }
        print("PASS formatting-core: UTF-16 span, outer marks, URL/quote/custom emoji, original immutability, empty/out-of-bounds selections")
    }
}
