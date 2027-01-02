// Test target only. No Telegram network, credential, account or authorization.
import UIKit
import Foundation
import OpusBinding

@main final class CaptureDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let configuration = UISceneConfiguration(name: nil, sessionRole: session.role)
        configuration.delegateClass = CaptureScene.self
        return configuration
    }
}

private final class ComposerMount: UIViewController {
    let toolbar = LunelleFormattingToolbar(frame: .zero)
    private let editor = UITextView()
    override func viewDidLoad() {
        super.viewDidLoad()
        self.title = "Lunelle Codex"
        self.view.backgroundColor = .systemGroupedBackground
        self.editor.text = "Здесь можно выделить текст\nи выбрать оформление."
        self.editor.font = .preferredFont(forTextStyle: .body)
        self.editor.selectedRange = NSRange(location: 12, length: 14)
        self.editor.layer.cornerRadius = 18
        self.editor.textContainerInset = .init(top: 10, left: 9, bottom: 10, right: 9)
        self.toolbar.update(tint: .label, surface: .secondarySystemGroupedBackground, showsDate: true,
                            title: { $0.rawValue }, enabled: { _ in true })
        for view in [self.toolbar, self.editor] as [UIView] {
            view.translatesAutoresizingMaskIntoConstraints = false
            self.view.addSubview(view)
        }
        NSLayoutConstraint.activate([
            self.editor.leadingAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.leadingAnchor, constant: 16),
            self.editor.trailingAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.trailingAnchor, constant: -16),
            self.editor.bottomAnchor.constraint(equalTo: self.toolbar.topAnchor, constant: -8),
            self.editor.heightAnchor.constraint(equalToConstant: 98),
            self.toolbar.leadingAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.leadingAnchor, constant: 6),
            self.toolbar.trailingAnchor.constraint(equalTo: self.view.safeAreaLayoutGuide.trailingAnchor, constant: -6),
            self.toolbar.bottomAnchor.constraint(equalTo: self.view.keyboardLayoutGuide.topAnchor, constant: -6),
            self.toolbar.heightAnchor.constraint(equalToConstant: LunelleFormattingToolbar.height)
        ])
    }
    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        self.editor.becomeFirstResponder()
    }
    func verify() {
        let scroll = self.toolbar.subviews.compactMap { $0 as? UIScrollView }.first!
        let buttons = scroll.subviews.compactMap { $0 as? UIButton }.filter { !$0.isHidden }.sorted { $0.frame.minX < $1.frame.minX }
        precondition(buttons.count == 12)
        precondition(buttons.allSatisfy { $0.bounds.width >= 44 && $0.bounds.height >= 44 && $0.accessibilityLabel != nil })
        var commands: [String] = []
        self.toolbar.onCommand = { commands.append($0.rawValue) }
        buttons.forEach { $0.sendActions(for: .touchUpInside) }
        precondition(Set(commands).count == 12)
        precondition((buttons.last?.frame.maxX ?? 0) <= scroll.contentSize.width)
        precondition(self.editor.frame.maxY < self.toolbar.frame.minY)
        if ProcessInfo.processInfo.arguments.contains("tail") {
            scroll.setContentOffset(CGPoint(x: scroll.contentSize.width - scroll.bounds.width, y: 0), animated: false)
        }
    }
}

/// Mount the exact inline cards (different width, timestamp and truncation
/// rules from the archive) independently of any Telegram message or network.
private final class InlineMount: UIViewController {
    private let cards = UIStackView()
    private var activations = 0
    private var checks: [String] = []

    // The fixture contains no real account data. Record only geometry,
    // sample counts and the source line of a failed check. Keep the view
    // alive so CI also has its screenshot on assertion failure.
    private func record(_ line: String) {
        self.checks.append(line)
        let file = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("inline-checks")
        try! Data((self.checks.joined(separator: "\n") + "\n").utf8).write(to: file, options: .atomic)
    }

    private func verifyValue(_ value: Bool, line: Int = #line) {
        if !value { self.record("FAIL line \(line)") }
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        self.record("Starting inline media")
        self.title = "История удалений"
        self.view.backgroundColor = .systemGroupedBackground
        self.cards.axis = .vertical
        self.cards.translatesAutoresizingMaskIntoConstraints = false
        self.view.addSubview(self.cards)
        let safe = self.view.safeAreaLayoutGuide
        NSLayoutConstraint.activate([
            self.cards.topAnchor.constraint(equalTo: safe.topAnchor, constant: 10),
            self.cards.leadingAnchor.constraint(equalTo: safe.leadingAnchor, constant: 12),
            self.cards.trailingAnchor.constraint(equalTo: safe.trailingAnchor, constant: -12)
        ])
        let voice = Bundle.main.url(forResource: "voice", withExtension: "ogg")!
        let round = Bundle.main.url(forResource: "round", withExtension: "mp4")!
        let rows: [(Bool, LunelleArchiveKind, LunelleArchiveFormat?, String, URL?)] = [
            (true, .text, nil, "Встречаемся в субботу?", nil),
            (false, .text, nil, "Да, в 11 утра.", nil),
            (true, .voice, .ogg, "", voice),
            (false, .roundVideo, .mp4, "", round),
            (true, .video, nil, "Запись со встречи", nil)
        ]
        for (index, row) in rows.enumerated() {
            let size = row.4.flatMap { try? Data(contentsOf: $0).count } ?? 0
            let record = LunelleDeletedMessage(id: UUID(), peer: 101, message: Int32(index + 1), thread: nil,
                chat: "Команда", author: row.0 ? "Анна" : "Дима", incoming: row.0,
                sent: 1_798_700_400 + Int32(index * 60), removed: Date(), text: row.3,
                kind: row.1, format: row.2, bytes: size)
            let card = LunelleHistoryBubbleView(frame: .zero)
            self.cards.addArrangedSubview(card)
            card.configure(record, url: row.4, russian: true, showChat: false, inline: true, font: .systemFont(ofSize: 17))
            card.onOpen = { [weak self] in self?.activations += 1 }
            if let url = row.4 {
                let cell = LunelleHistoryBubble(style: .default, reuseIdentifier: "voiceover")
                var opened: UUID?
                cell.configure(record, url: url, russian: true, showChat: false) { opened = $0 }
                let target = cell.contentView.subviews.compactMap { $0 as? LunelleHistoryBubbleView }.first!
                self.verifyValue(target.accessibilityActivate() && opened == record.id)
                cell.prepareForReuse()
                opened = nil
                _ = target.accessibilityActivate()
                self.verifyValue(opened == nil)
            }
        }
        self.record("VoiceOver and reuse exercised")
        self.checkOpus(voice)
    }

    private func checkOpus(_ url: URL) {
        guard let reader = OggOpusReader(path: url.path) else {
            self.record("FAIL Opus open")
            return
        }
        var left = [Float](repeating: 0, count: 5760)
        var right = left
        var frames: Int32 = 0
        for _ in 0..<100 {
            let count = reader.lunelleRead(left: &left, right: &right, frames: 5760)
            guard (0...5760).contains(count) else {
                self.record("FAIL Opus read \(count)")
                return
            }
            if count == 0 { break }
            self.verifyValue(left.prefix(Int(count)).allSatisfy { $0.isFinite })
            self.verifyValue(right.prefix(Int(count)).allSatisfy { $0.isFinite })
            frames += count
        }
        self.record("Opus frames \(frames)")
        self.verifyValue(frames == 4800)
    }

    func verify() {
        self.view.layoutIfNeeded()
        let cards = self.cards.arrangedSubviews
        self.verifyValue(cards.count == 5)
        let scale = self.traitCollection.displayScale
        var last: CGFloat = 0
        for (index, card) in cards.enumerated() {
            self.record("Card \(index) y \(card.frame.minY) previous bottom \(last) height \(card.frame.height)")
            // Compare rendered edges, not two separate floating point
            // representations of the same pixel at 3x scale.
            self.verifyValue((card.frame.minY * scale).rounded() >= (last * scale).rounded() && card.frame.height >= 44)
            last = card.frame.maxY
            let bubble = card.subviews[0]
            for style in [UIUserInterfaceStyle.light, .dark] {
                let traits = UITraitCollection(userInterfaceStyle: style)
                self.verifyValue(bubble.backgroundColor?.resolvedColor(with: traits).cgColor.alpha == 1)
            }
            self.verifyValue(bubble.frame.width <= card.frame.width * 0.9 + 1)
            self.verifyValue(index.isMultiple(of: 2) ? abs(bubble.frame.minX) < 1 : abs(bubble.frame.maxX - card.bounds.width) < 1)
            self.verifyValue(card.accessibilityLabel?.contains("Удалено") == true && card.accessibilityActivate())
        }
        self.verifyValue(self.activations == cards.count)
        self.verifyValue(cards.last?.accessibilityLabel?.contains("нет локального файла") == true)
        self.record("Finished inline checks")
    }
}

@objc(CaptureScene) final class CaptureScene: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private let cover = LunellePrivacyCover()
    private let args = ProcessInfo.processInfo.arguments

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        let window = UIWindow(windowScene: scene)
        self.window = window
        window.overrideUserInterfaceStyle = self.args.contains("dark") ? .dark : .light
        window.tintColor = window.overrideUserInterfaceStyle == .dark
            ? UIColor(red: 0.69, green: 0.62, blue: 1.0, alpha: 1)
            : UIColor(red: 0.37, green: 0.26, blue: 0.84, alpha: 1)
        let vc = UIViewController()
        vc.view.backgroundColor = .systemGroupedBackground
        window.rootViewController = vc
        window.makeKeyAndVisible()
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.45) { [weak self] in self?.show() }
    }

    private func finish(_ check: @escaping () -> Void = {}) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.8) {
            check()
            let path = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0].appendingPathComponent("ready")
            try! Data("pass".utf8).write(to: path, options: .atomic)
        }
    }

    private func show() {
        guard let window else { return }
        let app = UIApplication.shared
        if self.args.contains("shield") {
            guard let scene = window.windowScene, let delegate = app.delegate as? CaptureDelegate else {
                preconditionFailure("Missing simulator scene")
            }
            let other = UIApplication.ExtensionPointIdentifier(rawValue: "app.lunelle.test")
            for value in [false, true] {
                LunellePrivacy.set(.systemKeyboard, value)
                precondition(delegate.application(app, shouldAllowExtensionPointIdentifier: .keyboard) == !value)
                precondition(delegate.application(app, shouldAllowExtensionPointIdentifier: other))
            }
            window.rootViewController?.view.backgroundColor = .systemPink
            LunellePrivacy.set(.shield, false)
            self.cover.show(in: scene)
            precondition(self.cover.window == nil)
            LunellePrivacy.set(.shield, true)
            self.cover.show(in: scene)
            guard let first = self.cover.window else { preconditionFailure("No shield") }
            self.cover.show(in: scene)
            precondition(self.cover.window === first && window.isKeyWindow)
            self.cover.hide()
            precondition(first.isHidden && self.cover.window == nil && window.isKeyWindow)
            self.cover.show(in: scene)
            self.finish {
                guard let shown = self.cover.window else { preconditionFailure("Shield disappeared") }
                precondition(window.isKeyWindow && !shown.isKeyWindow && !shown.isHidden)
                precondition(shown.isOpaque && !shown.isUserInteractionEnabled && shown.bounds == window.bounds)
                precondition(shown.windowLevel.rawValue > window.windowLevel.rawValue)
            }
        } else if self.args.contains("keychain-scope") {
            DispatchQueue.global(qos: .userInitiated).async { KeychainScope.run() }
        } else if self.args.contains("privacy") {
            let accounts = LunelleAccountsViewController(russian: true, atLogin: true)
            window.rootViewController = UINavigationController(rootViewController: accounts)
            DeviceChecks.privacy(accounts) { self.finish() }
        } else if self.args.contains("accounts") || self.args.contains("locked") {
            let accounts = LunelleAccountsViewController(russian: true, atLogin: self.args.contains("locked"))
            let nav = UINavigationController(rootViewController: accounts)
            window.rootViewController = nav
            accounts.loadViewIfNeeded()
            if self.args.contains("accounts") {
                accounts.finish(rows: [
                    LunelleBackupRow(key: 101, userId: 101, title: "Дизайн", savedAt: Date(timeIntervalSince1970: 1798704000), active: true),
                    LunelleBackupRow(key: 202, userId: 202, title: "Работа", savedAt: Date(timeIntervalSince1970: 1798531200), active: false)
                ], message: nil)
            }
            self.finish {
                precondition(accounts.tableView.numberOfSections == (self.args.contains("accounts") ? 2 : 1))
                precondition(accounts.tableView.numberOfRows(inSection: 0) == (self.args.contains("accounts") ? 4 : 1))
            }
        } else if self.args.contains("inline") {
            let mount = InlineMount()
            window.rootViewController = UINavigationController(rootViewController: mount)
            self.finish { mount.verify() }
        } else if self.args.contains("composer") {
            let mount = ComposerMount()
            window.rootViewController = UINavigationController(rootViewController: mount)
            self.finish { mount.verify() }
        } else if self.args.contains("icons") || self.args.contains("setIcon") {
            let icons = LunelleAppearancePanel(russian: true, offline: false, supported: { app.supportsAlternateIcons },
                currentIcon: { app.alternateIconName }, requestIcon: { name, finish in
                    LunelleIconSystem.set(name, application: app, completion: finish)
                })
            window.rootViewController = UINavigationController(rootViewController: icons)
            if self.args.contains("setIcon") {
                DeviceChecks.changeIcon(app, panel: icons) { self.finish() }
            } else {
                self.finish { precondition(LunelleAppearance.icons.count == 4 && LunelleAppearance.icons.allSatisfy { UIImage(named: $0.preview) != nil }) }
            }
        } else if self.args.contains("launch") {
            let support = try! FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
            let storage = try! LunelleContainer.resolve(bundle: Bundle.main.bundleIdentifier!, advertised: [], support: support) { name in
                FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: name)
            }
            precondition(storage.group == nil && FileManager.default.fileExists(atPath: storage.url.path))
            window.rootViewController = LunelleLaunchNotice(storageFailed: false)
            self.finish()
        } else {
            let store = LunelleHistoryStore(accountPath: NSTemporaryDirectory())
            let history = LunelleHistoryViewController(store: store, peer: nil, russian: true, voice: { url in
                LunelleHistoryVoiceController(url: url, russian: true)
            })
            store.remove(id: nil, peer: nil) { ok in
                precondition(ok)
                store.setEnabled(true) { ok in
                    precondition(ok)
                    let photo = try! Data(contentsOf: Bundle.main.url(forResource: "LunelleRoastPreview@3x", withExtension: "png")!)
                    store.capture(afterCommit: { action in action() }) {
                        [
                            LunelleDeletionDraft(peer: 101, message: 3, thread: nil, chat: "Команда", author: "Анна", incoming: true,
                                sent: 103, text: "Встречаемся в субботу?", kind: .text, allowed: [], read: nil),
                            LunelleDeletionDraft(peer: 101, message: 2, thread: nil, chat: "Команда", author: "Дима", incoming: false,
                                sent: 102, text: "Да, в 11 утра.", kind: .text, allowed: [], read: nil),
                            LunelleDeletionDraft(peer: 202, message: 1, thread: nil, chat: "Дизайн", author: "Маша", incoming: true,
                                sent: 101, text: "Новая иконка", kind: .photo, allowed: [.png], read: { photo })
                        ]
                    }
                    store.entries(peer: nil) { entries in
                        precondition(entries?.count == 3 && entries?.last?.hasMedia == true)
                        let navigation = UINavigationController(rootViewController: history)
                        if self.args.contains("movie") {
                            window.rootViewController?.present(navigation, animated: true)
                        } else {
                            window.rootViewController = navigation
                        }
                        self.finish {
                            precondition(history.tableView.numberOfRows(inSection: 1) == 3)
                            precondition(history.tableView.visibleCells.contains { $0 is LunelleHistoryBubble })
                        }
                    }
                }
            }
        }
    }
}
