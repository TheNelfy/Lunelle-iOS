// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

/// A local snapshot, never inserted into the Telegram message index.
public struct LunelleDeletedMessage: Codable, Equatable {
    public let id: UUID
    public let peer: Int64
    public let message: Int32
    public let thread: Int64?
    public let chat: String
    public let author: String
    public let incoming: Bool
    public let sent: Int32
    public let removed: Date
    public let text: String
    public let kind: LunelleArchiveKind
    public let format: LunelleArchiveFormat?
    public let bytes: Int
    public var hasMedia: Bool { self.format != nil && self.bytes > 0 }
}

struct LunelleDeletionDraft {
    let peer: Int64
    let message: Int32
    let thread: Int64?
    let chat: String
    let author: String
    let incoming: Bool
    let sent: Int32
    let text: String
    let kind: LunelleArchiveKind
    let allowed: Set<LunelleArchiveFormat>
    let read: (() -> Data?)?
}

/// Serializes index changes and stores media separately. An open cache reader
/// survives Telegram's unlink. Its bytes are read off the sync transaction.
public final class LunelleHistoryStore {
    public static let changed = Notification.Name("Lunelle.Codex.History.v1.changed")
    public static let maxEntries = 500
    static let maxFileBytes = 64 * 1024 * 1024
    static let maxTotalBytes = 512 * 1024 * 1024
    private static let queue = DispatchQueue(label: "app.lunelle.codex.deletions", qos: .utility)
    private let root: URL
    private let files = FileManager.default
    private var index: URL { self.root.appendingPathComponent("index.json") }
    private var flag: URL { self.root.appendingPathComponent("enabled") }
    private var batch: UUID? {
        guard let value = try? String(contentsOf: self.flag, encoding: .utf8) else { return nil }
        return UUID(uuidString: value)
    }
    public var enabled: Bool { self.batch != nil }

    public init(accountPath: String) {
        self.root = URL(fileURLWithPath: accountPath, isDirectory: true)
            .appendingPathComponent("LunelleDeletions-v1", isDirectory: true)
    }

    static func forMediaPath(_ path: String) -> LunelleHistoryStore? {
        let url = URL(fileURLWithPath: path, isDirectory: true)
        let database = url.deletingLastPathComponent()
        guard url.lastPathComponent == "media", database.lastPathComponent == "postbox" else { return nil }
        return LunelleHistoryStore(accountPath: database.deletingLastPathComponent().path)
    }

    private func secureRoot() throws {
        let parent = self.root.deletingLastPathComponent()
        guard self.files.fileExists(atPath: parent.path) else { throw CocoaError(.fileNoSuchFile) }
        if !self.files.fileExists(atPath: self.root.path) {
            try self.files.createDirectory(at: self.root, withIntermediateDirectories: false,
                                           attributes: [.posixPermissions: 0o700])
        }
        let attributes = try self.files.attributesOfItem(atPath: self.root.path)
        guard attributes[.type] as? FileAttributeType == .typeDirectory else { throw CocoaError(.fileWriteInvalidFileName) }
        #if os(iOS)
        var values = URLResourceValues()
        values.isExcludedFromBackup = true
        var path = self.root
        try path.setResourceValues(values)
        try self.files.setAttributes([.protectionKey: FileProtectionType.complete], ofItemAtPath: self.root.path)
        #endif
    }

    private func write(_ data: Data, to url: URL) throws {
        #if os(iOS)
        try data.write(to: url, options: [.atomic, .completeFileProtection])
        #else
        try data.write(to: url, options: .atomic)
        #endif
    }

    public func owns(_ notification: Notification) -> Bool {
        return notification.name == Self.changed && notification.object as? String == self.root.path
    }

    private func notify() {
        DispatchQueue.main.async {
            NotificationCenter.default.post(name: Self.changed, object: self.root.path)
        }
    }

    /// A new token invalidates work queued before clearing or disabling.
    private func updateFlag(_ enabled: Bool) throws {
        if enabled {
            try self.secureRoot()
            try self.write(Data(UUID().uuidString.utf8), to: self.flag)
        } else if self.files.fileExists(atPath: self.flag.path) {
            try self.files.removeItem(at: self.flag)
        }
    }

    public func setEnabled(_ enabled: Bool, completion: @escaping (Bool) -> Void) {
        Self.queue.async {
            do {
                try self.updateFlag(enabled)
                self.notify()
                DispatchQueue.main.async { completion(true) }
            } catch {
                DispatchQueue.main.async { completion(false) }
            }
        }
    }

    private func readIndex() throws -> [LunelleDeletedMessage] {
        do {
            let data = try Data(contentsOf: self.index)
            let items = try JSONDecoder().decode([LunelleDeletedMessage].self, from: data)
            guard items.count <= Self.maxEntries,
                  items.allSatisfy({ (0...Self.maxFileBytes).contains($0.bytes) && $0.message > 0 && ($0.format == nil) == ($0.bytes == 0) }) else {
                throw CocoaError(.fileReadCorruptFile)
            }
            return items
        } catch let error as CocoaError where error.code == .fileReadNoSuchFile {
            return []
        }
    }

    private func path(_ id: UUID, _ format: LunelleArchiveFormat) -> URL {
        self.root.appendingPathComponent(id.uuidString).appendingPathExtension(format.rawValue)
    }

    public func media(_ item: LunelleDeletedMessage) -> URL? {
        guard let format = item.format, item.bytes > 0 else { return nil }
        let url = self.path(item.id, format)
        guard let info = try? self.files.attributesOfItem(atPath: url.path),
              info[.type] as? FileAttributeType == .typeRegular, (info[.size] as? NSNumber)?.intValue == item.bytes else { return nil }
        return url
    }

    private func commit(_ items: [LunelleDeletedMessage]) throws {
        try self.write(JSONEncoder().encode(items), to: self.index)
        // Collect only our own UUID-named attachments, including a file left
        // by an interrupted write. Never follow a path read from JSON.
        let keep = Set(items.map { $0.id })
        for file in try self.files.contentsOfDirectory(at: self.root, includingPropertiesForKeys: nil) {
            guard LunelleArchiveFormat(rawValue: file.pathExtension) != nil,
                  let id = UUID(uuidString: file.deletingPathExtension().lastPathComponent), !keep.contains(id) else { continue }
            try self.files.removeItem(at: file)
        }
        self.notify()
    }

    private struct Key: Hashable { let peer: Int64; let message: Int32 }

    /// A chat or row can be cleared while a Postbox transaction is waiting
    /// to commit. Exclude it only from captures already in flight for this
    /// account. All access to pending is serialized with the index writes.
    private struct Pending {
        let generation: UUID
        var peers = Set<Int64>()
        var messages = Set<Key>()
    }
    private static var pending: [UUID: Pending] = [:]

    private final class Capture {
        let id = UUID()

        init(generation: UUID) {
            let id = self.id
            queue.async { pending[id] = Pending(generation: generation) }
        }

        deinit {
            // Also release exclusions if the transaction never commits.
            let id = self.id
            queue.async { pending.removeValue(forKey: id) }
        }
    }

    /// Accept already resolved descriptions and read handles only. Never keep a
    /// message, Postbox transaction, or download request outside the sync call.
    func capture(afterCommit: (@escaping () -> Void) -> Void, _ makeDrafts: () -> [LunelleDeletionDraft]) {
        guard let generation = self.batch else { return }
        let capture = Capture(generation: generation)
        let drafts = makeDrafts()
        guard !drafts.isEmpty else { return }
        let now = Date()
        afterCommit {
            self.enqueue(drafts: drafts, capture: capture, date: now)
        }
    }

    private func enqueue(drafts: [LunelleDeletionDraft], capture: Capture, date now: Date) {
        Self.queue.async {
            guard let exclusions = Self.pending.removeValue(forKey: capture.id),
                  self.batch == exclusions.generation else { return }
            do {
                let current = try self.readIndex()
                var keys = exclusions.messages.union(current.map { Key(peer: $0.peer, message: $0.message) })
                var added: [LunelleDeletedMessage] = []
                var remaining = Self.maxTotalBytes
                for draft in drafts.prefix(Self.maxEntries) {
                    guard !exclusions.peers.contains(draft.peer),
                          draft.peer != 0, draft.message > 0, draft.text.utf8.count <= 128 * 1024,
                          (!draft.text.isEmpty || draft.kind != .text),
                          keys.insert(Key(peer: draft.peer, message: draft.message)).inserted else { continue }
                    let id = UUID()
                    var format: LunelleArchiveFormat?
                    var size = 0
                    if draft.kind != .text, remaining > 0, let bytes = draft.read?(),
                       !bytes.isEmpty, bytes.count <= min(Self.maxFileBytes, remaining),
                       let detected = LunelleArchiveFormat.detect(bytes, allowed: draft.allowed) {
                        do {
                            try self.write(bytes, to: self.path(id, detected))
                            size = bytes.count
                            remaining -= size
                            format = detected
                        } catch {
                            // A caption can still be kept when storage is full.
                        }
                    }
                    added.append(LunelleDeletedMessage(id: id, peer: draft.peer, message: draft.message, thread: draft.thread,
                        chat: String(draft.chat.prefix(128)), author: String(draft.author.prefix(128)), incoming: draft.incoming,
                        sent: draft.sent, removed: now, text: draft.text, kind: draft.kind, format: format, bytes: size))
                }
                guard !added.isEmpty else { return }
                var result = added.sorted { ($0.sent, $0.message) > ($1.sent, $1.message) }
                for item in current {
                    guard result.count < Self.maxEntries, item.bytes <= remaining else { break }
                    result.append(item)
                    remaining -= item.bytes
                }
                try self.commit(result)
            } catch {
                // The native delete always proceeds even if the device locks or
                // storage becomes unavailable. Do not log message contents.
            }
        }
    }

    public func entries(peer: Int64?, completion: @escaping ([LunelleDeletedMessage]?) -> Void) {
        Self.queue.async {
            let values = try? self.readIndex().filter { peer == nil || $0.peer == peer }
            DispatchQueue.main.async { completion(values) }
        }
    }

    public func remove(id: UUID?, peer: Int64?, completion: @escaping (Bool) -> Void) {
        Self.queue.async {
            do {
                if id == nil && peer == nil {
                    let enabled = self.enabled
                    if self.files.fileExists(atPath: self.root.path) { try self.files.removeItem(at: self.root) }
                    if enabled { try self.updateFlag(true) }
                    self.notify()
                } else {
                    guard self.files.fileExists(atPath: self.root.path) else {
                        DispatchQueue.main.async { completion(true) }
                        return
                    }
                    let entries = try self.readIndex()
                    let result = entries.filter { entry in
                        (id != nil && entry.id != id) || (peer != nil && entry.peer != peer)
                    }
                    try self.commit(result)
                    if let generation = self.batch {
                        let removed = entries.first { $0.id == id && (peer == nil || $0.peer == peer) }
                        for token in Self.pending.keys where Self.pending[token]?.generation == generation {
                            if id == nil, let peer {
                                Self.pending[token]?.peers.insert(peer)
                            } else if let item = removed {
                                Self.pending[token]?.messages.insert(Key(peer: item.peer, message: item.message))
                            }
                        }
                    }
                }
                DispatchQueue.main.async { completion(true) }
            } catch {
                DispatchQueue.main.async { completion(false) }
            }
        }
    }
}
