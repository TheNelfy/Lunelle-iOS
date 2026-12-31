// SPDX-License-Identifier: GPL-2.0-or-later
// Minimal test-only types; no Telegram account, Telegram SDK, or network in this executable.
public struct StubId: Equatable {
    public let raw: Int
    public init(_ raw: Int) { self.raw = raw }
    public var isReplies: Bool { return raw == -1 }
    public var isVerificationCodes: Bool { return raw == -2 }
}
public struct TelegramUser {
    public let id: StubId
    public let excluded: Bool
    public init(_ raw: Int, excluded: Bool = false) { self.id = StubId(raw); self.excluded = excluded }
}
public enum EnginePeer {
    public typealias Id = StubId
    case user(TelegramUser), secretChat, channel, group
}
public struct FixtureFlags: OptionSet {
    public let rawValue: Int
    public init(rawValue: Int) { self.rawValue = rawValue }
    public static let canAddContact = Self(rawValue: 1)
    public static let canBlock = Self(rawValue: 2)
    public static let canReport = Self(rawValue: 4)
}
public struct PeerStatusSettings {
    public let flags: FixtureFlags
    public let registrationDate: String?
    public init(_ flags: FixtureFlags, _ date: String?) { self.flags = flags; self.registrationDate = date }
}
public struct CachedUserData {
    public let peerStatusSettings: PeerStatusSettings?
    public let botInfo: Bool?
    public let botManagerId: StubId?
    public init(_ status: PeerStatusSettings?, botInfo: Bool? = nil, botManagerId: StubId? = nil) {
        self.peerStatusSettings = status; self.botInfo = botInfo; self.botManagerId = botManagerId
    }
}
