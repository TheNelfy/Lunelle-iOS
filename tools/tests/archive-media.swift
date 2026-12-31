import Foundation

@main struct RealMediaChecks {
    static func main() throws {
        let dir = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let fm = FileManager.default
        let account = dir.appendingPathComponent("fixture-account", isDirectory: true)
        try fm.createDirectory(at: account, withIntermediateDirectories: false)
        let store = LunelleArchiveStore(accountPath: account.path)
        let cases: [(String, LunelleArchiveKind, LunelleArchiveFormat)] = [
            ("photo.jpg", .photo, .jpg), ("video.mp4", .video, .mp4),
            ("round.mp4", .roundVideo, .mp4), ("voice.ogg", .voice, .ogg),
            ("audio.m4a", .audio, .m4a)
        ]
        for (name, kind, format) in cases {
            let source = try Data(contentsOf: dir.appendingPathComponent(name))
            try store.save(text: "Synthetic caption 🙂", kind: kind, bytes: source, allowed: [format])
            let reopened = LunelleArchiveStore(accountPath: account.path)
            let entry = try reopened.entries().first { $0.kind == kind }!
            let file = try reopened.mediaURL(entry)!
            let saved = try Data(contentsOf: file)
            precondition(saved == source)
            // The shell decodes the actual persisted file, not a separately generated output.
            print(file.path)
        }
    }
}
