// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

enum LunelleMetadataCore {
    enum Kind { case user, group, channel, monoforum }

    // Public Telegram Bot API dialog ID conversion. Never use string concatenation.
    // MTProto IDs belong to distinct namespaces, even when raw values overlap.
    static func dialogID(_ id: Int64, kind: Kind) -> String? {
        switch kind {
        case .user:
            guard (1...1_099_511_627_775).contains(id) else { return nil }
            return String(id)
        case .group:
            guard (1...999_999_999_999).contains(id) else { return nil }
            return String(-id)
        case .channel:
            guard (1...997_852_516_352).contains(id) else { return nil }
            return String(-(1_000_000_000_000 + id))
        case .monoforum:
            guard (1_002_147_483_649...3_000_000_000_000).contains(id) else { return nil }
            return String(-(1_000_000_000_000 + id))
        }
    }

    static func dc(_ value: Int?) -> String? {
        guard let value, (1...Int(Int32.max)).contains(value) else { return nil }
        return String(value)
    }
}
