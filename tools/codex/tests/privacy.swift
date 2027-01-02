// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation

@main enum CheckPrivacy {
    private final class Counter: @unchecked Sendable {
        var changes = 0
    }

    static func main() {
        let suite = "test." + UUID().uuidString
        let defaults = UserDefaults(suiteName: suite)!
        defer { defaults.removePersistentDomain(forName: suite) }
        let flags = LunellePrivacy.Flag.allCases
        precondition(Set(flags.map { $0.key }).count == 4)
        precondition(LunellePrivacy.Flag.networkFallback.key == "app.lunelle.codex.privacy.networkFallback")
        precondition(!LunellePrivacy.isEnabled(.networkFallback, defaults: defaults))
        for flag in flags where flag != .networkFallback {
            precondition(LunellePrivacy.isEnabled(flag, defaults: defaults))
        }
        var called = false
        func number() -> String { called = true; return "test" }
        precondition(LunellePrivacy.settingsPhone(number(), defaults: defaults) == "••••" && !called)
        let count = Counter()
        let observer = NotificationCenter.default.addObserver(forName: LunellePrivacy.changed, object: nil, queue: nil) { _ in
            count.changes += 1
        }
        defer { NotificationCenter.default.removeObserver(observer) }
        for flag in flags {
            for _ in 0..<2 { LunellePrivacy.set(flag, !flag.defaultValue, defaults: defaults) }
        }
        precondition(count.changes == 4)
        precondition(LunellePrivacy.settingsPhone(number(), defaults: defaults) == "test" && called)
        let reopened = UserDefaults(suiteName: suite)!
        for flag in flags {
            precondition(LunellePrivacy.isEnabled(flag, defaults: reopened) != flag.defaultValue)
            LunellePrivacy.set(flag, flag.defaultValue, defaults: reopened)
            precondition(LunellePrivacy.isEnabled(flag, defaults: reopened) == flag.defaultValue)
        }
        precondition(count.changes == 8)
        print("PASS privacy defaults, masked and lazy phone format, persistence, independent switches and notification count")
    }
}
