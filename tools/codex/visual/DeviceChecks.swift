// SPDX-License-Identifier: GPL-2.0-or-later
// Simulator target only. Never access or create a Telegram session.
import Foundation
import LocalAuthentication
import Security
import UIKit

@MainActor enum DeviceChecks {
    private static func report(_ text: String) {
        let url = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("system-check")
        try! Data((text + "\n").utf8).write(to: url, options: .atomic)
    }

    static func privacy(_ controller: LunelleAccountsViewController, done: @escaping () -> Void) {
        controller.loadViewIfNeeded()
        let table: UITableView = controller.tableView
        precondition(table.numberOfSections == 1 && table.numberOfRows(inSection: 0) == 1)
        controller.finish(rows: [LunelleBackupRow(key: 101, userId: 101, title: "Fixture",
            savedAt: Date(), active: false)], message: nil)
        precondition(table.numberOfSections == 2 && table.numberOfRows(inSection: 1) == 1)
        NotificationCenter.default.post(name: UIApplication.didEnterBackgroundNotification, object: UIApplication.shared)
        precondition(table.numberOfSections == 1 && table.numberOfRows(inSection: 0) == 1)
        let protections = [kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly, kSecAttrAccessibleWhenUnlocked]
        for protection in protections {
            precondition(SecAccessControlCreateWithFlags(nil, protection, .userPresence, nil) != nil)
        }
        let result = "PASS background notification re-locked the list and both user-presence policies were created."
        // Never automate acceptance. A blank simulator with no passcode must
        // reject before the vault closure. Report other setups separately.
        guard !LAContext().canEvaluatePolicy(.deviceOwnerAuthentication, error: nil) else {
            report(result + " Interactive owner authentication available, not exercised.")
            done()
            return
        }
        LunelleAccountKeychain.access(reason: "Test unavailable device authentication", perform: { _ -> Bool in
            preconditionFailure("Entered backup service without device authentication")
        }, completion: { reply in
            guard case .failure(.rejected) = reply else { preconditionFailure("Expected local rejection") }
            precondition(table.numberOfSections == 1)
            report(result + " PASS unavailable authentication rejected before vault access.")
            done()
        })
    }

    static func changeIcon(_ app: UIApplication, panel: LunelleAppearancePanel, done: @escaping () -> Void) {
        let names = LunelleAppearance.icons.map { $0.id }
        let args = ProcessInfo.processInfo.arguments
        let target = names.indices.first { args.contains("target-" + String($0)) }!
        let previous = target == 0 ? 3 : target - 1
        var finished = false
        func finish(_ line: String) {
            guard !finished else { return }
            finished = true
            report(line)
            done()
        }
        let step = "\(previous) -> \(target)"
        guard app.supportsAlternateIcons else { return finish("FAIL \(step) unsupported on this simulator") }
        if args.contains("read-only") {
            // Read the system value in a new app process. This path cannot
            // call the setter, including for the final return to the primary.
            guard app.alternateIconName == names[target] else {
                return finish("FAIL \(step) not persisted by iOS")
            }
            return finish("PASS \(step) confirmed on relaunch: " + (names[target] ?? "primary"))
        }
        guard app.alternateIconName == names[previous] else { return finish("FAIL \(step) initial icon after relaunch") }
        var requested = false
        // The same whitelist and system callback used by the native AppDelegate.
        LunelleIconSystem.set("Unregistered", application: app) { allowed in
            precondition(!allowed && app.alternateIconName == names[previous])
            requested = true
            LunelleIconSystem.set(names[target], application: app) { success in
                guard success else { return finish("FAIL \(step) system refused request") }
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.8) {
                    panel.tableView.reloadData()
                    finish((app.alternateIconName == names[target] ? "PASS " : "FAIL ") + step + " system selection")
                }
            }
        }
        // SpringBoard can keep the completion pending until the user dismisses
        // its system confirmation. A request alone is never a passing result.
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) {
            finish(requested ? "REQUEST \(step) callback pending, check on relaunch" : "FAIL \(step) did not submit")
        }
    }
}
