// Standalone executable; no accounts, no network, no personal data.
import Foundation

@main struct StreamerTests {
    static func main() {
        let expected = [false, false, false, false, true, true, false, true]
        var i = 0
        for enabled in [false, true] {
            for active in [false, true] {
                for captured in [false, true] {
                    precondition(LunelleStreamerPreferences.shouldCover(enabled: enabled, sceneActive: active, captured: captured) == expected[i])
                    i += 1
                }
            }
        }
        let defaults = UserDefaults.standard
        let key = "lunelle.privacy.streamer.v1"
        let before = defaults.object(forKey: key)
        defer {
            if let before { defaults.set(before, forKey: key) }
            else { defaults.removeObject(forKey: key) }
        }
        defaults.removeObject(forKey: key)
        precondition(!LunelleStreamerPreferences.enabled)
        final class Counter: @unchecked Sendable { var value = 0 }
        let counter = Counter()
        let center = NotificationCenter.default
        let token = center.addObserver(forName: LunelleStreamerPreferences.changed, object: nil, queue: nil) { _ in counter.value += 1 }
        defer { center.removeObserver(token) }
        for b in [false, true, true, false, false] {
            LunelleStreamerPreferences.setEnabled(b)
            precondition(LunelleStreamerPreferences.enabled == b)
        }
        precondition(counter.value == 2)
        print("PASS: all 8 capture states, OFF by default, toggle persistence, deduplicated notification")
    }
}
