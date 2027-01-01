// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import TelegramCore

/// Persist only Telegram's own recovery payload for a confirmed, local production
/// account. Never serialize a whole AccountRecord or access the network keychain.
struct LunelleAccountBackup: Codable {
    let schema: UInt8
    let owner: String
    let savedAt: Date
    let title: String
    let data: AccountBackupData
    /// nil is the initial device-bound schema. Migration must be explicitly chosen.
    let allowsMigration: Bool?
    var migratable: Bool { self.allowsMigration == true }

    static func key(_ peer: Int64, migration: Bool) -> String {
        return (migration ? "m-" : "") + String(peer)
    }

    var accountKey: String { Self.key(data.peerId, migration: self.migratable) }

    func matches(accountKey: String, owner: String) -> Bool {
        self.valid(owner: owner, peer: self.data.peerId) && self.accountKey == accountKey
    }

    typealias Record = AccountRecord<TelegramAccountManagerTypes.Attribute>

    static func production(_ record: Record) -> Bool {
        guard record.temporarySessionId == nil else { return false }
        for attribute in record.attributes {
            switch attribute {
            case .loggedOut, .supportUserInfo: return false
            case let .environment(value):
                if value.environment == .test { return false }
            default: break
            }
        }
        return true
    }

    static func payload(_ record: Record) -> AccountBackupData? {
        guard production(record) else { return nil }
        let snapshots: [AccountBackupData] = record.attributes.compactMap { item in
            if case let .backupData(value) = item { return value.data }
            return nil
        }
        guard snapshots.count == 1 else { return nil }
        return snapshots.first
    }

    static func make(_ record: Record, peer: Int64, title: String, owner: String, now: Date = Date(), migration: Bool = false) -> Self? {
        guard let value = payload(record), value.peerId == peer else { return nil }
        let item = Self(schema: 1, owner: owner, savedAt: now, title: String(title.prefix(80)), data: value, allowsMigration: migration)
        return item.valid(owner: owner, peer: peer) ? item : nil
    }

    // Telegram reserves three namespace bits above the low 32 bits. Display
    // the user ID rather than the packed PeerId, even for large accounts.
    var userId: Int64 { EnginePeer.Id(data.peerId).id._internalGetInt64Value() }

    func valid(owner: String, peer: Int64) -> Bool {
        guard schema == 1, !owner.isEmpty, self.owner == owner, savedAt.timeIntervalSince1970.isFinite,
              title.count <= 80, data.peerId == peer, peer > 0, peer < (1 << 43),
              ((peer >> 32) & 7) == 0, EnginePeer.Id(peer).namespace == Namespaces.Peer.CloudUser,
              data.masterDatacenterId > 0, data.masterDatacenterKey.count == 256,
              data.masterDatacenterKeyId != 0 else { return false }
        return data.additionalDatacenterKeys.allSatisfy { dc, value in
            dc > 0 && dc == value.id && value.key.count == 256 && value.keyId != 0
        }
    }

    /// Called inside AccountManager's serial transaction. Re-read existing IDs
    /// there to handle double taps, another window or a sign-in during Face ID.
    static func missing(_ items: [Self], records: [Record], active: Set<Int64>, owner: String) -> [(Self, Int32)] {
        var present = active
        var order: Int32 = 0
        for record in records {
            if let peer = payload(record)?.peerId { present.insert(peer) }
            for case let .sortOrder(value) in record.attributes {
                order = max(order, value.order)
            }
        }
        var result: [(Self, Int32)] = []
        for item in items.sorted(by: { $0.savedAt > $1.savedAt }) {
            guard item.valid(owner: owner, peer: item.data.peerId), present.insert(item.data.peerId).inserted else { continue }
            guard order < Int32.max else { break }
            order += 1
            result.append((item, order))
        }
        return result
    }
}
