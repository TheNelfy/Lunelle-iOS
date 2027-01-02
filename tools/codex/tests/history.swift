import Foundation

@main struct HistoryTests {
    static func wait<T>(_ operation: (@escaping (T) -> Void) -> Void) -> T {
        var result: T?
        operation { value in
            precondition(Thread.isMainThread)
            result = .some(value)
        }
        let limit = Date().addingTimeInterval(20)
        while result == nil && limit > Date() {
            _ = RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.02))
        }
        return result!
    }

    static func draft(_ id: Int32, peer: Int64 = 101, text: String = "🤍", kind: LunelleArchiveKind = .text,
                      allowed: Set<LunelleArchiveFormat> = [], read: (() -> Data?)? = nil) -> LunelleDeletionDraft {
        return LunelleDeletionDraft(peer: peer, message: id, thread: 808, chat: "Луна", author: "Иван",
                                    incoming: true, sent: id, text: text, kind: kind, allowed: allowed, read: read)
    }

    static func main() throws {
        let manager = FileManager.default
        let root = manager.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? manager.removeItem(at: root) }
        let account = root.appendingPathComponent("account-one")
        let other = root.appendingPathComponent("account-two")
        for item in [account, other] { try manager.createDirectory(at: item, withIntermediateDirectories: true) }
        precondition(LunelleHistoryStore.forMediaPath(account.path + "/random/media") == nil)
        let store = LunelleHistoryStore.forMediaPath(account.path + "/postbox/media")!
        let screen = LunelleHistoryStore(accountPath: account.path)
        let isolated = LunelleHistoryStore(accountPath: other.path)
        func rows(_ peer: Int64? = nil) -> [LunelleDeletedMessage] {
            return wait { screen.entries(peer: peer, completion: $0) }!
        }
        func save(_ items: [LunelleDeletionDraft]) {
            store.capture(afterCommit: { $0() }) { items }
        }
        precondition(!store.enabled && rows().isEmpty)
        store.capture(afterCommit: { _ in fatalError("registered while disabled") }) { fatalError("read a message without opt-in") }
        precondition(wait { screen.setEnabled(true, completion: $0) })
        precondition(store.enabled && !isolated.enabled)

        var afterCommit: (() -> Void)?
        store.capture(afterCommit: { afterCommit = $0 }) { [draft(1)] }
        precondition(rows().isEmpty)
        afterCommit?()
        precondition(rows().map(\.message) == [1])
        let png = Data([137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0])
        save([draft(1), draft(1, peer: 202), draft(2, text: "подпись", kind: .photo, allowed: [.png], read: { png }),
              draft(3, text: "частично", kind: .photo, allowed: [.jpg], read: { png }),
              draft(4, kind: .roundVideo, allowed: [.mp4]), draft(-5), draft(5, peer: 0),
              draft(6, text: String(repeating: "а", count: 66_000)), draft(7, text: "")])
        precondition(rows().count == 5 && rows(202).count == 1 && rows(101).count == 4)
        let photo = rows().first { $0.message == 2 }!
        precondition(photo.thread == 808 && photo.text == "подпись" && photo.format == .png)
        let url = screen.media(photo)!
        let actual = try Data(contentsOf: url)
        precondition(actual == png && isolated.media(photo) == nil)
        precondition(rows().filter(\.hasMedia).count == 1)
        precondition(rows().first(where: { $0.message == 3 })?.text == "частично")
        precondition(wait { screen.remove(id: photo.id, peer: 202, completion: $0) })
        precondition(screen.media(photo) != nil)
        var duplicateCommit: (() -> Void)?
        store.capture(afterCommit: { duplicateCommit = $0 }) {
            [draft(2, kind: .photo, allowed: [.png], read: { fatalError("Read a removed photo twice") }),
             draft(6)]
        }
        precondition(wait { screen.remove(id: photo.id, peer: 101, completion: $0) })
        duplicateCommit?()
        precondition(rows(101).first?.message == 6 && !rows(101).contains { $0.message == 2 })
        precondition(screen.media(photo) == nil && !manager.fileExists(atPath: url.path))
        var staleRead = false
        store.capture(afterCommit: { afterCommit = $0 }) {
            [draft(8, kind: .photo, allowed: [.png], read: { staleRead = true; return png }),
             draft(9, peer: 202)]
        }
        precondition(wait { isolated.setEnabled(true, completion: $0) })
        var otherCommit: (() -> Void)?
        isolated.capture(afterCommit: { otherCommit = $0 }) { [draft(8)] }
        precondition(wait { screen.remove(id: nil, peer: 101, completion: $0) })
        afterCommit?()
        otherCommit?()
        precondition(rows(101).isEmpty && !staleRead, "A delayed transaction restored a cleared chat")
        precondition(rows(202).map(\.message) == [9, 1] && store.enabled)
        let otherEntries: [LunelleDeletedMessage]? = wait { isolated.entries(peer: 101, completion: $0) }
        precondition(otherEntries?.map(\.message) == [8])
        save([draft(10)])
        precondition(rows(101).map(\.message) == [10])
        precondition(wait { screen.remove(id: nil, peer: 101, completion: $0) })
        let extra = rows(202).first!
        precondition(wait { screen.remove(id: extra.id, peer: 202, completion: $0) })
        precondition(rows().map(\.peer) == [202] && store.enabled)
        print("Partial purge passed: delayed row, delayed chat with media, unaffected batch peers, other account, subsequent messages")
        store.capture(afterCommit: { afterCommit = $0 }) { [draft(100)] }
        precondition(wait { screen.setEnabled(false, completion: $0) })
        precondition(wait { screen.setEnabled(true, completion: $0) })
        afterCommit?()
        precondition(rows().count == 1)
        save((10..<510).map { draft(Int32($0)) })
        precondition(rows().count == 500 && rows().first?.message == 509 && rows(202).isEmpty)
        let page = [LunelleTimeline.Position(date: 100, id: 100), LunelleTimeline.Position(date: 110, id: 110)]
        let candidates = rows()
        func project(_ earlier: Bool, _ later: Bool, thread: Int64? = nil, peer: Int64 = 101,
                     loaded: [LunelleTimeline.Position]? = nil) -> [Int32] {
            let projection = LunelleTimeline.rows(candidates + candidates, peer: peer, thread: thread, loaded: loaded ?? page,
                                                   hasEarlier: earlier, hasLater: later)
            return projection.map(\.message)
        }
        precondition(project(true, true) == Array(101...109))
        precondition(project(true, true, thread: 808) == Array(101...109))
        precondition(project(true, true, thread: 999).isEmpty)
        precondition(project(false, false, peer: 11).isEmpty)
        precondition(project(false, false, loaded: []).isEmpty)
        precondition(project(true, false).first == 101 && project(true, false).last == 509)
        precondition(project(false, true).first == 10 && project(false, true).last == 109)
        precondition(project(false, false).count == 498)
        print("Inline timeline passed: holes on either side, topic, peer, order, live rows and repeated records")
        save([draft(510)])
        precondition(rows().count == 500 && rows().last?.message == 11)
        store.capture(afterCommit: { afterCommit = $0 }) { [draft(511)] }
        precondition(wait { screen.remove(id: nil, peer: nil, completion: $0) })
        afterCommit?()
        precondition(rows().isEmpty && store.enabled)

        let dir = account.appendingPathComponent("LunelleDeletions-v1")
        try Data("invalid".utf8).write(to: dir.appendingPathComponent("index.json"))
        let corrupt: [LunelleDeletedMessage]? = wait { screen.entries(peer: nil, completion: $0) }
        precondition(corrupt == nil)
        precondition(wait { screen.remove(id: nil, peer: nil, completion: $0) })
        precondition(rows().isEmpty && screen.enabled)

        // Fill the byte quota with sparse fixture files. Only metadata and
        // unlink are exercised for the large files, never a 512 MiB buffer.
        var full: [LunelleDeletedMessage] = []
        var budget = LunelleHistoryStore.maxTotalBytes
        while budget > 0 {
            let id = UUID()
            let size = min(budget, LunelleHistoryStore.maxFileBytes)
            let path = dir.appendingPathComponent(id.uuidString + ".txt")
            precondition(manager.createFile(atPath: path.path, contents: nil))
            let fd = try FileHandle(forWritingTo: path)
            try fd.truncate(atOffset: UInt64(size))
            try fd.close()
            let number = Int32(1000 - full.count)
            full.append(LunelleDeletedMessage(id: id, peer: 101, message: number, thread: nil,
                chat: "Test", author: "Fixture", incoming: true, sent: number, removed: Date(),
                text: "Quota", kind: .file, format: .txt, bytes: size))
            budget -= size
        }
        try JSONEncoder().encode(full).write(to: dir.appendingPathComponent("index.json"), options: .atomic)
        precondition(rows().reduce(0) { $0 + $1.bytes } == LunelleHistoryStore.maxTotalBytes)
        precondition(full.allSatisfy { screen.media($0) != nil })
        let oldest = screen.media(full.last!)!
        save([draft(1001, kind: .file, allowed: [.txt], read: { Data("a".utf8) })])
        let retained = rows()
        precondition(retained.first?.bytes == 1 && retained.dropFirst().map(\.id) == full.dropLast().map(\.id))
        precondition(!manager.fileExists(atPath: oldest.path))
        save([draft(1002, text: "caption", kind: .file, allowed: [.txt], read: {
            Data(count: LunelleHistoryStore.maxFileBytes + 1)
        })])
        let oversized = rows().first!
        precondition(oversized.message == 1002 && oversized.text == "caption" && !oversized.hasMedia)
        precondition(wait { screen.remove(id: nil, peer: nil, completion: $0) })
        precondition(rows().isEmpty && screen.enabled)
        print("Byte quotas passed: sparse full index, oldest file removed, oversize caption retained")

        if CommandLine.arguments.count == 2 {
            let media = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
            var files: [(String, LunelleArchiveKind, LunelleArchiveFormat)] = [
                ("photo.jpg", .photo, .jpg), ("video.mp4", .video, .mp4), ("round.mp4", .roundVideo, .mp4),
                ("voice.ogg", .voice, .ogg), ("audio.m4a", .audio, .m4a), ("photo.png", .photo, .png),
                ("animation.gif", .photo, .gif), ("clip.mov", .video, .mov), ("note.txt", .file, .txt),
                ("document.pdf", .file, .pdf)
            ]
            if manager.fileExists(atPath: media.appendingPathComponent("image.webp").path) {
                files.append(("image.webp", .photo, .webp))
            }
            if manager.fileExists(atPath: media.appendingPathComponent("sound.mp3").path) {
                files.append(("sound.mp3", .audio, .mp3))
            }
            var pending: [LunelleDeletionDraft] = []
            var originals: [Data] = []
            for (index, file) in files.enumerated() {
                let input = media.appendingPathComponent(file.0)
                originals.append(try Data(contentsOf: input))
                let fd = try FileHandle(forReadingFrom: input)
                let item = draft(Int32(index + 1), kind: file.1, allowed: [file.2], read: { try? fd.readToEnd() })
                pending.append(item)
                try manager.removeItem(at: input)
                precondition(!manager.fileExists(atPath: input.path))
            }
            save(pending)
            let restored = rows()
            precondition(restored.count == files.count)
            for row in restored {
                let file = files[Int(row.message - 1)]
                let original = originals[Int(row.message - 1)]
                let data = try Data(contentsOf: store.media(row)!)
                precondition(file.1 == row.kind && file.2 == row.format && data == original)
                try data.write(to: media.appendingPathComponent("copy-" + file.0))
            }
            print("Byte comparisons after unlink:", restored.count, "files")
        }
        precondition(wait { screen.setEnabled(false, completion: $0) })
        precondition(wait { screen.remove(id: nil, peer: nil, completion: $0) })
        precondition(!store.enabled && !manager.fileExists(atPath: dir.path))
        print("History passed: opt-in, transaction order, media validation, account & peer isolation, quotas, delayed commits, corruption recovery, purge")
    }
}
