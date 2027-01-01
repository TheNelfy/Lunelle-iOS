// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import TelegramCore

/// Only project the range covered by a real, currently loaded page. Never
/// materialize a dialog, a hole, an unrelated topic or a duplicate live row.
enum LunelleTimeline {
    struct Position: Comparable {
        let date: Int32
        let id: Int32
        static func < (lhs: Self, rhs: Self) -> Bool {
            return (lhs.date, lhs.id) < (rhs.date, rhs.id)
        }
    }

    static func rows(_ values: [LunelleDeletedMessage], peer: Int64, thread: Int64?,
                     loaded: [Position], hasEarlier: Bool, hasLater: Bool) -> [LunelleDeletedMessage] {
        guard !values.isEmpty, let start = loaded.min(), let end = loaded.max() else { return [] }
        var taken = Set(loaded.map { $0.id })
        return values.filter { value in
            let position = Position(date: value.sent, id: value.message)
            guard value.peer == peer, value.message > 0, value.sent > 0,
                  thread == nil || value.thread == thread,
                  !hasEarlier || start <= position, !hasLater || position <= end else { return false }
            return taken.insert(value.message).inserted
        }.sorted { ($0.sent, $0.message) < ($1.sent, $1.message) }
    }
}
