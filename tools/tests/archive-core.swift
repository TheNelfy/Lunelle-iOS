import Foundation

enum Fixture {
    static let root = FileManager.default.temporaryDirectory.appendingPathComponent("lunelle-archive-test-" + UUID().uuidString)
    static var passed = 0
    static func check(_ condition: @autoclosure () throws -> Bool) rethrows {
        let result = try condition()
        precondition(result)
        passed += 1
    }
    static func rejects(_ operation: () throws -> Void) {
        do { try operation(); preconditionFailure("Expected rejection") } catch { passed += 1 }
    }
}

@main struct ArchiveTests {
    static func main() throws {
        let fm = FileManager.default
        defer { try? fm.removeItem(at: Fixture.root) }
        let a = Fixture.root.appendingPathComponent("account-a"), b = Fixture.root.appendingPathComponent("account-b")
        try fm.createDirectory(at: a, withIntermediateDirectories: true)
        try fm.createDirectory(at: b, withIntermediateDirectories: true)
        let one = LunelleArchiveStore(accountPath: a.path), two = LunelleArchiveStore(accountPath: b.path)
        try Fixture.check(one.entries().isEmpty)
        try one.save(text: "Привет 🙂", kind: .text, bytes: nil, allowed: [])
        try Fixture.check(one.entries().count == 1 && one.entries().first?.text == "Привет 🙂")
        try Fixture.check(two.entries().isEmpty)
        let image = Data([0xff, 0xd8, 0xff, 0xe0, 0, 0])
        let video = Data([0, 0, 0, 16] + Array("ftypmp42".utf8) + [0, 0, 0, 0])
        let ogg = Data("OggS\u{0}fixture".utf8)
        let testCases: [(LunelleArchiveKind, Data, LunelleArchiveFormat)] = [
            (.photo, image, .jpg), (.video, video, .mp4), (.roundVideo, video, .mp4),
            (.voice, ogg, .ogg), (.audio, ogg, .ogg), (.file, Data("%PDF-1.7".utf8), .pdf)
        ]
        for (kind, bytes, format) in testCases {
            try one.save(text: "", kind: kind, bytes: bytes, allowed: [format])
            let entry = try one.entries().first { $0.kind == kind }!
            Fixture.check(entry.format == format && entry.mediaBytes == bytes.count)
            let url = try one.mediaURL(entry)!
            try Fixture.check(Data(contentsOf: url) == bytes)
            Fixture.rejects { _ = try two.mediaURL(entry) }
        }
        Fixture.rejects { try one.save(text: "", kind: .photo, bytes: image, allowed: [.png]) }
        Fixture.rejects { try one.save(text: "", kind: .video, bytes: Data(repeating: 0, count: LunelleArchiveStore.maxMediaBytes + 1), allowed: [.mp4]) }
        Fixture.rejects { try one.save(text: "", kind: .voice, bytes: nil, allowed: [.ogg]) }
        Fixture.rejects { try one.save(text: String(repeating: "a", count: LunelleArchiveStore.maxTextBytes + 1), kind: .text, bytes: nil, allowed: []) }
        let reopened = LunelleArchiveStore(accountPath: a.path)
        try Fixture.check(reopened.entries().count == 7)
        let photo = try reopened.entries().first { $0.kind == .photo }!
        let photoURL = try reopened.mediaURL(photo)!
        try reopened.delete(id: photo.id)
        Fixture.check(!fm.fileExists(atPath: photoURL.path))
        try Fixture.check(one.entries().count == 6)
        Fixture.rejects { _ = try one.mediaURL(photo) }
        try two.save(text: "account b", kind: .text, bytes: nil, allowed: [])
        try reopened.deleteAll()
        try Fixture.check(one.entries().isEmpty)
        try Fixture.check(two.entries().count == 1)
        try two.deleteAll()
        for i in 0..<LunelleArchiveStore.maxEntries { try one.save(text: "x\(i)", kind: .text, bytes: nil, allowed: []) }
        Fixture.rejects { try one.save(text: "overflow", kind: .text, bytes: nil, allowed: []) }
        try one.deleteAll()
        try fm.removeItem(at: a)
        Fixture.rejects { try one.save(text: "logged out", kind: .text, bytes: nil, allowed: []) }
        Fixture.check(!fm.fileExists(atPath: a.path))
        print("PASS \(Fixture.passed) compiled Swift storage assertions; header fixtures only (no claim of media decoding)")
    }
}
