import Foundation

// Ephemeral rows only. The record ID is never exposed on screen or persisted.
struct LunelleAccountChoice: Equatable {
    let id: Int64
    let isTest: Bool
    let name: String
}

enum LunelleAccountChoices {
    static func visible(_ records: [LunelleAccountChoice], owner: Int64, primary: Int64?, isTest: Bool) -> [LunelleAccountChoice] {
        guard primary == owner else { return [] }
        let same = records.filter { $0.isTest == isTest }
        guard same.contains(where: { $0.id == owner }),
              Set(same.map { $0.id }).count == same.count else { return [] }
        return same
    }

    static func canSwitch(_ target: Int64, records: [LunelleAccountChoice], owner: Int64, primary: Int64?, isTest: Bool) -> Bool {
        return target != owner && visible(records, owner: owner, primary: primary, isTest: isTest).contains { $0.id == target }
    }

    // Input is the local profile's first/last name, never its phone number.
    // Flatten line breaks and ignore embedded direction overrides in button labels.
    static func cleanName(_ name: String) -> String {
        let controls = CharacterSet.controlCharacters.union(CharacterSet(charactersIn: "\u{202A}\u{202B}\u{202C}\u{202D}\u{202E}\u{2066}\u{2067}\u{2068}\u{2069}")).union(.whitespacesAndNewlines)
        return name.components(separatedBy: controls).filter { !$0.isEmpty }.joined(separator: " ")
    }

    // Duplicate and unnamed profiles get a visible ordinal, not an internal ID.
    static func titles(_ rows: [LunelleAccountChoice], fallback: String) -> [String] {
        let names = rows.map { cleanName($0.name) }
        return names.enumerated().map { index, name in
            if name.isEmpty { return "\(fallback) \(index + 1)" }
            if names.filter({ $0 == name }).count > 1 { return "\(name) · \(index + 1)" }
            return name
        }
    }
}
