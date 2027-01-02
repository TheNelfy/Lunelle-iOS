// SPDX-License-Identifier: GPL-2.0-or-later
import Foundation
import XCTest

/// Mounted full client. A fresh simulator has no accounts or backup data.
/// Never supply a number, request a code, or ask Keychain to read a session.
final class CodexSignIn: XCTestCase {
    @MainActor
    private func capture(_ name: String, in app: XCUIApplication) {
        RunLoop.current.run(until: Date().addingTimeInterval(0.7))
        let png = app.screenshot().pngRepresentation
        let files = FileManager.default
        var directories = files.urls(for: .documentDirectory, in: .userDomainMask)
        if let path = ProcessInfo.processInfo.environment["TEST_UNDECLARED_OUTPUTS_DIR"], path.hasPrefix("/") {
            directories.append(URL(fileURLWithPath: path, isDirectory: true))
        }
        for dir in directories {
            try? png.write(to: dir.appendingPathComponent("codex-\(name).png"), options: .atomic)
        }
        print("CODEX_UI_CAPTURE_" + name)
    }

    @MainActor
    func testFreshPhoneFormAndLockedRecovery() {
        continueAfterFailure = false
        let app = XCUIApplication(bundleIdentifier: "app.lunelle.codex")
        app.launchArguments = ["-AppleLanguages", "(en)", "-AppleLocale", "en_US"]
        app.launch()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 45))
        let start = app.buttons["Auth.Welcome.StartButton"]
        XCTAssertTrue(start.waitForExistence(timeout: 60))
        self.capture("welcome", in: app)
        start.tap()
        let number = app.textFields["Auth.PhoneEntry.PhoneNumberField"]
        XCTAssertTrue(number.waitForExistence(timeout: 30))
        XCTAssertTrue(app.textFields["Auth.PhoneEntry.CountryCodeField"].exists)
        self.capture("phone", in: app)
        let contacts = app.switches["lunelle.login.contacts"]
        XCTAssertTrue(contacts.waitForExistence(timeout: 10))
        XCTAssertTrue(contacts.isHittable)
        XCTAssertEqual(contacts.value as? String, "0")
        contacts.tap()
        XCTAssertEqual(contacts.value as? String, "1")
        contacts.tap()
        XCTAssertEqual(contacts.value as? String, "0")
        print("CODEX_CONTACTS_CHOICE_OK")
        let recovery = app.buttons["lunelle.login.recovery"]
        XCTAssertTrue(recovery.waitForExistence(timeout: 10))
        XCTAssertTrue(recovery.isHittable)
        recovery.tap()
        XCTAssertTrue(app.tables["lunelle.accounts"].waitForExistence(timeout: 15))
        XCTAssertTrue(app.cells["lunelle.accounts.lock.open"].exists)
        XCTAssertFalse(app.cells["lunelle.accounts.key.fill"].exists)
        self.capture("recovery", in: app)
        app.terminate()
        app.launch()
        XCTAssertTrue(number.waitForExistence(timeout: 45))
        XCTAssertTrue(recovery.waitForExistence(timeout: 10))
        XCTAssertTrue(contacts.waitForExistence(timeout: 10))
        XCTAssertEqual(contacts.value as? String, "0")
        XCUIDevice.shared.press(.home)
        RunLoop.current.run(until: Date().addingTimeInterval(1.5))
        XCTAssertTrue(app.state == .runningBackground || app.state == .runningBackgroundSuspended)
        app.activate()
        XCTAssertTrue(app.wait(for: .runningForeground, timeout: 20))
        XCTAssertTrue(contacts.waitForExistence(timeout: 10))
        XCTAssertTrue(contacts.isHittable && number.isHittable && recovery.isHittable)
        print("CODEX_FOREGROUND_OK")
        self.capture("reopened", in: app)
        app.terminate()
    }
}
